from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch

from pptx import Presentation
from pptx.util import Inches
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from backend import cli
from backend.persistence import storage
from backend.wiki import ingestion as service
from backend.wiki.search import search


SLIDE = "Granite cools slowly underground."
HANDOUT = "Granite contains quartz crystals."
LAB = "Granite has visible mineral grains."
QUARTZ = "Quartz scratches glass."
MICA = "Mica splits into thin sheets."
BASALT = "Basalt cools rapidly."


def write_slides(path, claim):
    deck = Presentation()
    layout = deck.slide_layouts[6]
    deck.slides.add_slide(layout)
    slide = deck.slides.add_slide(layout)
    box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(1))
    box.text = claim
    deck.save(path)


def write_handout(path):
    writer = PdfWriter()
    writer.add_blank_page(width=400, height=300)
    page = writer.add_blank_page(width=400, height=300)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
    })
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 20 200 Td ({HANDOUT} {QUARTZ} {MICA}) Tj ET".encode("ascii"))
    page.replace_contents(stream)
    writer.write(path)


def snapshot(root):
    return {path.relative_to(root): path.read_bytes() if path.is_file() else None
            for path in root.rglob("*")}


class WikiTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.root = base / "project"
        storage.init(self.root)
        self.slides = base / "Field lecture.pptx"
        self.handout = base / "Mineral notes.pdf"
        self.lab = base / "Lab.pptx"
        write_slides(self.slides, SLIDE)
        write_handout(self.handout)
        self.ask = Mock(side_effect=self.reply)
        def for_role(role):
            def invoke(operation, instructions, payload):
                self.assertEqual(role, "secondary" if operation == "route" else "primary")
                return self.ask(operation, instructions, payload)
            return invoke

        self.enterContext(patch("backend.wiki.ingestion.command_model", return_value=for_role))

    def reply(self, model, instructions, data):
        if "entries" in data:
            entry, = [entry for entry in data["entries"] if entry["title"] == "Rocks"]
            return {"id": entry["id"]}
        if "pages" in data:
            ids = [page["id"] for page in data["pages"]]
            return {"groups": {
                "rocks": [pid for pid in ids if pid == "concept-granite"],
                "minerals": [pid for pid in ids if pid != "concept-granite"],
            }}

        passage, = data["passages"]
        filename = data["filename"]
        claim = {self.slides.name: SLIDE, self.handout.name: HANDOUT, self.lab.name: LAB}[filename]
        concepts = [("concept-granite", "Granite", claim)]
        if filename == self.handout.name:
            concepts.extend([("concept-quartz", "Quartz", QUARTZ), ("concept-mica", "Mica", MICA)])
        if filename == self.lab.name:
            concepts.append(("concept-basalt", "Basalt", BASALT))

        def page(pid, kind, title, text, related):
            self.assertIn(text, passage["text"])
            return {"id": pid, "type": kind, "title": title, "description": text,
                    "paragraphs": [{"text": text, "evidence": [passage["id"]]}],
                    "related": related}

        pages = [page(pid, "Study Concept", title, text,
                      [other for other, _, _ in concepts if other != pid])
                 for pid, title, text in concepts]
        return {"pages": pages}

    def test_ingest_initializes_missing_directory_after_preview(self):
        root = self.root.parent / "missing" / "wiki-project"
        preview = service.ingest(root, self.slides, dry_run=True)
        self.assertEqual(preview["status"], "planned")
        self.assertFalse(root.parent.exists())

        applied = service.ingest(root, self.slides)
        self.assertEqual(applied["status"], "ingested")
        self.assertEqual(applied["changes"], preview["changes"])
        self.assertEqual(service.check(root), [])

    def test_dry_run_and_renamed_duplicate(self):
        before = snapshot(self.root)
        preview = service.ingest(self.root, self.slides, dry_run=True)
        self.assertEqual(preview["status"], "planned")
        self.ask.assert_called()
        self.assertEqual(snapshot(self.root), before)

        applied = service.ingest(self.root, self.slides, dry_run=False)
        self.assertEqual(applied["status"], "ingested")
        self.assertEqual(applied["changes"], preview["changes"])
        committed = snapshot(self.root)
        self.assertNotEqual(committed, before)
        self.assertEqual(service.check(self.root), [])
        renamed = self.slides.with_name("Copy.pptx")
        shutil.copyfile(self.slides, renamed)
        self.ask.reset_mock()
        duplicate = service.ingest(self.root, renamed, dry_run=False)
        self.assertEqual(duplicate["status"], "duplicate")
        self.assertEqual(duplicate["changes"], [])
        self.assertEqual(duplicate["usage"]["attempts"], 0)
        self.ask.assert_not_called()
        self.assertEqual(snapshot(self.root), committed)
        archived, = [p for p in (self.root / "raw").rglob("*") if p.is_file()]
        self.assertEqual(archived.read_bytes(), self.slides.read_bytes())
        archived.unlink()
        self.assertTrue(any(self.slides.name in issue for issue in service.check(self.root)),
                        "check should identify the missing cited source")

    def test_unknown_passage_rejects_ingest_without_writes(self):
        def invalid_reply(model, instructions, data):
            reply = self.reply(model, instructions, data)
            reply["pages"][0]["paragraphs"][0]["evidence"] = ["missing-passage"]
            return reply

        self.ask.side_effect = invalid_reply
        before = snapshot(self.root)
        with self.assertRaisesRegex(ValueError, "Unknown reference"):
            service.ingest(self.root, self.handout, dry_run=False)
        self.assertEqual(snapshot(self.root), before)

    def test_cli_reports_usage_even_on_invalid_model_output(self):
        def factory(settings, run):
            def invoke(operation, instructions, payload):
                run.record_call(operation, "deepseek", "test", 10, "ok",
                                {"input_tokens": 13, "output_tokens": 8})
                return {"pages": []} if valid else {"pages": "invalid"}
            return lambda role: invoke

        log_path = self.root.parent / "operational.jsonl"
        self.enterContext(patch.dict(os.environ, USAGE_LOG_PATH=str(log_path)))
        self.enterContext(patch("backend.wiki.ingestion.command_model", side_effect=factory))
        before = snapshot(self.root)
        for valid in (True, False):
            with self.subTest(valid=valid), redirect_stdout(StringIO()) as stdout:
                code = cli.main(["--json", "ingest", str(self.root), str(self.slides), "--dry-run"])
                self.assertEqual(code, 0 if valid else 1)
                result = json.loads(stdout.getvalue())
                self.assertEqual(result["usage"]["total_tokens"], 21 if valid else 42)
                self.assertEqual(result["usage"]["attempts"], 1 if valid else 2)
                end = json.loads(log_path.read_text().splitlines()[-1])
                self.assertEqual((end["event"], end["run_id"]), ("command_end", result["run_id"]))
                self.assertEqual(end["usage"], result["usage"])
                self.assertEqual(snapshot(self.root), before)

    def test_partial_apply_restores_previous_files(self):
        plan = service.plan_ingest(self.root, self.slides)
        before = snapshot(self.root)
        replace = os.replace

        def fail_once(src, dst, **kwargs):
            if src.startswith("new-") and dst == "log.md":
                raise OSError("simulated write failure")
            return replace(src, dst, **kwargs)

        with patch("backend.persistence.storage.os.replace", side_effect=fail_once):
            with self.assertRaisesRegex(OSError, "simulated write failure"):
                service.apply_ingest(self.root, plan)
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(service.apply_ingest(self.root, plan)["status"], "ingested")

    def test_empty_compilation_can_be_retried(self):
        self.ask.side_effect = None
        self.ask.return_value = {"pages": []}
        before = snapshot(self.root)
        self.assertEqual(service.ingest(self.root, self.slides)["status"], "no_updates")
        self.assertEqual(snapshot(self.root), before)
        self.ask.side_effect = self.reply
        self.assertEqual(service.ingest(self.root, self.slides)["status"], "ingested")

    def test_stale_plan_cannot_overwrite_committed_revision(self):
        plan = service.plan_ingest(self.root, self.slides)
        service.ingest(self.root, self.handout)
        before = snapshot(self.root)
        with self.assertRaisesRegex(ValueError, "changed after planning"):
            service.apply_ingest(self.root, plan)
        self.assertEqual(snapshot(self.root), before)

    def test_merge_split_route_and_search_citations(self):
        self.enterContext(patch.dict(os.environ, MAX_PAGES_PER_FOLDER="2"))
        wiki = self.root / "wiki"
        service.ingest(self.root, self.slides, dry_run=False)
        self.assertEqual(len(list(wiki.glob("*.md"))), 2)  # index and concept

        before_split = snapshot(self.root)
        preview = service.ingest(self.root, self.handout, dry_run=True)
        self.assertIn(HANDOUT, preview["diff"])
        self.assertEqual(snapshot(self.root), before_split)
        service.ingest(self.root, self.handout, dry_run=False)
        self.assertEqual(service.check(self.root), [])
        self.assertEqual(set(wiki.glob("*.md")), {wiki / "index.md"})
        for folder in ("minerals", "rocks"):
            self.assertTrue((wiki / folder / "index.md").is_file())

        write_slides(self.lab, LAB + " " + BASALT)
        service.ingest(self.root, self.lab, dry_run=False)
        self.assertEqual(service.check(self.root), [])
        self.assertTrue((wiki / "rocks/concept-basalt.md").is_file())
        self.assertTrue(all(page["type"] == "Study Concept"
                            for page in storage.load(self.root)["pages"].values()))

        before_search = snapshot(self.root)
        result = search(self.root, "granite", invoke=Mock(side_effect=OSError("Ollama offline")),
                        limit=10)
        self.assertEqual(snapshot(self.root), before_search)
        self.assertFalse(result["truncated"])
        self.assertEqual(result["warnings"], ["Used keyword ranking."])
        hits = [row for row in result["results"] if row["title"] == "Granite"]
        self.assertCountEqual([row["excerpt"] for row in hits], [SLIDE, HANDOUT, LAB])
        paths = {self.root / row["wiki_path"] for row in hits}
        concept, = paths
        self.assertEqual(concept.parent, wiki / "rocks")
        for row in hits:
            with self.subTest(excerpt=row["excerpt"]):
                original, kind = {SLIDE: (self.slides, "slide"), HANDOUT: (self.handout, "page"),
                                  LAB: (self.lab, "slide")}[row["excerpt"]]
                citation, = row["citations"]
                self.assertEqual((citation["filename"], citation["kind"], citation["number"]),
                                 (original.name, kind, 2))
                link, fragment = citation["raw_link"].rsplit("#", 1)
                archive = self.root / link
                self.assertTrue(archive.resolve().is_relative_to((self.root / "raw").resolve()))
                self.assertEqual(archive.read_bytes(), original.read_bytes())
                self.assertEqual(fragment, f"{kind}=2")


if __name__ == "__main__":
    unittest.main()

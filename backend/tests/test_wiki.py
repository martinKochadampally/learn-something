from pathlib import Path
import shutil
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from pptx import Presentation
from pptx.util import Inches
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from backend import service, storage
from backend.search import search


SLIDE = "Granite cools slowly underground."
HANDOUT = "Granite contains quartz crystals."
LAB = "Granite has visible mineral grains."
QUARTZ = "Quartz scratches glass."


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
    stream.set_data(f"BT /F1 12 Tf 20 200 Td ({HANDOUT} {QUARTZ}) Tj ET".encode("ascii"))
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
        self.ask = self.enterContext(patch("backend.compiler._ask", side_effect=self.reply))

    def reply(self, model, instructions, data):
        if "entries" in data:
            entry, = [entry for entry in data["entries"] if entry["title"] == "Lectures"]
            return {"id": entry["id"]}
        if "pages" in data:
            ids = [page["id"] for page in data["pages"]]
            return {"groups": {
                "concepts": [pid for pid in ids if pid.startswith("concept-")],
                "lectures": [pid for pid in ids if pid.startswith("source-")],
            }}

        passage, = data["passages"]
        filename = data["filename"]
        claim = {self.slides.name: SLIDE, self.handout.name: HANDOUT, self.lab.name: LAB}[filename]
        concepts = [("concept-granite", "Granite", claim)]
        if filename == self.handout.name:
            concepts.append(("concept-quartz", "Quartz", QUARTZ))

        def page(pid, kind, title, text, related):
            self.assertIn(text, passage["text"])
            return {"id": pid, "type": kind, "title": title, "description": text,
                    "paragraphs": [{"text": text, "evidence": [passage["id"]]}],
                    "related": related}

        summary = data["summary_id"]
        pages = [page(summary, "Source Summary", Path(filename).stem, claim,
                      [pid for pid, _, _ in concepts])]
        pages.extend(page(pid, "Study Concept", title, text, [summary])
                     for pid, title, text in concepts)
        return {"pages": pages}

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

    def test_merge_split_route_and_search_citations(self):
        config = self.root / "wiki.toml"
        self.assertEqual(tomllib.loads(config.read_text())["max_pages_per_folder"], 20)
        config.write_text(config.read_text().replace("max_pages_per_folder = 20",
                                                     "max_pages_per_folder = 3"))
        wiki = self.root / "wiki"
        service.ingest(self.root, self.slides, dry_run=False)
        self.assertEqual(len(list(wiki.glob("*.md"))), 3)  # index, summary, concept

        before_split = snapshot(self.root)
        preview = service.ingest(self.root, self.handout, dry_run=True)
        self.assertIn(HANDOUT, preview["diff"])
        self.assertEqual(snapshot(self.root), before_split)
        service.ingest(self.root, self.handout, dry_run=False)
        self.assertEqual(service.check(self.root), [])
        self.assertEqual(set(wiki.glob("*.md")), {wiki / "index.md"})
        for folder in ("lectures", "concepts"):
            self.assertTrue((wiki / folder / "index.md").is_file())

        write_slides(self.lab, LAB)
        service.ingest(self.root, self.lab, dry_run=False)
        self.assertEqual(service.check(self.root), [])
        summaries = set((wiki / "lectures").glob("*.md")) - {wiki / "lectures/index.md"}
        self.assertEqual(len(summaries), 3)
        self.assertTrue(any(LAB in page.read_text() for page in summaries))

        before_search = snapshot(self.root)
        with patch("backend.search._chat", side_effect=OSError("Ollama offline")):
            result = search(self.root, "granite", ollama_url="http://localhost:11434",
                            model="test", limit=10)
        self.assertEqual(snapshot(self.root), before_search)
        self.assertFalse(result["truncated"])
        self.assertEqual(result["warnings"], ["Used keyword ranking."])
        hits = [row for row in result["results"] if row["title"] == "Granite"]
        self.assertCountEqual([row["excerpt"] for row in hits], [SLIDE, HANDOUT, LAB])
        paths = {self.root / row["wiki_path"] for row in hits}
        concept, = paths
        self.assertEqual(concept.parent, wiki / "concepts")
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

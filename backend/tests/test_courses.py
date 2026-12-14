import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from backend.courses import catalog, previews, records
from backend.persistence import storage
from backend.settings import Settings
from backend.telemetry import Run
from backend.wiki import ingestion as service


class CourseTest(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.base = base
        self.first = base / "Intro slides.pptx"
        self.first.write_bytes(b"first slide snapshot")
        self.second = base / "Follow up.pdf"
        self.second.write_bytes(b"follow up snapshot")
        self.catalog = catalog.Catalog(base / "library")
        self.previews = previews.Previews(self.catalog)
        self.addCleanup(self.previews.close)
        self.settings = Settings()
        self.compile = self.enterContext(patch("backend.wiki.ingestion.command_model"))
        self.compile.return_value = lambda role: self.compilation
        self.metadata = Mock(return_value={"instructions": "Begin with a mineral sample."})
        self.generate = self.enterContext(patch("backend.courses.previews.command_model"))
        self.generate.return_value = lambda role: self.metadata
        self.enterContext(patch("backend.wiki.ingestion.extract", side_effect=self.extraction))

    def extraction(self, path):
        return [{"location": "slide 1", "text": path.read_text()}], []

    def compilation(self, operation, instructions, payload):
        if operation == "route":
            return {"id": None}
        passage, = payload["passages"]
        return {"pages": [{
            "id": "concept-geology",
            "type": "Study Concept",
            "title": "Geology",
            "description": "Study of solid Earth.",
            "paragraphs": [{"text": passage["text"], "evidence": [passage["id"]]}],
            "related": [],
        }]}

    def prepare(self):
        return self.previews.course(self.first, Run("course_preview", None), self.settings)

    def create(self):
        preview = self.prepare()
        return self.previews.confirm_course(preview["preview_id"], "Geology", preview["instructions"])

    def upload(self, course_id, path=None):
        return self.previews.upload(course_id, path or self.second, Run("upload_preview", None), self.settings)

    def test_course_creation_confirms_snapshot_and_edited_metadata(self):
        preview = self.prepare()
        token = preview["preview_id"]
        self.assertNotIn("name", preview)
        self.assertEqual(preview["instructions"], "Begin with a mineral sample.")
        self.assertEqual(self.generate.call_count, 1)
        self.assertIn("first slide snapshot", self.metadata.call_args.args[2]["lecture_excerpts"])
        self.assertEqual(self.catalog.list(), [])

        path = "wiki/concept-geology.md"
        self.assertIn(path, preview["files"])
        first = self.previews.diff(token, path, limit=10)
        rest = self.previews.diff(token, path, offset=first["next_offset"])
        self.assertIn("first slide snapshot", first["text"] + rest["text"])
        self.assertIsNone(rest["next_offset"])

        self.first.write_bytes(b"modified after preview")
        course = self.previews.confirm_course(token, "Physical geology", "Use a local field example.")
        root = Path(course["root"])
        with self.assertRaises(previews.UnknownPreview):
            self.previews.confirm_course(token, "Again", "These changes must not be repeated.")
        self.assertEqual(list(self.catalog.staging.iterdir()), [])
        archived, = (root / "raw").iterdir()
        self.assertEqual(archived.read_bytes(), b"first slide snapshot")
        self.assertEqual(service.check(root, settings=self.settings), [])
        self.assertEqual(self.compile.call_count, 1)
        self.assertEqual(self.generate.call_count, 1)
        self.assertEqual(self.catalog.list(), [course])
        renamed = self.catalog.save_settings(course["id"], "Field geology", "Ask an observation question.")
        self.assertEqual(renamed["root"], course["root"])
        self.assertEqual(renamed["id"], course["id"])
        self.assertEqual(self.catalog.settings(course["id"])["name"], "Field geology")

    def test_draft_retry_keeps_import_plan_and_discard_hides_course(self):
        self.metadata.side_effect = [OSError("primary unavailable"), self.metadata.return_value]
        preview = self.prepare()
        token = preview["preview_id"]
        self.assertIn("primary unavailable", preview["metadata_error"])
        self.assertNotIn("name", preview)
        self.assertEqual(self.catalog.list(), [])
        self.assertEqual(len(list(self.catalog.staging.iterdir())), 1)

        retried = self.previews.retry_metadata(token, Run("course_metadata", None), self.settings)
        self.assertEqual(retried["preview_id"], token)
        self.assertEqual(retried["instructions"], "Begin with a mineral sample.")
        self.assertNotIn("metadata_error", retried)
        self.assertEqual(self.compile.call_count, 1)

        self.previews.discard(token)
        self.assertEqual(list(self.catalog.staging.iterdir()), [])
        self.assertEqual(self.catalog.list(), [])

    def test_upload_is_course_bound_and_conflicts_on_manual_edits(self):
        course = self.create()
        course_id = course["id"]
        root = Path(course["root"])
        token = self.upload(course_id)["preview_id"]
        with self.assertRaises(previews.UnknownPreview):
            self.previews.confirm_upload(token, "0" * 32)

        schema = root / "SCHEMA.md"
        schema.write_text(schema.read_text() + "\nA new preference.\n")
        with self.assertRaisesRegex(service.StaleIngestPlan, "SCHEMA.md changed"):
            self.previews.confirm_upload(token, course_id)
        with self.assertRaises(previews.UnknownPreview):
            self.previews.confirm_upload(token, course_id)

        ready = self.upload(course_id)
        self.assertEqual(self.previews.confirm_upload(ready["preview_id"], course_id)["status"], "ingested")
        self.assertIn("follow up snapshot", (root / "wiki/concept-geology.md").read_text())
        duplicate = self.upload(course_id)
        self.assertEqual((duplicate["status"], duplicate["preview_id"]), ("duplicate", None))
        self.assertEqual(service.check(root, settings=self.settings), [])

    def test_recovery_keeps_another_workers_active_staging(self):
        self.prepare()
        active, = self.catalog.staging.iterdir()
        abandoned = self.catalog.staging / ("0" * 32)
        abandoned.mkdir()
        catalog.Catalog(self.catalog.library)
        self.assertTrue(active.exists())
        self.assertFalse(abandoned.exists())

    def test_classes_are_bound_to_their_course_and_link_preserves_legacy(self):
        root = self.base / "Old geology"
        storage.init(root)
        legacy = b'{"existing": "session contents"}'
        with storage.locked(root):
            storage.commit(root, {"study/session.json": legacy}, set())
        linked = self.catalog.link(root)
        with self.assertRaises(catalog.DuplicateCourse):
            self.catalog.link(root / ".")
        course_id = linked["id"]
        initial, = self.catalog.classes(course_id)
        self.assertEqual(initial["id"], records.LEGACY_CLASS)
        self.assertEqual(storage.read_file(root, "study/session.json"), legacy)

        another = self.create()["id"]
        first_class = self.catalog.create_class(course_id, "First chat")
        other_class = self.catalog.create_class(course_id, "Other chat")
        self.assertNotEqual(first_class["id"], other_class["id"])
        self.assertIsNone(first_class["last_activity"])
        self.assertEqual(self.catalog.class_record(course_id, first_class["id"]), first_class)
        with self.assertRaises(records.UnknownClass):
            self.catalog.class_record(another, first_class["id"])
        with self.assertRaises(records.UnknownClass):
            self.catalog.class_record(course_id, "../legacy")

    def test_non_regular_upload_is_rejected_before_reading(self):
        course_id = self.create()["id"]
        fifo = self.base / "Unfinished.pdf"
        os.mkfifo(fifo)
        with self.assertRaisesRegex(ValueError, "regular PDF or PPTX"):
            self.upload(course_id, fifo)


if __name__ == "__main__":
    unittest.main()

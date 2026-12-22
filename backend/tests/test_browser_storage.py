"""Exercise first-run storage, compatibility, and recovery with isolated libraries."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from backend.application import browser_storage
from backend.courses.catalog import Catalog
from backend.persistence import storage
from backend.settings import Settings

import test_operations
from test_wiki import write_slides


class BrowserStorageTest(TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path, "home", return_value=self.home))
        self.enterContext(patch.dict(os.environ, clear=True))

    def open(self, library=None, **settings):
        app = browser_storage.BrowserStorage(Settings(_env_file=None, **settings), library)
        self.addCleanup(app.close)
        return app

    def call(self, app, op, **params):
        reply = app.request({"id": "test", "op": op, "params": params})
        self.assertIn("result", reply, reply)
        return reply["result"]

    def test_default_locations(self):
        with patch.object(browser_storage.sys, "platform", "darwin"):
            self.assertEqual(self.open().default, self.home / "Library/Application Support/Learn Something")
        with patch.object(browser_storage.sys, "platform", "linux"):
            self.assertEqual(self.open().default, self.home / ".local/share/learn-something")
            with patch.dict(os.environ, XDG_DATA_HOME=str(self.home / "data"),
                            XDG_CONFIG_HOME=str(self.home / "config")):
                app = self.open()
                self.assertEqual(app.default, self.home / "data/learn-something")
                self.assertEqual(app.preference, self.home / "config/learn-something/storage.json")

    def test_first_run_waits_for_default_and_remembers_it(self):
        app = self.open()
        self.assertFalse(self.call(app, "storage.status")["ready"])
        self.assertFalse(app.default.exists())
        self.assertFalse(app.preference.exists())
        blocked = app.request({"id": 1, "op": "course.list", "params": {}})
        self.assertEqual(blocked["error"]["code"], "storage_unavailable")

        selected = self.call(app, "storage.select", path="  ")
        self.assertTrue(selected["ready"])
        self.assertEqual(selected["path"], str(app.default))
        app.close()
        reopened = self.open()
        self.assertEqual(self.call(reopened, "storage.status"), selected)
        self.assertEqual(self.call(reopened, "course.list")["courses"], [])
        self.assertTrue((app.default / "usage.jsonl").is_file())

    def test_custom_location_archives_import_and_reopens(self):
        app = self.open(primary_model="ollama:study")
        library = self.home / "My study files"
        self.call(app, "storage.select", path=str(library))
        lecture = self.home / "First lecture.pptx"
        write_slides(lecture, "FIFO serves the oldest item first.")
        for module in ("courses.previews", "wiki.ingestion"):
            self.enterContext(patch(f"backend.{module}.command_model",
                                    return_value=lambda role: test_operations.OperationsTest.answer))
        preview = self.call(app, "course.preview", path=str(lecture))
        course = self.call(app, "course.confirm", preview_id=preview["preview_id"], name="Queues",
                           instructions=preview["instructions"])["course"]
        root = Path(course["root"])
        self.assertEqual(root.parent, library / "courses")
        archived, = (root / "raw").iterdir()
        self.assertEqual(archived.read_bytes(), lecture.read_bytes())
        self.assertIn("FIFO serves", (root / "wiki/concept-fifo.md").read_text())
        app.close()
        self.assertEqual(self.call(self.open(), "course.list")["courses"], [course])

    def test_legacy_link_opens_in_place_and_is_remembered(self):
        path = self.home / ".local/share/llm-wiki"
        catalog = Catalog(path)
        self.assertFalse(self.call(self.open(), "storage.status")["ready"])
        wiki = self.home / "existing wiki"
        storage.init(wiki)
        course = catalog.link(wiki)
        app = self.open()
        self.assertEqual(self.call(app, "storage.status")["path"], str(path))
        self.assertEqual(self.call(app, "course.list")["courses"], [course])
        self.assertTrue(app.preference.is_file())
        self.assertFalse(app.default.exists())

    def test_overrides_take_precedence_without_replacing_choice(self):
        app = self.open()
        saved = self.call(app, "storage.select")["path"]
        configured, flag, log = (self.home / name for name in ("configured", "flag", "custom.jsonl"))
        with patch.dict(os.environ, LIBRARY_PATH=str(configured), USAGE_LOG_PATH=str(log)):
            from_config = self.open()
            self.assertEqual(self.call(from_config, "storage.status")["path"], str(configured))
            from_flag = self.open(flag)
            self.assertEqual(self.call(from_flag, "storage.status")["path"], str(flag))
            self.call(from_flag, "course.list")
            self.assertTrue(log.is_file())
            self.assertFalse((flag / "usage.jsonl").exists())
        self.assertEqual(self.call(self.open(), "storage.status")["path"], saved)

    def test_invalid_folder_and_unavailable_saved_library(self):
        app = self.open()
        invalid = self.home / "file"
        invalid.touch()
        reply = app.request({"id": 1, "op": "storage.select", "params": {"path": str(invalid)}})
        self.assertEqual(reply["error"]["code"], "storage_error")
        self.assertFalse(app.preference.exists())

        selected = self.home / "selected"
        self.call(app, "storage.select", path=str(selected))
        moved = selected.rename(self.home / "moved")
        self.assertFalse(self.call(app, "storage.status")["ready"])
        unavailable = self.open()
        self.assertEqual(self.call(unavailable, "storage.status")["path"], str(selected))
        self.assertFalse(self.call(unavailable, "storage.retry")["ready"])
        self.assertFalse(selected.exists())
        moved.rename(selected)
        self.assertTrue(self.call(unavailable, "storage.retry")["ready"])
        moved = selected.rename(moved)
        replacement = self.home / "replacement"
        self.assertEqual(self.call(unavailable, "storage.select", path=str(replacement))["path"], str(replacement))
        self.assertTrue((moved / "courses").is_dir())

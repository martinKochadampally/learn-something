from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend.courses.catalog import Catalog
from backend.persistence import storage, topic_registry


class TopicRegistryTest(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = base / "linked course"
        storage.init(self.root)
        catalog = Catalog(base / "library")
        course = catalog.link(self.root)
        self.first = catalog.create_class(course["id"], "First class")["id"]
        self.second = catalog.create_class(course["id"], "Second class")["id"]

    def pages(self, pages):
        with storage.locked(self.root):
            state = storage.load(self.root)
            state["pages"] = {key: {"id": key, "path": path, "title": title} for key, path, title in pages}
            storage.commit(self.root, {".state/manifest.json": json.dumps(state).encode()}, set())

    def test_only_content_topics_list_without_starting_a_chat(self):
        self.pages([
            ("concept-tree", "wiki/concept-tree.md", "Trees"),
            ("concept-queue", "wiki/search/concept-queue.md", "Queues"),
            ("navigation", "wiki/search/index.md", "Search"),
        ])
        queue, tree = topic_registry.list_topics(self.root, self.first)
        self.assertEqual((queue["title"], tree["title"]), ("Queues", "Trees"))
        self.assertEqual(queue["class_name"], "First class")
        self.assertEqual(queue["setup_status"], "unstarted")
        self.assertIsNone(queue["chat_id"])
        self.assertIsNone(queue["progress_path"])
        self.assertFalse((self.root / "study/topic-chats.sqlite3").exists())
        with self.assertRaises(topic_registry.UnknownTopic):
            topic_registry.reserve(self.root, self.first, "navigation")

    def test_simultaneous_start_reuses_one_reservation_and_keeps_classes_independent(self):
        self.pages([("concept-tree", "wiki/concept-tree.md", "Trees")])

        def reserve(class_id):
            return topic_registry.reserve(self.root, class_id, "concept-tree")

        with ThreadPoolExecutor(max_workers=3) as pool:
            first, duplicate, other = pool.map(reserve, [self.first, self.first, self.second])

        self.assertEqual(first, duplicate)
        self.assertNotEqual(first["chat_id"], other["chat_id"])
        self.assertNotEqual(first["progress_path"], other["progress_path"])
        self.assertEqual(first["setup_status"], "reserved")
        with self.assertRaises(topic_registry.UnknownTopic):
            topic_registry.get(self.root, self.second, first["chat_id"])

    def test_ready_chat_keeps_its_identity_when_wiki_page_moves(self):
        self.pages([("concept-tree", "wiki/concept-tree.md", "Trees")])
        topic = topic_registry.reserve(self.root, self.first, "concept-tree")
        with self.assertRaisesRegex(ValueError, "study plan"):
            topic_registry.mark_ready(self.root, self.first, topic["chat_id"])
        with storage.locked(self.root):
            storage.commit(self.root, {topic["progress_path"]: b"## Study plan\n"}, set())
        ready = topic_registry.mark_ready(self.root, self.first, topic["chat_id"])
        self.assertEqual(ready["setup_status"], "ready")

        self.pages([
            ("concept-tree", "wiki/search/trees.md", "Search trees"),
            ("concept-queue", "wiki/search/queues.md", "Queues"),
        ])
        queue, tree = topic_registry.list_topics(self.root, self.first)
        self.assertEqual(queue["setup_status"], "unstarted")
        self.assertEqual(tree["wiki_path"], "wiki/search/trees.md")
        self.assertEqual(tree["chat_id"], topic["chat_id"])
        self.assertEqual(tree["progress_path"], topic["progress_path"])
        self.assertEqual(tree, topic_registry.get(self.root, self.first, topic["chat_id"]))

"""Exercise retrieval through the injected model interface."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, call

from backend.wiki.search import ask, search


class RetrievalTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        wiki = self.root / "wiki"
        branch = wiki / "courses" / "methods"
        branch.mkdir(parents=True)
        (self.root / "raw").mkdir()
        (self.root / "raw" / "lecture.pdf").touch()
        (wiki / "index.md").write_text("- [Courses](courses/index.md) - Lectures\n")
        (branch.parent / "index.md").write_text("- [Methods](methods/index.md) - Procedures\n")
        (branch / "index.md").write_text("- [FIFO](fifo.md) - Queue discipline\n")
        (branch / "fifo.md").write_text(
            "# FIFO\n\nFIFO serves requests in arrival order.[^1]\n\n"
            "[^1]: [Lecture, page 2](../../../raw/lecture.pdf#page=2)\n"
        )

    @staticmethod
    def reply(operation, instructions, payload):
        if operation == "answer":
            return {"claims": [{"text": "Earlier arrivals go first.", "ids": [1]}]}
        return {"scores": [{"id": row["id"], "score": 87} for row in payload["items"]]}

    def test_paraphrase_follows_indexes_to_cited_evidence(self):
        invoke = Mock(side_effect=self.reply)
        result = ask(self.root, "Who gets helped earliest?", invoke=invoke)
        self.assertEqual([c.args[0] for c in invoke.call_args_list],
                         ["rank_index"] * 3 + ["rank_passage", "answer"])
        self.assertEqual(result["results"][0]["score"], 87)
        self.assertEqual(result["answer"], "Earlier arrivals go first. [1]")
        citation, = result["citations"]
        self.assertEqual(citation["wiki_path"], "wiki/courses/methods/fifo.md")
        self.assertEqual(citation["sources"][0]["raw_link"], "raw/lecture.pdf#page=2")

    def test_offline_uses_keywords_after_one_attempt(self):
        invoke = Mock(side_effect=OSError())
        diagnostic = Mock()
        result = search(self.root, "FIFO", invoke=invoke, on_diagnostic=diagnostic)
        invoke.assert_called_once()
        diagnostic.assert_called_once_with("ranking_transport_fallback")
        self.assertEqual(result["warnings"], ["Used keyword ranking."])
        self.assertEqual(result["results"][0]["score"], 100)

    def test_invalid_ranking_only_falls_back_for_affected_batch(self):
        valid = {"scores": [{"id": 0, "score": 87}]}
        invoke = Mock(side_effect=[ValueError(), {"scores": []}, valid, valid])
        diagnostic = Mock()
        result = search(self.root, "FIFO", invoke=invoke, on_diagnostic=diagnostic)
        self.assertEqual(diagnostic.call_args_list, [call("ranking_invalid_fallback")] * 2)
        self.assertEqual(result["results"][0]["score"], 87)

    def test_answer_rejects_unavailable_passage_and_retains_results(self):
        def invoke(operation, instructions, payload):
            if operation == "answer":
                return {"claims": [{"text": "Unsupported.", "ids": [2]}]}
            return self.reply(operation, instructions, payload)

        diagnostic = Mock()
        result = ask(self.root, "FIFO", invoke=invoke, on_diagnostic=diagnostic)
        self.assertIsNone(result["answer"])
        self.assertEqual(result["citations"], [])
        self.assertEqual(len(result["results"]), 1)
        diagnostic.assert_called_once_with("answer_invalid")

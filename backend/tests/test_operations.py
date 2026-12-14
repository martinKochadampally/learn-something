"""Check the frontend wire contract against real temporary wiki storage."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from backend.application.dispatcher import OperationDispatcher
from backend.settings import Settings
from test_wiki import write_slides


class OperationsTest(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.settings = Settings(_env_file=None, primary_model="ollama:study",
                                 library_path=self.directory / "library",
                                 usage_log_path=self.directory / "usage.jsonl")
        self.operations = OperationDispatcher(self.settings)
        self.addCleanup(self.operations.close)
        self.request_id = 0

    def call(self, operation, *, error=None, **params):
        self.request_id += 1
        response = self.operations.request({"id": self.request_id, "op": operation, "params": params})
        self.assertEqual(response["id"], self.request_id)
        if error is not None:
            self.assertEqual(response["error"]["code"], error, response)
            return response["error"]
        self.assertIn("result", response, response)
        return response["result"]

    @staticmethod
    def answer(operation, instructions, payload):
        if operation == "draft_course":
            return {"instructions": "Trace one queue step at a time."}
        if operation == "compile":
            source = payload["passages"][0]
            return {"pages": [{"id": "concept-fifo", "type": "Study Concept", "title": "FIFO",
                               "description": "A queue discipline.", "related": [],
                               "paragraphs": [{"text": source["text"], "evidence": [source["id"]]}]}]}
        if operation.startswith("rank_"):
            return {"scores": [{"id": row["id"], "score": 99} for row in payload["items"]]}
        if operation == "plan_teaching":
            return {"topic": "FIFO", "course": None, "ids": [1], "strategy": "Use a queue."}
        if operation == "teach_turn":
            return {"blocks": [] if payload["review_test"] else [{"text": "Consider arrival order.", "ids": [1]}],
                    "question": "Which item should leave first?" if payload["review_test"] else "What is FIFO?",
                    "status": "unassessed", "observation": None, "next_step": "Draw the queue."}
        if operation == "answer":
            return {"claims": [{"text": "A claim without valid evidence", "ids": [999]}]}
        if operation == "topic_plan":
            return {"objectives": [{"goal": "Explain FIFO", "evidence": "Describe arrival ordering."}],
                    "sequence": ["Introduce the queue."]}
        if operation == "topic_lesson":
            final_check = payload["final_check"]
            return {"explanation": "Consider how requests move through a queue.", "duration_seconds": 60,
                    "questions": [{"type": "short_answer", "objective_ids": ["o1"], "application": final_check,
                                   "prompt": ("Two jobs arrive a minute apart. Which job runs next?" if final_check
                                              else "What determines a queued request's place?"),
                                   "rubric": "Explain arrival ordering."}]}
        if operation == "topic_grade":
            return {"grades": [{"question_id": "q1", "correct": True, "feedback": "Good explanation."}],
                    "next_step": "Apply FIFO to a new queue."}
        raise AssertionError(operation)

    def test_course_import_chat_review_and_restart(self):
        model = Mock(side_effect=self.answer)
        for module in ("courses.previews", "wiki.ingestion", "application.dispatcher"):
            self.enterContext(patch(f"backend.{module}.command_model", return_value=lambda role: model))
        lecture = self.directory / "First lecture.pptx"
        write_slides(lecture, "FIFO serves the oldest item first.")
        preview = self.call("course.preview", path=str(lecture))
        self.assertNotIn("name", preview)
        self.assertEqual(preview["instructions"], "Trace one queue step at a time.")
        self.assertEqual(self.call("course.list")["courses"], [])
        file = next(path for path in preview["files"] if "concept-fifo" in path)
        diff = self.call("preview.diff", preview_id=preview["preview_id"], file=file)
        self.assertIn("FIFO serves the oldest item first.", diff["text"])

        original = lecture.read_bytes()
        write_slides(lecture, "This replacement was never previewed.")
        before = model.call_count
        course = self.call("course.confirm", preview_id=preview["preview_id"], name="Queues",
                           instructions="Begin with a tiny example.")["course"]
        course_id = course["id"]
        self.assertEqual(model.call_count, before)
        source, = self.call("library.list", course_id=course_id)["sources"]
        archived = self.call("library.read", course_id=course_id, path=source["path"] + "#slide=2")
        self.assertEqual(archived["location"], "slide=2")
        self.assertEqual(Path(archived["absolute_path"]).read_bytes(), original)

        classes = [self.call("class.create", course_id=course_id)["class"] for _ in range(2)]
        self.assertEqual([row["name"] for row in classes], ["Class 1", "Class 2"])
        first, second = (row["id"] for row in classes)
        self.call("chat.turn", course_id=course_id, class_id=first, text="Study FIFO")
        self.assertIn("Begin with a tiny example.", model.call_args.args[1])
        self.call("chat.turn", course_id=course_id, class_id=first, text="Stale answer",
                  expected_cursor=0, error="conflict")
        self.call("course.update", course_id=course_id, name="Queues revised", instructions="Draw examples.")
        self.call("chat.turn", course_id=course_id, class_id=second, text="Study queues")
        self.assertIn("Draw examples.", model.call_args.args[1])
        self.assertEqual(len(self.call("review.list", course_id=course_id)["reviews"]), 1)
        review = self.call("review.start", course_id=course_id)
        self.assertTrue(review["latest"]["review_test"])

        upload = self.call("upload.preview", course_id=course_id, path=str(lecture))
        self.assertIsNotNone(upload["preview_id"])
        before = model.call_count
        self.assertEqual(self.call("upload.confirm", course_id=course_id,
                                   preview_id=upload["preview_id"])["status"], "ingested")
        self.assertEqual(model.call_count, before)
        answer = self.call("ask", course_id=course_id, query="FIFO")
        self.assertTrue(answer["error"])
        self.assertTrue(answer["results"])

        before = model.call_count
        self.operations.close()
        self.operations = OperationDispatcher(self.settings)
        self.addCleanup(self.operations.close)
        for class_id, message in ((first, "Study FIFO"), (second, "Study queues")):
            view = self.call("chat.open", course_id=course_id, class_id=class_id)
            self.assertEqual(view["entries"][0]["text"], message)
            self.assertEqual(view["latest"]["question"], "What is FIFO?")
        self.assertEqual(model.call_count, before)
        self.assertEqual(self.call("check", course_id=course_id)["findings"], [])

        profile = self.call("file.read", course_id=course_id, kind="profile")
        self.call("file.write", course_id=course_id, kind="profile", revision=profile["revision"],
                  text="Try a different example.")
        self.call("file.write", course_id=course_id, kind="profile", revision=profile["revision"],
                  text="Stale edit", error="conflict")

    def test_invalid_operations_do_not_interrupt_following_requests(self):
        missing_id = self.operations.request({"op": "course.list", "params": {}})
        self.assertEqual(missing_id["error"]["code"], "invalid_request")
        self.call("class.list", course_id=7, error="invalid_request")
        self.call("no_such_method", error="unknown_operation")
        self.assertEqual(self.call("course.list")["courses"], [])

    def test_topic_operations_register_and_resume_the_same_chat(self):
        model = Mock(side_effect=self.answer)
        for module in ("courses.previews", "wiki.ingestion"):
            self.enterContext(patch(f"backend.{module}.command_model", return_value=lambda role: model))
        select_role = Mock(return_value=model)
        self.enterContext(patch("backend.application.dispatcher.command_model", return_value=select_role))
        self.settings = self.settings.model_copy(update={
            "primary_model": "deepseek:study",
            "secondary_model": "ollama:search", "chat_model_role": "primary",
        })
        self.operations.settings = self.settings
        status = self.call("status")
        self.assertEqual(status["chat"]["provider"], "deepseek")
        self.assertEqual(status["secondary"]["provider"], "ollama")
        lecture = self.directory / "First lecture.pptx"
        write_slides(lecture, "FIFO serves the oldest item first.")
        preview = self.call("course.preview", path=str(lecture))
        course = self.call("course.confirm", preview_id=preview["preview_id"], name="Queues",
                           instructions="Begin with a tiny example.")["course"]
        course_id = course["id"]
        class_id = self.call("class.create", course_id=course_id)["class"]["id"]
        second_class = self.call("class.create", course_id=course_id)["class"]["id"]
        params = {"course_id": course_id, "class_id": class_id}

        listings = self.call("topic.list", **params)
        self.assertFalse(listings["has_history"])
        topic, = listings["topics"]
        self.assertEqual(topic["wiki_page_id"], "concept-fifo")
        self.assertEqual(topic["status"], "not_started")
        root = self.operations.catalog.root(course_id)
        self.assertFalse((root / "study/topic-chats.sqlite3").exists())
        self.call("topic.open", **params, wiki_page_id="missing", error="not_found")

        with patch("backend.study.topic_sessions.start_chat", side_effect=OSError("Model unavailable")):
            self.call("topic.open", **params, wiki_page_id="concept-fifo", error="operation_failed")
        reserved, = self.call("topic.list", **params)["topics"]
        self.assertEqual(reserved["setup_status"], "reserved")
        chat_id = reserved["chat_id"]

        with patch("backend.persistence.topic_registry.mark_ready", side_effect=OSError("Interrupted setup")):
            self.call("topic.open", **params, wiki_page_id="concept-fifo", error="operation_failed")
        before_retry = model.call_count
        chat = self.call("topic.open", **params, wiki_page_id="concept-fifo")
        self.assertEqual(chat["chat_id"], chat_id)
        self.assertEqual(model.call_count, before_retry)
        select_role.assert_called_with("primary")
        quiz = chat["quiz"]
        self.assertNotIn("rubric", quiz["questions"][0])
        self.assertNotIn("correct_choice", quiz["questions"][0])
        self.call("topic.turn", **params, chat_id=chat_id, text="Skip this quiz", error="invalid_operation")
        self.call("topic.progress", course_id=course_id, class_id=second_class, chat_id=chat_id,
                  error="not_found")
        progress = self.call("topic.progress", **params, chat_id=chat_id)
        self.assertEqual(progress["path"], reserved["progress_path"])
        self.assertIn("## Study plan", progress["text"])

        self.operations.close()
        self.operations = OperationDispatcher(self.settings)
        self.addCleanup(self.operations.close)
        reopened = self.call("topic.open", **params, wiki_page_id="concept-fifo")
        self.assertEqual(reopened["quiz"]["id"], quiz["id"])
        self.assertEqual(model.call_count, before_retry)
        ready, = self.call("topic.list", **params)["topics"]
        self.assertEqual(ready["setup_status"], "ready")
        self.assertEqual(ready["status"], "quiz_pending")

        chat_params = {**params, "chat_id": chat_id}
        first_quiz = {**chat_params, "quiz_id": quiz["id"]}
        started = self.call("topic.quiz.start", **first_quiz)
        self.assertIsNotNone(started["quiz"]["deadline"])
        self.call("topic.quiz.draft", **first_quiz, answers={"q1": "Arrival order"})
        restored = self.call("topic.open", **params, wiki_page_id="concept-fifo")
        self.assertEqual(restored["quiz"]["draft"], {"q1": "Arrival order"})
        self.assertEqual(restored["quiz"]["deadline"], started["quiz"]["deadline"])
        advanced = self.call("topic.quiz.submit", **first_quiz, answers={"q1": "Arrival order."})
        self.assertNotEqual(advanced["quiz"]["id"], quiz["id"])
        final_quiz = {**chat_params, "quiz_id": advanced["quiz"]["id"]}
        self.call("topic.quiz.start", **final_quiz)
        completed = self.call("topic.quiz.submit", **final_quiz, answers={"q1": "The first job runs next."})
        self.assertEqual(completed["status"], "completed")
        before_retry = model.call_count
        self.call("topic.quiz.submit", **final_quiz, answers={"q1": "The first job runs next."})
        self.assertEqual(model.call_count, before_retry)
        course_progress = self.call("file.read", course_id=course_id, kind="progress")["text"]
        self.assertIn(reserved["progress_path"], course_progress)
        other, = self.call("topic.list", course_id=course_id, class_id=second_class)["topics"]
        self.assertEqual(other["status"], "not_started")
        select_role.assert_called_with("primary")
        self.call("search", course_id=course_id, query="FIFO")
        select_role.assert_called_with("secondary")

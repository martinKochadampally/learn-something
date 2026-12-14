"""Exercise tutoring through the CLI with a deterministic model."""

from contextlib import redirect_stdout
from datetime import date
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from backend import cli
from backend.persistence import storage
from backend.study import teaching
from backend.settings import Settings


class TeachingTest(TestCase):
    def setUp(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        self.root = directory / "wiki-project"
        storage.init(self.root)
        (self.root / "raw/lecture.pdf").touch()
        (self.root / "wiki/index.md").write_text("- [FIFO](fifo.md) - Queue discipline\n")
        (self.root / "wiki/fifo.md").write_text(
            "Queues can use different service rules.[^1]\n\n"
            "FIFO serves requests in arrival order.[^1]\n\n"
            "[^1]: [Operating Systems lecture, page 2](../raw/lecture.pdf#page=2)\n"
        )
        self.invoke = Mock(side_effect=self.model_reply)
        self.enterContext(patch("backend.cli.command_model", return_value=lambda role: self.invoke))
        self.enterContext(patch("backend.cli.Settings", return_value=Settings(
            _env_file=None, usage_log_path=directory / "usage.jsonl",
        )))

    @staticmethod
    def model_reply(operation, instructions, data):
        if operation.startswith("rank_"):
            return {"scores": [{"id": row["id"], "score": 87} for row in data["items"]]}
        if operation == "plan_teaching":
            return {"topic": "FIFO", "course": "Operating Systems", "ids": [2],
                    "strategy": "Walk through a queue with two distinct arrival times."}
        answered = data["reply"] == "The request that arrives first."
        return {
            "blocks": [{"text": "The oldest request goes first.", "ids": [2]}],
            "question": "Which request is served first?",
            "status": "demonstrated" if answered else "unassessed",
            "observation": "Correctly used arrival order." if answered else None,
            "next_step": "Trace a queue with three requests.",
        }

    def command(self, *args, code=0, command="teach"):
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(cli.main([command, str(self.root), *args, "--json"]), code)
        return json.loads(output.getvalue())

    def test_teach_reuses_prompt_and_tracks_observed_progress(self):
        result = self.command("Teach me how requests are queued.")
        self.assertEqual(result["status"], "lesson")
        self.assertEqual(result["course"], "Operating Systems")
        self.assertEqual(result["assessment"], "unassessed")
        self.assertEqual(result["citations"][0]["sources"][0]["raw_link"], "raw/lecture.pdf#page=2")
        prompt = (self.root / result["prompt_path"]).read_text()
        self.assertIn("Walk through a queue", prompt)
        self.assertEqual(self.invoke.call_args.args[1], prompt)
        self.assertEqual([call.args[0] for call in self.invoke.call_args_list],
                         ["rank_index", "rank_passage", "plan_teaching", "teach_turn"])

        self.invoke.reset_mock()
        last = self.command()
        self.assertEqual(last["question"], result["question"])
        self.invoke.assert_not_called()

        profile = self.root / result["student_path"]
        profile.write_text("# Student\n\nUse short examples.")
        next_turn = self.command("--reply", "The request that arrives first.")
        self.assertEqual(next_turn["assessment"], "demonstrated")
        self.assertEqual(next_turn["turn"], 2)
        self.invoke.assert_called_once()
        _, instructions, payload = self.invoke.call_args.args
        self.assertEqual(instructions, prompt)
        self.assertEqual(payload["student"], profile.read_text())
        self.assertEqual(payload["passages"], [{"id": 2, "text": "FIFO serves requests in arrival order."}])
        self.assertEqual(payload["previous_turn"]["question"], result["question"])
        progress = (self.root / result["progress_path"]).read_text()
        self.assertIn("Unassessed", progress)
        self.assertIn("Correctly used arrival order.", progress)
        self.assertIn("Trace a queue with three requests.", progress)

    def test_clarification_and_invalid_output_leave_the_active_turn_intact(self):
        result = self.command("FIFO")
        progress = self.root / result["progress_path"]
        initial = progress.read_bytes()

        def unclear(operation, instructions, payload):
            if operation == "plan_teaching":
                return {"question": "Which queue discipline do you want to cover?"}
            return self.model_reply(operation, instructions, payload)

        self.invoke.side_effect = unclear
        self.assertEqual(self.command("Help me study")["status"], "clarification")

        def bad_citation(operation, instructions, payload):
            result = self.model_reply(operation, instructions, payload)
            result["blocks"][0]["ids"] = [3]
            return result

        self.invoke.side_effect = bad_citation
        self.assertIn("invalid or duplicate passages", self.command("--reply", "A guess", code=1)["error"])
        self.assertEqual(self.command()["turn"], 1)
        self.assertEqual(progress.read_bytes(), initial)

    def test_tutor_recovers_from_invalid_first_lesson(self):
        prompts = []
        schemas = []

        def transient_invalid(operation, instructions, payload):
            result = self.model_reply(operation, instructions, payload)
            if operation == "plan_teaching":
                del result["course"]
            if operation == "teach_turn":
                prompts.append(instructions)
                schemas.append(payload.response_schema)
                if payload["reply"] is None:
                    del result["observation"]
                if len(prompts) == 1:
                    result["blocks"][0]["ids"] = [999]
            return result

        self.invoke.side_effect = transient_invalid
        result = self.command("FIFO")
        self.assertEqual(result["status"], "lesson")
        self.assertEqual(result["turn"], 1)
        self.assertEqual(len(prompts), 2)
        self.assertIn("invalid or duplicate passages", prompts[1])
        self.assertIn("question", schemas[0]["required"])
        self.assertEqual(schemas[0]["$defs"]["LessonBlock"]["properties"]["ids"]["items"]["enum"], [2])

        self.command("--reply", "The request that arrives first.")
        unassessed, assessed = schemas[-1]["anyOf"]
        self.assertEqual(unassessed["properties"]["observation"], {"type": "null"})
        self.assertIn("observation", assessed["required"])

    def test_profile_edit_during_generation_discards_the_stale_turn(self):
        result = self.command("FIFO")
        profile = self.root / result["student_path"]

        def edit_profile(operation, instructions, payload):
            profile.write_text("# Student\n\nTry diagrams.")
            return self.model_reply(operation, instructions, payload)

        self.invoke.side_effect = edit_profile
        reply = self.command("--reply", "The request that arrives first.", code=1)
        self.assertIn("changed during this turn", reply["error"])
        self.assertIn("Try diagrams.", profile.read_text())
        self.assertEqual(self.command()["turn"], 1)

    def test_reviews_retest_the_same_concept_on_day_1_14_and_30(self):
        clock = self.enterContext(patch("backend.study.teaching.date"))

        def model(operation, instructions, payload):
            result = self.model_reply(operation, instructions, payload)
            if operation == "teach_turn" and payload["review_test"]:
                self.assertEqual(payload["concept"], "FIFO")
                result.update(blocks=[], question=f"Trace the FIFO arrivals on {clock.today()}.")
            return result

        self.invoke.side_effect = model
        clock.today.return_value = date(2026, 6, 1)
        self.command("FIFO")
        self.command("--reply", "The request that arrives first.")
        for review_date, next_due_date in [
            (date(2026, 6, 2), "2026-06-15"),
            (date(2026, 6, 15), "2026-07-01"),
            (date(2026, 7, 1), "2026-07-31"),
        ]:
            self.assertEqual(self.command("--start", command="review")["status"], "no_review")
            clock.today.return_value = review_date
            review = self.command("--start", command="review")
            self.assertTrue(review["review_test"])
            self.assertIn(review_date.isoformat(), review["question"])
            self.assertEqual(review["blocks"], [])
            self.invoke.reset_mock()
            self.assertEqual(self.command("--start", command="review")["question"], review["question"])
            self.invoke.assert_not_called()
            self.command("--reply", "The request that arrives first.")
            scheduled, = self.command(command="review")["reviews"]
            self.assertEqual(scheduled["due"], next_due_date)

    def test_multiple_choice_key_is_private_and_wrong_answers_keep_the_stage(self):
        clock = self.enterContext(patch("backend.study.teaching.date"))
        clock.today.return_value = date(2026, 6, 1)

        def model(operation, instructions, payload):
            result = self.model_reply(operation, instructions, payload)
            if operation == "teach_turn" and not payload["reply"]:
                result.update(question_type="multiple_choice", correct_choice="A",
                              choices=["First arrival", "Last arrival", "Randomly", "Highest priority"])
            elif operation == "teach_turn":
                self.assertEqual(payload["assessed_choice"], {"choice": "B", "correct": False})
                result.update(status="needs_practice", observation="Selected the last arrival.")
            return result

        self.invoke.side_effect = model
        lesson = self.command("FIFO")
        self.assertEqual(lesson["question_type"], "multiple_choice")
        self.assertEqual(len(lesson["choices"]), 4)
        self.assertNotIn("correct_choice", lesson)
        self.command("--reply", "B")
        scheduled, = self.command(command="review")["reviews"]
        self.assertEqual(scheduled["stage"], 0)
        self.assertEqual(scheduled["due"], "2026-06-02")

    def test_scripted_teaching_keeps_context_between_replies(self):
        def model(operation, instructions, payload):
            result = self.model_reply(operation, instructions, payload)
            if operation == "teach_turn" and payload["reply"]:
                result.update(question=None, blocks=[{
                    "text": "The queue uses arrival order to decide what to serve.", "ids": [2],
                }])
            return result

        self.invoke.side_effect = model
        self.assertEqual(self.command()["status"], "idle")
        self.assertEqual(self.command("FIFO")["question"], "Which request is served first?")
        response = self.command("--reply", "How does it work?")
        self.assertIn("The queue uses arrival order", response["blocks"][0]["text"])
        self.command("--reply", "What about a later arrival?")
        payload = self.invoke.call_args.args[2]
        self.assertEqual(payload["reply"], "What about a later arrival?")
        self.assertEqual(payload["history"][-1]["student"], "How does it work?")

    def test_assisted_answer_does_not_complete_a_retention_review(self):
        clock = self.enterContext(patch("backend.study.teaching.date"))
        clock.today.return_value = date(2026, 6, 1)

        def model(operation, instructions, payload):
            result = self.model_reply(operation, instructions, payload)
            if operation == "teach_turn" and payload["review_test"]:
                result.update(blocks=[], question="Which request is removed first from A, B, C?")
            return result

        self.invoke.side_effect = model
        self.command("FIFO")
        self.command("--reply", "The request that arrives first.")
        clock.today.return_value = date(2026, 6, 2)
        self.command("--start", command="review")
        self.command("--reply", "Can I have a hint?")
        self.command("--reply", "The request that arrives first.")
        scheduled, = self.command(command="review")["reviews"]
        self.assertEqual(scheduled["stage"], 1)
        self.assertTrue(scheduled["ready"])

    def create_class(self, class_id):
        with storage.locked(self.root):
            storage.commit(self.root, {f"study/classes/{class_id}/class.json": b"{}"}, set())

    def set_instructions(self, instructions):
        metadata = json.dumps({"name": "Queueing", "instructions": instructions}).encode()
        with storage.locked(self.root):
            storage.commit(self.root, {"study/course.json": metadata}, set())

    def test_class_chats_resume_and_share_current_teaching_instructions(self):
        first_id, second_id = "a" * 32, "b" * 32
        self.create_class(first_id)
        self.create_class(second_id)
        self.set_instructions("Use examples from real queues.")

        def model(operation, instructions, payload):
            result = self.model_reply(operation, instructions, payload)
            if operation == "teach_turn" and payload["reply"] is None:
                result.update(question=f"What is the first request in {payload['request']}?",
                              question_type="multiple_choice", correct_choice="A",
                              choices=["First arrival", "Last arrival", "Randomly", "Highest priority"])
            return result

        self.invoke.side_effect = model
        first = teaching.teach(self.root, class_id=first_id, text="FIFO class one", invoke=self.invoke)
        second = teaching.teach(self.root, class_id=second_id, text="FIFO class two", invoke=self.invoke)
        self.assertNotEqual(first["question"], second["question"])
        self.assertEqual(first["course"], "Queueing")
        self.assertIn("Use examples from real queues.", self.invoke.call_args.args[1])
        self.assertNotIn("Use examples from real queues.", (self.root / first["prompt_path"]).read_text())
        self.assertEqual(len(teaching.reviews(self.root)["reviews"]), 1)

        self.invoke.reset_mock()
        opened = teaching.chat_open(self.root, first_id)
        self.assertEqual(opened["latest"]["question"], first["question"])
        self.assertEqual(opened["entries"][0], {"role": "student", "text": "FIFO class one"})
        self.assertNotIn("correct_choice", opened["entries"][1]["turn"])
        self.invoke.assert_not_called()
        self.set_instructions("Start each example with a diagram.")
        teaching.teach(self.root, class_id=first_id, text="Please give a hint", invoke=self.invoke,
                       expected_cursor=opened["cursor"])
        self.assertIn("Start each example with a diagram.", self.invoke.call_args.args[1])
        page = teaching.chat_open(self.root, first_id, limit=1)
        self.assertEqual(page["latest"]["turn"], 2)
        self.assertEqual(page["entries"][0]["text"], "Please give a hint")
        earlier = teaching.chat_open(self.root, first_id, before=page["next_before"], limit=1)
        self.assertEqual(earlier["entries"][0]["text"], "FIFO class one")
        self.assertIsNone(earlier["next_before"])
        self.assertEqual(teaching.chat_open(self.root, second_id)["latest"]["question"], second["question"])
        with self.assertRaisesRegex(teaching.ChatConflict, "chat advanced"):
            teaching.teach(self.root, class_id=first_id, text="A", invoke=self.invoke,
                           expected_cursor=opened["cursor"])

    def test_class_clarification_resumes_and_routes_plain_text_to_topic(self):
        class_id = "a" * 32
        self.create_class(class_id)

        def model(operation, instructions, payload):
            if operation == "plan_teaching" and payload["request"] == "Queues":
                return {"question": "Which queue discipline?"}
            return self.model_reply(operation, instructions, payload)

        self.invoke.side_effect = model
        teaching.teach(self.root, class_id=class_id, text="FIFO", invoke=self.invoke)
        teaching.teach(self.root, class_id=class_id, request="Queues", invoke=self.invoke)
        opened = teaching.chat_open(self.root, class_id)
        self.assertEqual(opened["latest"]["status"], "clarification")
        self.assertEqual(opened["entries"][-1]["turn"]["question"], "Which queue discipline?")
        result = teaching.teach(self.root, class_id=class_id, text="FIFO", invoke=self.invoke)
        self.assertEqual(result["turn"], 1)
        self.assertIsNone(self.invoke.call_args.args[2]["reply"])

    def test_course_review_keeps_class_state_and_requires_independent_recall(self):
        class_id = "a" * 32
        self.create_class(class_id)
        clock = self.enterContext(patch("backend.study.teaching.date"))
        clock.today.return_value = date(2026, 6, 1)

        def model(operation, instructions, payload):
            result = self.model_reply(operation, instructions, payload)
            if operation == "teach_turn" and payload["review_test"]:
                attempt = len(payload["earlier_questions"])
                result.update(blocks=[], question=f"Trace arrival order in scenario {attempt} for {clock.today()}.")
            if operation == "teach_turn" and payload["reply"] == "Hint, please":
                result.update(question=None)
            if operation == "teach_turn" and payload["reply"] == "Highest priority.":
                result.update(status="needs_practice", observation="Used priority instead of arrival order.")
            return result

        self.invoke.side_effect = model
        teaching.teach(self.root, class_id=class_id, text="FIFO", invoke=self.invoke)
        teaching.teach(self.root, class_id=class_id, text="The request that arrives first.", invoke=self.invoke)
        clock.today.return_value = date(2026, 6, 2)
        initial = teaching.teach(self.root, class_id="review", start_review=True, invoke=self.invoke)
        hint = teaching.teach(self.root, class_id="review", text="Hint, please", invoke=self.invoke)
        self.assertTrue(hint["review_test"])
        self.assertEqual(hint["question"], initial["question"])
        saved_review = teaching.chat_open(self.root, "review")
        self.assertEqual(saved_review["latest"]["question"], initial["question"])
        self.assertTrue(saved_review["entries"][-1]["turn"]["review_test"])
        self.assertEqual(teaching.chat_open(self.root, class_id)["latest"]["turn"], 2)
        resumed = teaching.teach(self.root, class_id="review", start_review=True, invoke=self.invoke)
        self.assertEqual(resumed["question"], initial["question"])
        teaching.teach(self.root, class_id="review", text="The request that arrives first.", invoke=self.invoke)
        self.assertTrue(teaching.reviews(self.root)["reviews"][0]["ready"])
        review = teaching.teach(self.root, class_id="review", start_review=True, invoke=self.invoke)
        self.assertNotEqual(review["question"], initial["question"])
        teaching.teach(self.root, class_id="review", text="The request that arrives first.", invoke=self.invoke)
        entry, = teaching.reviews(self.root)["reviews"]
        self.assertEqual(entry["due"], "2026-06-15")
        self.assertFalse(entry["ready"])
        clock.today.return_value = date(2026, 6, 15)
        teaching.teach(self.root, class_id="review", start_review=True, invoke=self.invoke)
        teaching.teach(self.root, class_id="review", text="Hint, please", invoke=self.invoke)
        teaching.teach(self.root, class_id="review", text="Highest priority.", invoke=self.invoke)
        entry, = teaching.reviews(self.root)["reviews"]
        self.assertEqual(entry["due"], "2026-06-16")
        self.assertEqual(entry["stage"], 2)

    def test_course_settings_change_during_generation_rejects_turn(self):
        class_id = "a" * 32
        self.create_class(class_id)
        self.set_instructions("Use examples.")
        teaching.teach(self.root, class_id=class_id, text="FIFO", invoke=self.invoke)

        def model(operation, instructions, payload):
            self.set_instructions("Use diagrams.")
            return self.model_reply(operation, instructions, payload)

        self.invoke.side_effect = model
        with self.assertRaisesRegex(teaching.ChatConflict, "changed during this turn"):
            teaching.teach(self.root, class_id=class_id, text="Please give a hint", invoke=self.invoke)
        opened = teaching.chat_open(self.root, class_id)
        self.assertEqual(opened["cursor"], 1)
        self.assertEqual(opened["latest"]["turn"], 1)

    def test_linked_legacy_session_keeps_the_saved_turn(self):
        initial = self.command("FIFO")
        self.assertFalse((self.root / "study/legacy-chat.json").exists())
        self.set_instructions("Use diagrams.")
        opened = teaching.chat_open(self.root, "legacy")
        self.assertEqual(opened["entries"][0]["turn"]["question"], initial["question"])
        teaching.teach(self.root, class_id="legacy", text="Please give a hint", invoke=self.invoke)
        entries = teaching.chat_open(self.root, "legacy")["entries"]
        self.assertEqual([entry["role"] for entry in entries], ["tutor", "student", "tutor"])
        self.assertEqual(entries[0]["turn"]["turn"], 1)
        self.assertEqual(self.command()["turn"], 2)

    def test_concurrent_review_completion_updates_the_queue_once(self):
        class_id = "a" * 32
        self.create_class(class_id)
        clock = self.enterContext(patch("backend.study.teaching.date"))
        clock.today.return_value = date(2026, 6, 1)

        def model(operation, instructions, payload):
            result = self.model_reply(operation, instructions, payload)
            if operation == "teach_turn" and payload["review_test"]:
                result.update(blocks=[], question="Which request leaves first if B arrives before A?")
            return result

        teaching.teach(self.root, class_id=class_id, text="FIFO", invoke=model)
        teaching.teach(self.root, class_id=class_id, text="The request that arrives first.", invoke=model)
        clock.today.return_value = date(2026, 6, 2)
        teaching.teach(self.root, class_id="review", start_review=True, invoke=model)

        def competing_model(operation, instructions, payload):
            teaching.teach(self.root, class_id="review", text="The request that arrives first.", invoke=model)
            return model(operation, instructions, payload)

        with self.assertRaisesRegex(teaching.ChatConflict, "changed during this turn"):
            teaching.teach(self.root, class_id="review", text="The request that arrives first.",
                           invoke=competing_model)
        review, = teaching.reviews(self.root)["reviews"]
        self.assertEqual(review["due"], "2026-06-15")
        self.assertEqual(review["stage"], 2)
        self.assertEqual(teaching.chat_open(self.root, "review")["cursor"], 2)

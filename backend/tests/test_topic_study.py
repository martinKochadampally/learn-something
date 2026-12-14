"""Exercise topic plans, quizzes, mastery, and timing with a deterministic model."""

from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from backend.persistence import storage
from backend.study import teaching
from backend.study import topic_sessions as topic_study


class TopicStudyTest(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        storage.init(self.root)
        self.chat = self.topic("class-1", "queue")
        self.now = datetime(2026, 6, 1, tzinfo=UTC)
        self.clock = self.enterContext(patch.object(topic_study, "_now", side_effect=lambda: self.now))
        self.invoke = Mock(side_effect=self.reply)
        self.sequence = 0
        self.fail_lesson = False
        self.extra_final_question = False

    def topic(self, class_id, name):
        path = f"wiki/{name}.md"
        (self.root / path).write_text(f"# {name}\nFIFO processes items in arrival order.\n")
        return {"class_id": class_id, "class_name": class_id, "chat_id": f"{class_id}-{name}",
                "title": name, "wiki_page_id": name, "wiki_path": path,
                "progress_path": f"study/classes/{class_id}/topics/{name}/progress.md"}

    def reply(self, operation, instructions, data):
        if operation == "topic_plan":
            return {"objectives": [{"goal": "Explain FIFO", "evidence": "Trace arrivals"}],
                    "sequence": ["Show a queue", "Trace arrivals"]}
        if operation == "topic_grade":
            return {"grades": [{"question_id": question["id"],
                               "correct": question["multiple_choice_correct"]
                               if question["type"] == "multiple_choice" else question["answer"] == "correct",
                               "feedback": "Explain the ordering."} for question in data["questions"]],
                    "next_step": "Practice with a new queue."}
        if self.fail_lesson:
            raise OSError("Provider temporarily unavailable")
        self.sequence += 1
        questions = [{"type": "short_answer", "prompt": f"Trace queue example {self.sequence}.",
                      "rubric": "Trace FIFO for the supplied scenario.",
                      "objective_ids": ["o1"], "application": data["final_check"]}]
        if data["final_check"] and self.extra_final_question:
            questions.append({"type": "multiple_choice", "prompt": f"Find the next item in example {self.sequence}.",
                              "objective_ids": ["o1"], "choices": ["New arrival", "Oldest arrival"],
                              "correct_choice": "Oldest arrival"})
        if data["recall_topics"]:
            questions.append({"type": "multiple_choice", "prompt": f"Recall example {self.sequence}.",
                              "recall_page_id": data["recall_topics"][0]["wiki_page_id"],
                              "choices": ["New arrival", "Oldest arrival"], "correct_choice": "Oldest arrival"})
        return {"explanation": "A queue orders processes by arrival time.", "duration_seconds": 60,
                "questions": questions}

    def start(self, chat=None, *, completed_topics=()):
        chat = chat or self.chat
        return topic_study.start_chat(self.root, chat, invoke=self.invoke, completed_topics=completed_topics)

    def submit(self, view, answer="correct", *, chat=None, elapsed=0, completed_topics=()):
        chat = chat or self.chat
        quiz_id = view["quiz"]["id"]
        topic_study.start_quiz(self.root, chat, quiz_id)
        self.now += timedelta(seconds=elapsed)
        answers = {"q1": answer}
        if len(view["quiz"]["questions"]) > 1:
            answers["q2"] = "New arrival"
        return topic_study.submit_quiz(self.root, chat, quiz_id, answers, invoke=self.invoke,
                                      completed_topics=completed_topics)

    def test_mastery_requires_a_fresh_application_round_and_records_a_single_milestone(self):
        first = self.start()
        self.assertEqual(first["status"], "quiz_pending")
        self.assertNotIn("rubric", first["quiz"]["questions"][0])
        self.assertIn("## Study plan", (self.root / self.chat["progress_path"]).read_text())
        self.assertEqual(self.start()["quiz"]["id"], first["quiz"]["id"])

        second = self.submit(first)
        self.assertEqual(second["status"], "quiz_pending")
        self.assertNotEqual(second["quiz"]["questions"][0]["prompt"], first["quiz"]["questions"][0]["prompt"])
        self.assertEqual(self.submit(second)["status"], "completed")
        count = self.invoke.call_count
        again = topic_study.submit_quiz(self.root, self.chat, first["quiz"]["id"], {}, invoke=self.invoke)
        self.assertEqual(again["status"], "completed")
        self.assertEqual(self.invoke.call_count, count)
        self.assertEqual((self.root / self.chat["progress_path"]).read_text().count("### Round "), 2)
        self.assertIn(self.chat["progress_path"], (self.root / "progress.md").read_text())
        self.assertEqual(topic_study.open_chat(self.root, self.chat)["status"], "completed")

    def test_lesson_visuals_are_saved_with_opening_and_followup_entries(self):
        trace = {"title": "Queue trace", "caption": "Front at left",
                 "steps": [{"label": "Serve A", "cells": [{"value": "A", "state": "active"},
                                                          {"value": "B", "state": "default"}]},
                           {"label": "B is next", "cells": [{"value": "B", "state": "result"}]}],
                 "outcome": "A leaves before B."}
        timing = {"title": "Study plan", "phases": [{"label": "Read", "minutes": 5},
                                                    {"label": "Practice", "minutes": 10}]}
        opening = "Use 15 minutes to study the queue.\n\n[[TIMING]]\n\nStart with `[A, B]`.\n\n[[TRACE]]"
        unformatted = "Use 15 minutes to study the queue. [[TIMING]]\nStart with `[A, B]`. [[TRACE]]"
        followup = "A is first because it arrived before B.\n\n[[TRACE]]"

        def with_visuals(operation, instructions, data):
            result = self.reply(operation, instructions, data)
            if operation == "topic_plan":
                result["opening_visual"] = "trace"
            elif operation == "topic_lesson":
                self.assertIn("[[TRACE]]", instructions)
                self.assertIn("trace", data.response_schema["properties"])
                if data["previous_feedback"]:
                    self.assertNotIn("trace", data.response_schema["required"])
                    result.update(explanation=followup, trace=trace)
                else:
                    self.assertIn("trace", data.response_schema["required"])
                    result.update(explanation=unformatted, trace=trace, timing=timing)
            return result

        self.invoke.side_effect = with_visuals
        first = self.start()
        self.assertEqual(first["entries"], [{"role": "tutor", "text": opening,
                                             "trace": trace, "timing": timing}])
        self.assertEqual(first["quiz"]["duration_seconds"], 60)
        second = self.submit(first, answer="incorrect")
        self.assertEqual(second["entries"][-1], {"role": "tutor", "text": followup, "trace": trace})
        self.assertEqual(topic_study.open_chat(self.root, self.chat)["entries"], second["entries"])

    def test_bad_optional_visuals_do_not_retry_or_show_placement_lines(self):
        cases = [
            ("Bad state", "\n\nA leaves before B. [[TRACE]]", "\n\nA leaves before B.",
             {"trace": {"title": "Queue", "steps": [{"label": "Serve A", "cells": [
                 {"value": "A", "state": "unknown"}]}], "outcome": "A first"}}),
            ("Missing trace", "\n\n[[TRACE]]", "", {}),
            ("Duplicate timing markers", "\n\nSchedule. [[TIMING]]\n\n[[TIMING]]", "\n\nSchedule.",
             {"timing": {"title": "Plan", "phases": [{"label": "Read", "minutes": 5}]}}),
            ("Multiple trailing markers", "\n\nSchedule. [[TIMING]] [[TIMING]]", "\n\nSchedule.",
             {"timing": {"title": "Plan", "phases": [{"label": "Read", "minutes": 5}]}}),
            ("Bad phase length", "\n\n[[TIMING]]", "",
             {"timing": {"title": "Plan", "phases": [{"label": "Read", "minutes": 0}]}}),
            ("Missing placement", "", "",
             {"timing": {"title": "Plan", "phases": [{"label": "Read", "minutes": 5}]}}),
        ]
        # Marker-looking code must survive the same cleanup used for optional visuals.
        prose = ("A leaves first.\n\n```text\n[[TRACE]]\n```\n\n~~~~\n[[TIMING]]\n~~~~"
                 "\n\nInline `literal\nwith a marker [[TRACE]]\ninside it`."
                 "\n\n- List item\n  continuation [[TRACE]]")
        for number, (name, markers, expected_suffix, visuals) in enumerate(cases):
            with self.subTest(name):
                def response(operation, instructions, data):
                    result = self.reply(operation, instructions, data)
                    if operation == "topic_lesson":
                        result.update(explanation=prose + markers, **visuals)
                    return result

                self.invoke.side_effect = response
                self.invoke.reset_mock()
                view = self.start(self.topic("class-1", f"fallback-{number}"))
                self.assertEqual(view["entries"], [{"role": "tutor", "text": prose + expected_suffix}])
                self.assertEqual([call.args[0] for call in self.invoke.call_args_list],
                                 ["topic_plan", "topic_lesson"])

    def test_deadline_persists_and_repeated_overtime_updates_profile(self):
        profile = "# Student\n\nPlease use short examples.  \n"
        (self.root / "student.md").write_text(profile)
        first = self.start()
        quiz_id = first["quiz"]["id"]
        started = topic_study.start_quiz(self.root, self.chat, quiz_id)["quiz"]
        topic_study.save_draft(self.root, self.chat, quiz_id, {"q1": "Draft"})
        self.now += timedelta(seconds=12)
        reopened = topic_study.start_quiz(self.root, self.chat, quiz_id)["quiz"]
        self.assertEqual(reopened["deadline"], started["deadline"])
        self.assertEqual(reopened["draft"], {"q1": "Draft"})

        second = self.submit(first, answer="incorrect", elapsed=61)
        third = self.submit(second, answer="incorrect", elapsed=61)
        self.assertEqual(third["quiz"]["duration_seconds"], 75)
        updated = (self.root / "student.md").read_text()
        self.assertTrue(updated.startswith(profile))
        self.assertIn("25% extra time", updated)
        self.assertEqual(updated.count("## Quiz pacing"), 1)

    def test_incorrect_current_question_keeps_the_final_check_open(self):
        self.extra_final_question = True
        final_check = self.submit(self.start())
        self.extra_final_question = False
        retry = self.submit(final_check)
        self.assertEqual(retry["status"], "quiz_pending")
        self.assertTrue(retry["feedback"][0]["correct"])
        self.assertFalse(retry["feedback"][1]["correct"])
        self.assertEqual(self.submit(retry)["status"], "completed")

    def test_retries_reuse_accepted_answers_and_assessment_without_extending_elapsed_time(self):
        first = self.start()
        self.fail_lesson = True
        with self.assertRaises(OSError):
            self.submit(first, elapsed=4)
        pending = topic_study.open_chat(self.root, self.chat)
        self.assertEqual(pending["status"], "grading")
        self.assertTrue(pending["quiz"]["submitted"])
        self.assertEqual(pending["quiz"]["draft"], {"q1": "correct"})
        self.now += timedelta(seconds=80)
        self.fail_lesson = False
        changed = self.submit(pending, answer="changed in another tab")
        self.assertEqual(changed["status"], "quiz_pending")
        self.assertEqual(sum(call.args[0] == "topic_grade" for call in self.invoke.call_args_list), 1)
        samples = json.loads((self.root / "study/quiz-pacing.json").read_text())["samples"]
        self.assertEqual(samples, ["comfortable"])

    def test_recall_is_same_class_only_and_missed_recall_does_not_block_mastery(self):
        for other in (self.topic("class-2", "other-course"), self.topic("class-1", "earlier")):
            second = self.submit(self.start(other), chat=other)
            self.assertEqual(self.submit(second, chat=other)["status"], "completed")
        choices = (self.topic("class-2", "other-course"), self.topic("class-1", "earlier"))
        first = self.start(completed_topics=choices)
        recall_question = first["quiz"]["questions"][1]
        self.assertEqual(recall_question["recall_topic"], "earlier")
        self.assertNotIn("correct_choice", recall_question)
        second = self.submit(first, completed_topics=choices)
        final = self.submit(second, completed_topics=choices)
        self.assertEqual(final["status"], "completed")
        self.assertFalse(final["feedback"][1]["correct"])

    def test_start_failure_keeps_plan_and_stale_quiz_cannot_replace_answers(self):
        self.fail_lesson = True
        with self.assertRaises(OSError):
            self.start()
        original = (self.root / self.chat["progress_path"]).read_bytes()
        self.fail_lesson = False
        first = self.start()
        self.assertEqual((self.root / self.chat["progress_path"]).read_bytes(), original)
        quiz_id = first["quiz"]["id"]
        topic_study.start_quiz(self.root, self.chat, quiz_id)
        with self.assertRaisesRegex(ValueError, "Answer every question"):
            topic_study.submit_quiz(self.root, self.chat, quiz_id, {}, invoke=self.invoke)
        self.submit(first)
        with self.assertRaises(teaching.ChatConflict):
            topic_study.save_draft(self.root, self.chat, quiz_id, {"q1": "Stale tab"})
        self.assertEqual(sum(call.args[0] == "topic_plan" for call in self.invoke.call_args_list), 1)

    def test_first_quiz_requires_grading_material_and_can_resume_with_reference_answers(self):
        def missing_rubric(operation, instructions, data):
            result = self.reply(operation, instructions, data)
            if operation == "topic_lesson":
                schema = data.response_schema["$defs"]["ShortAnswerQuestion"]
                self.assertIn("rubric", schema["required"])
                self.assertEqual(schema["properties"]["choices"]["maxItems"], 0)
                result["questions"][0].pop("rubric")
            return result

        self.invoke.side_effect = missing_rubric
        with self.assertRaisesRegex(ValueError, "rubric"):
            self.start()
        progress = self.root / self.chat["progress_path"]
        plan = progress.read_bytes()
        self.assertIsNone(topic_study.open_chat(self.root, self.chat)["quiz"])

        def reference_answers(operation, instructions, data):
            result = self.reply(operation, instructions, data)
            if operation == "topic_lesson" and not data["final_check"]:
                question, = result["questions"]
                question["answer"] = question.pop("rubric")
                alternate = {**question, "prompt": "Which request is picked first?"}
                alternate["correct_choice"] = alternate.pop("answer")
                result["questions"].append(alternate)
            if operation == "topic_grade":
                self.assertEqual([question["rubric"] for question in data["questions"]],
                                 ["Trace FIFO for the supplied scenario."] * 2)
            return result

        self.invoke.side_effect = reference_answers
        chat = self.start()
        self.assertEqual(chat["status"], "quiz_pending")
        self.assertEqual(progress.read_bytes(), plan)
        self.assertEqual(sum(call.args[0] == "topic_plan" for call in self.invoke.call_args_list), 1)
        for question in chat["quiz"]["questions"]:
            self.assertNotIn("rubric", question)
            self.assertNotIn("correct_choice", question)
        self.submit(chat)

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase

from backend.telemetry import Run


class TelemetryTest(TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "logs" / "events.jsonl"

    def events(self):
        return [json.loads(line) for line in self.path.read_text().splitlines()]

    def test_attempts_retries_and_validation(self):
        run = Run("ingest", self.path)
        call = run.record_call("compile", "openai", "example", 40, "ok", {
            "input_tokens": 1000, "output_tokens": 200, "total_tokens": 1200,
            "input_token_details": {"cache_read": 80, "secret": "private-text"},
            "output_token_details": {"reasoning": 12}, "response": "private-text",
        })
        run.diagnostic(call, "invalid_json")
        retry = run.record_call("compile", "openai", "example", 50, "timeout", None)
        run.record_call("split", "openai", "example", 10, "ok",
                        {"input_tokens": 100, "output_tokens": 20})
        run.finish("error")
        run.finish("error")

        totals = {"input_tokens": 1100, "output_tokens": 220, "total_tokens": 1320,
                  "attempts": 3, "incomplete_calls": 1, "cached_tokens": 80,
                  "reasoning_tokens": 12}
        self.assertEqual(run.summary(), {**totals, "by_model": {"openai/example": totals}})
        start, success, diagnostic, timeout, split, end = self.events()
        self.assertEqual(start["event"], "command_start")
        self.assertEqual(end["event"], "command_end")
        self.assertEqual(end["usage"], run.summary())
        self.assertEqual(end["outcome"], "error")
        self.assertEqual(success["duration_ms"], 40)
        self.assertEqual((diagnostic["call_id"], diagnostic["code"]), (call, "invalid_json"))
        self.assertEqual(timeout["call_id"], retry)
        self.assertNotEqual(call, retry)
        self.assertIsNone(timeout["input_tokens"])
        self.assertIsNone(timeout["total_tokens"])
        self.assertEqual(split["operation"], "split")
        self.assertNotIn("private-text", self.path.read_text())
        self.assertEqual(datetime.fromisoformat(start["timestamp"]).utcoffset(), timedelta(0))

    def test_duplicate_ingest_in_memory(self):
        run = Run("ingest", None)
        run.finish("duplicate")
        self.assertEqual(run.summary(), {"attempts": 0, "incomplete_calls": 0, "by_model": {},
                                         "input_tokens": 0, "output_tokens": 0, "total_tokens": 0})
        self.assertEqual(run.warnings, [])

    def test_nested_search_and_partial_counts(self):
        run = Run("ask", None)
        for operation in ("rank_index", "rank_passages"):
            run.record_call(operation, "ollama", "shared", 3, "ok", {"output_tokens": 0})
        run.record_call("answer", "openai", "shared", 5, "ok", {"total_tokens": 7})
        summary = run.summary()
        self.assertEqual(summary["attempts"], 3)
        self.assertEqual(summary["incomplete_calls"], 3)
        self.assertEqual(summary["total_tokens"], 7)
        self.assertEqual(summary["by_model"]["ollama/shared"]["attempts"], 2)
        summary["by_model"]["openai/shared"]["attempts"] = 99
        self.assertEqual(run.summary()["by_model"]["openai/shared"]["attempts"], 1)

    def test_log_failure_warns_once_and_accounting_continues(self):
        run = Run("ask", self.path)
        self.path.unlink()
        self.path.mkdir()
        call = run.record_call("rank", "ollama", "example", 1, "error", None)
        run.diagnostic(call, "fallback")
        run.finish("ok")
        self.assertEqual(len(run.warnings), 1)
        self.assertEqual(run.summary()["attempts"], 1)

    def test_concurrent_runs_append_independent_events(self):
        barrier = Barrier(2)

        def run_command(command):
            run = Run(command, self.path)
            barrier.wait(timeout=5)
            for _ in range(30):
                run.record_call("rank", "ollama", "example", 1, "ok",
                                {"input_tokens": 2, "output_tokens": 3})
            run.finish("ok")
            return run.run_id

        with ThreadPoolExecutor(max_workers=2) as pool:
            commands = ["ask", "search"]
            ids = list(pool.map(run_command, commands))
        self.assertNotEqual(*ids)
        events = self.events()
        self.assertEqual(len(events), 64)
        for run_id, command in zip(ids, commands):
            own = [event for event in events if event["run_id"] == run_id]
            self.assertEqual({event["command"] for event in own}, {command})
            self.assertEqual(own[0]["event"], "command_start")
            attempts = own[1:-1]
            self.assertEqual({event["event"] for event in attempts}, {"model_attempt"})
            self.assertEqual(len({event["call_id"] for event in attempts}), 30)
            self.assertEqual(own[-1]["usage"]["total_tokens"], 150)

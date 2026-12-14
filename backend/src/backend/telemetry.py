"""Command-scoped accounting and structured operational events."""

import json
import logging
import re
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from uuid import uuid4


class _JsonLines(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        path = record.event_path
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record.event_data, allow_nan=False) + "\n")


_logger = logging.Logger(__name__, logging.INFO)
_logger.addHandler(_JsonLines())

_TOKEN_FIELDS = ("input_tokens", "output_tokens", "total_tokens")


def _code(value: str) -> str:
    return value if re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value) else "unknown"


def _count(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _counts(usage: dict | None) -> dict:
    usage = usage or {}
    counts = {key: _count(usage.get(key)) for key in _TOKEN_FIELDS}
    if counts["total_tokens"] is None and all(counts[k] is not None for k in _TOKEN_FIELDS[:2]):
        counts["total_tokens"] = counts["input_tokens"] + counts["output_tokens"]
    for key, group, detail in (
        ("cached_tokens", "input_token_details", "cache_read"),
        ("reasoning_tokens", "output_token_details", "reasoning"),
    ):
        value = _count(usage.get(key))
        if value is None and isinstance(usage.get(group), dict):
            value = _count(usage[group].get(detail))
        if value is not None:
            counts[key] = value
    return counts


def _empty_totals() -> dict:
    return dict.fromkeys((*_TOKEN_FIELDS, "attempts", "incomplete_calls"), 0)


class Run:
    """Collect normalized model usage across all operations in a command."""

    def __init__(self, command: str, path: Path | None):
        self.run_id = uuid4().hex
        self.last_call_id: str | None = None
        self.command = _code(command)
        self.warnings: list[str] = []
        self._path = path
        self._lock = Lock()
        self._totals = _empty_totals()
        self._by_model: dict[str, dict] = {}
        self._finished = False
        self._event("command_start")

    def _event(self, event: str, **fields) -> None:
        if self._path is None:
            return
        data = {"timestamp": datetime.now(UTC).isoformat(), "event": event,
                "run_id": self.run_id, "command": self.command, **fields}
        try:
            _logger.info(event, extra={"event_path": self._path, "event_data": data})
        except OSError:
            self.warnings.append("Could not write the operational log.")
            self._path = None

    def record_call(self, operation: str, provider: str, model: str, duration_ms: float,
                    outcome: str, usage: dict | None) -> str:
        call_id = uuid4().hex
        counts = _counts(usage)
        incomplete = any(counts[key] is None for key in _TOKEN_FIELDS)
        with self._lock:
            self.last_call_id = call_id
            model_key = f"{provider}/{model}"
            if model_key not in self._by_model:
                self._by_model[model_key] = _empty_totals()
            for totals in (self._totals, self._by_model[model_key]):
                totals["attempts"] += 1
                totals["incomplete_calls"] += int(incomplete)
                for key, value in counts.items():
                    if value is not None:
                        totals[key] = totals.get(key, 0) + value
            self._event("model_attempt", call_id=call_id, operation=_code(operation),
                        provider=provider, model=model, duration_ms=duration_ms,
                        outcome=_code(outcome), **counts)
        return call_id

    def diagnostic(self, call_id: str | None, code: str) -> None:
        with self._lock:
            self._event("diagnostic", call_id=call_id, code=_code(code))

    def finish(self, outcome: str) -> None:
        with self._lock:
            if not self._finished:
                self._event("command_end", outcome=_code(outcome), usage=self._summary())
                self._finished = True

    def _summary(self) -> dict:
        return {**self._totals, "by_model": {k: v.copy() for k, v in self._by_model.items()}}

    def summary(self) -> dict:
        with self._lock:
            return self._summary()

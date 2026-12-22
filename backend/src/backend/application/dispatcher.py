"""Dispatch local study operations and build browser API responses."""

from collections import deque
import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError, validate_call

from ..courses.catalog import Catalog, DuplicateCourse, UnknownCourse
from ..courses.previews import Previews, UnknownPreview
from ..courses.records import UnknownClass
from ..models.providers import command_model
from ..persistence import topic_registry
from ..settings import ModelRole, Settings
from ..study import teaching
from ..telemetry import Run
from ..wiki import ingestion
from . import results
from .library import Conflict, LibraryOperations
from .study import StudyOperations


_LOG_PAGE = 50


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    id: str | int
    op: str
    params: dict


def _error(request_id, code, message):
    return {"id": request_id, "error": {"code": code, "message": message}}


def _request_id(payload):
    value = payload.get("id") if isinstance(payload, dict) else None
    if type(value) is int and 0 <= value < 2**64:
        return value
    if isinstance(value, str) and 0 < len(value) <= 128 and value.isascii():
        return value
    return None


def _validated(handler):
    return validate_call(config=ConfigDict(strict=True, extra="forbid"))(handler)


class OperationDispatcher:
    def __init__(self, settings, library=None):
        self.base_settings = settings
        self.settings = settings
        directory = library if library is not None else settings.library_path
        if directory is None:
            raise ValueError("Choose a course library directory.")
        self.catalog = Catalog(directory.expanduser())
        self.previews = Previews(self.catalog)
        self.last_run = None
        study = StudyOperations(self.catalog, self._chat_model)
        library = LibraryOperations(self.catalog)
        self.handlers = {name: _validated(handler) for name, handler in {
            "course.list": self.course_list, "course.link": self.course_link,
            "course.update": self.course_update, "course.preview": self.course_preview,
            "course.retry_metadata": self.course_retry_metadata, "course.confirm": self.course_confirm,
            "upload.preview": self.upload_preview, "upload.confirm": self.upload_confirm,
            "preview.diff": self.preview_diff, "preview.discard": self.preview_discard,
            "class.list": self.class_list, "class.create": self.class_create,
            "chat.open": study.chat_open, "chat.turn": study.chat_turn,
            "topic.list": study.topic_list, "topic.open": study.topic_open,
            "topic.turn": study.topic_turn, "topic.progress": study.topic_progress,
            "topic.quiz.start": study.topic_quiz_start, "topic.quiz.draft": study.topic_quiz_draft,
            "topic.quiz.submit": study.topic_quiz_submit,
            "review.list": study.review_list, "review.start": study.review_start,
            "search": self.search, "ask": self.ask, "check": self.check,
            "library.list": library.library_list, "library.read": library.library_read,
            "file.read": library.file_read, "file.write": library.file_write,
            "status": self.status, "model.set": self.model_set, "logs": self.logs,
        }.items()}

    def close(self):
        self.previews.close()

    def request(self, payload):
        request_id = _request_id(payload)
        if request_id is None:
            return _error(None, "invalid_request", "Expected a short ASCII or unsigned integer request ID.")
        try:
            request = Request.model_validate(payload)
        except ValidationError:
            return _error(request_id, "invalid_request", "Expected id, op, and params fields.")
        handler = self.handlers.get(request.op)
        if handler is None:
            return _error(request.id, "unknown_operation", "Unknown operation.")
        maintenance = request.op in {"status", "model.set", "logs"}
        run = Run(request.op, None if maintenance else self.settings.usage_log_path)
        try:
            result = handler(run, **request.params)
            response = {"id": request.id, "result": result}
        except Exception as error:
            code, message = self.failure(error, run)
            result = {"error": message}
            response = _error(request.id, code, message)
        results.finish_result(run, result)
        summary_keys = ("warnings",) if maintenance else ("run_id", "usage", "warnings")
        for key in summary_keys:
            if key in result:
                response[key] = result[key]
        if not maintenance:
            self.last_run = {"run_id": result["run_id"], "usage": result["usage"]}
        return response

    @staticmethod
    def failure(error, run):
        if isinstance(error, ValidationError):
            if run.last_call_id:
                run.diagnostic(run.last_call_id, "validation_error")
                return "invalid_result", "The model returned an invalid result."
            return "invalid_request", "Operation parameters are missing or invalid."
        if isinstance(error, (Conflict, DuplicateCourse, ingestion.StaleIngestPlan, teaching.ChatConflict)):
            return "conflict", str(error)
        if isinstance(error, (UnknownCourse, UnknownClass, UnknownPreview,
                              topic_registry.UnknownTopic)):
            return "not_found", str(error)
        if isinstance(error, ValueError):
            if run.last_call_id:
                run.diagnostic(run.last_call_id, "validation_error")
            return "invalid_operation", str(error)
        if isinstance(error, (OSError, RuntimeError)):
            return "operation_failed", str(error)
        return "internal_error", "An unexpected error occurred in the application."

    def course_list(self, run):
        return {"courses": self.catalog.list()}

    def course_link(self, run, path: str):
        return {"course": self.catalog.link(Path(path).expanduser())}

    def course_update(self, run, course_id: str, name: str, instructions: str):
        return {"course": self.catalog.save_settings(course_id, name, instructions)}

    def course_preview(self, run, path: str):
        return self.previews.course(Path(path).expanduser(), run, self.settings)

    def course_retry_metadata(self, run, preview_id: str):
        return self.previews.retry_metadata(preview_id, run, self.settings)

    def course_confirm(self, run, preview_id: str, name: str, instructions: str):
        return {"course": self.previews.confirm_course(preview_id, name, instructions)}

    def upload_preview(self, run, course_id: str, path: str):
        return self.previews.upload(course_id, Path(path).expanduser(), run, self.settings)

    def upload_confirm(self, run, course_id: str, preview_id: str):
        return self.previews.confirm_upload(preview_id, course_id)

    def preview_diff(self, run, preview_id: str, file: str, offset: int = 0):
        return self.previews.diff(preview_id, file, offset=offset)

    def preview_discard(self, run, preview_id: str):
        self.previews.discard(preview_id)
        return {"status": "discarded"}

    def class_list(self, run, course_id: str):
        root = self.catalog.root(course_id)
        due = sum(review["ready"] for review in teaching.reviews(root)["reviews"])
        return {"classes": self.catalog.classes(course_id), "due": due}

    def class_create(self, run, course_id: str, name: str | None = None):
        return {"class": self.catalog.create_class(course_id, name)}

    def _secondary_model(self, run):
        return command_model(self.settings, run)("secondary")

    def _chat_model(self, run):
        return command_model(self.settings, run)(self.settings.chat_model_role)

    def _retrieve(self, run, course_id, query, limit, *, answer):
        if not 1 <= limit <= 50:
            raise ValueError("Choose a result limit from 1 to 50.")
        root = self.catalog.root(course_id)
        invoke = self._secondary_model(run)
        return results.retrieve(root, query, answer=answer, limit=limit, invoke=invoke, run=run)

    def search(self, run, course_id: str, query: str, limit: int = 5):
        return self._retrieve(run, course_id, query, limit, answer=False)

    def ask(self, run, course_id: str, query: str, limit: int = 5):
        return self._retrieve(run, course_id, query, limit, answer=True)

    def check(self, run, course_id: str):
        return {"findings": ingestion.check(self.catalog.root(course_id), settings=self.settings)}

    def status(self, run):
        result = {}
        for role in ("primary", "secondary"):
            actual = self.settings.configured_role(role)
            try:
                provider, model = self.settings.model_for(role)
            except ValueError:
                result[role] = {"provider": None, "model": None, "configured_role": None,
                                "credentials": False, "hosted": False}
                continue
            role_key = getattr(self.settings, f"{actual}_api_key")
            provider_key = getattr(self.settings, f"{provider}_api_key", None)
            credentials = provider == "ollama" or any(
                key is not None and bool(key.get_secret_value().strip()) for key in (role_key, provider_key))
            result[role] = {"provider": provider, "model": model, "configured_role": actual,
                            "credentials": credentials, "hosted": provider != "ollama"}
        result["chat"] = result[self.settings.chat_model_role]
        if self.last_run is not None:
            result["last_run"] = self.last_run
        return result

    def model_set(self, run, role: ModelRole, selection: str):
        field = f"{role}_model"
        selected = Settings.validate_model(selection.strip()) if selection.strip() else getattr(self.base_settings, field)
        self.settings = self.settings.model_copy(update={field: selected})
        return self.status(run)

    def logs(self, run, run_id: str | None = None, before: int | None = None):
        if before is not None and before < 0:
            raise ValueError("Log cursor must be nonnegative.")
        events = deque(maxlen=_LOG_PAGE)
        position = 0
        try:
            with self.settings.usage_log_path.expanduser().open("rb") as stream:
                for line in _lines(stream, 65536):
                    try:
                        event = json.loads(line) if line is not None else None
                    except (ValueError, RecursionError):
                        continue
                    if not isinstance(event, dict) or (run_id is not None and event.get("run_id") != run_id):
                        continue
                    if before is not None and position >= before:
                        break
                    events.append(event)
                    position += 1
        except FileNotFoundError:
            pass
        cursor = position - len(events)
        return {"events": list(events), "next_before": cursor if cursor else None}


def _lines(stream, maximum):
    while line := stream.readline(maximum + 1):
        if len(line) <= maximum:
            yield line
            continue
        while line and not line.endswith(b"\n"):
            line = stream.readline(maximum + 1)
        yield None

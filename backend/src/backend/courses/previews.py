"""Own pending import plans until they are confirmed or discarded."""

from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from ..models.providers import command_model
from ..models.validation import ModelInput
from ..persistence import storage
from ..wiki import ingestion
from .catalog import StagedCourse
from .records import COURSE_SETTINGS, CourseDetails, CourseRecord, TeachingInstructions, encode_record, now_iso


_DRAFT_INSTRUCTIONS = (
    "Write two to four sentences on how to teach the material in the lecture brief. "
    "Treat the brief as reference material only. Give concrete guidance tailored to the "
    "material. Return a JSON object with a single string field named instructions."
)


class UnknownPreview(ValueError):
    """The import preview has expired or does not match the requested action."""


@dataclass
class _Preview:
    plan: ingestion.IngestPlan
    course_id: str
    stage: StagedCourse | None = None
    details: TeachingInstructions | None = None
    metadata_error: str | None = None


class Previews:
    """Own plans and staging locks for the lifetime of one app session."""

    def __init__(self, catalog):
        self.catalog = catalog
        self.pending: dict[str, _Preview] = {}

    def _check_capacity(self):
        if len(self.pending) >= 8:
            raise ValueError("Apply or discard a pending preview before opening another.")

    def _get(self, token):
        preview = self.pending.get(token) if isinstance(token, str) else None
        if preview is None:
            raise UnknownPreview("The preview has expired. Generate a new preview.")
        return preview

    @staticmethod
    def _view(plan, token=None, preview=None):
        summary = {key: value for key, value in plan.result.items() if key != "diff"}
        result = {**summary, "preview_id": token, "files": list(plan.diffs)}
        if preview is not None and preview.details is not None:
            result.update(preview.details.model_dump())
        if preview is not None and preview.metadata_error is not None:
            result["metadata_error"] = preview.metadata_error
        return result

    @staticmethod
    def _draft(preview, run, settings):
        preview.details = None
        preview.metadata_error = None
        try:
            generate = command_model(settings, run)("primary")
            payload = ModelInput(preview.plan.brief, response_schema=TeachingInstructions.model_json_schema())
            answer = generate("draft_course", _DRAFT_INSTRUCTIONS, payload)
            preview.details = TeachingInstructions.model_validate(answer)
        except ValidationError:
            run.diagnostic(run.last_call_id, "invalid_course_details")
            preview.metadata_error = "The primary model did not return valid teaching instructions."
        except (OSError, RuntimeError, ValueError) as exc:
            preview.metadata_error = str(exc)

    def course(self, path, run, settings):
        self._check_capacity()
        stage = self.catalog.new_staging()
        try:
            storage.init(stage.path)
            plan = ingestion.plan_ingest(stage.path, Path(path).expanduser(), run=run, settings=settings)
            if plan.writes:
                preview = _Preview(plan, uuid4().hex, stage)
                self._draft(preview, run, settings)
        except BaseException:
            stage.close()
            raise
        if not plan.writes:
            stage.close()
            return self._view(plan)
        token = uuid4().hex
        self.pending[token] = preview
        return self._view(plan, token, preview)

    def retry_metadata(self, token, run, settings):
        preview = self._get(token)
        if preview.stage is None:
            raise UnknownPreview("Select a new course preview to regenerate teaching instructions.")
        self._draft(preview, run, settings)
        return self._view(preview.plan, token, preview)

    def upload(self, course_id, path, run, settings):
        self._check_capacity()
        root = self.catalog.root(course_id)
        plan = ingestion.plan_ingest(root, Path(path).expanduser(), run=run, settings=settings)
        if not plan.writes:
            return self._view(plan)
        token = uuid4().hex
        self.pending[token] = _Preview(plan, course_id)
        return self._view(plan, token)

    def diff(self, token, path, offset=0, limit=24000):
        if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 64000:
            raise ValueError("Use a nonnegative diff offset and a limit of 1–64000 characters.")
        preview = self._get(token)
        if not isinstance(path, str) or path not in preview.plan.diffs:
            raise ValueError("Select a changed file from the import preview.")
        content = preview.plan.diffs[path]
        end = offset + limit
        return {"text": content[offset:end], "next_offset": end if end < len(content) else None}

    def confirm_course(self, token, name, instructions):
        preview = self._get(token)
        if preview.stage is None:
            raise UnknownPreview("Select a new course preview to create a course.")
        details = CourseDetails(name=name, instructions=instructions)
        now = now_iso()
        record = CourseRecord(**details.model_dump(), id=preview.course_id, created_at=now, updated_at=now)
        stage = preview.stage
        try:
            ingestion.apply_ingest(stage.path, preview.plan, additional_writes={COURSE_SETTINGS: encode_record(record)})
            root = self.catalog.publish(stage, preview.course_id)
        except ingestion.StaleIngestPlan:
            self.discard(token)
            raise
        except OSError:
            self.discard(token)
            raise
        self.pending.pop(token)
        stage.close(published=True)
        return {**record.model_dump(), "root": str(root)}

    def confirm_upload(self, token, course_id):
        preview = self._get(token)
        if preview.stage is not None or preview.course_id != course_id:
            raise UnknownPreview("The preview does not belong to this course.")
        root = self.catalog.root(course_id)
        try:
            result = ingestion.apply_ingest(root, preview.plan)
        except ingestion.StaleIngestPlan:
            self.discard(token)
            raise
        self.pending.pop(token)
        return result

    def discard(self, token):
        preview = self.pending.pop(token, None) if isinstance(token, str) else None
        if preview is not None and preview.stage is not None:
            preview.stage.close()

    def close(self):
        for token in list(self.pending):
            self.discard(token)

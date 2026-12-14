"""Persistent course and class metadata."""

from datetime import UTC, datetime
import re
import stat
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from ..persistence import storage


COURSE_SETTINGS = "study/course.json"
LEGACY_CLASS = "legacy"
RECORD_ID = re.compile(r"[0-9a-f]{32}\Z")
CLASS_RECORD = "study/classes/{}/class.json"
_CLASS_ACTIVITY = "study/classes/{}/chat.json"
_LEGACY_ACTIVITY = ("study/legacy-chat.json", "study/session.json")


class UnknownClass(ValueError):
    """The selected class does not belong to the course."""


def now_iso():
    return datetime.now(UTC).isoformat()


def validate_text(value, label, limit, multiline=False):
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text.")
    value = value.strip()
    if not 1 <= len(value) <= limit:
        raise ValueError(f"{label} must contain between 1 and {limit} characters.")
    if any(unicodedata.category(char) in {"Cc", "Cs"}
           and (not multiline or char not in "\n\t") for char in value):
        raise ValueError(f"{label} contains an unsupported character.")
    return value


class TeachingInstructions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instructions: str = Field(max_length=2000)

    @field_validator("instructions")
    @classmethod
    def valid_instructions(cls, value):
        return validate_text(value, "Teaching instructions", 2000, multiline=True)


class CourseDetails(TeachingInstructions):
    name: str = Field(max_length=160)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value):
        return validate_text(value, "Course name", 160)


class CourseRecord(CourseDetails):
    id: str = Field(pattern=r"^[0-9a-f]{32}$")
    created_at: str
    updated_at: str


class ClassRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[0-9a-f]{32}$")
    name: str
    created_at: str


def encode_record(record):
    return (record.model_dump_json(indent=2) + "\n").encode()


def _mtime(root, path):
    try:
        info = (root / path).lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISREG(info.st_mode):
        return datetime.fromtimestamp(info.st_mtime, UTC).isoformat()
    return None


def class_view(root, record):
    return {**record.model_dump(), "last_activity": _mtime(root, _CLASS_ACTIVITY.format(record.id))}


def legacy_view(root):
    for path in _LEGACY_ACTIVITY:
        if activity := _mtime(root, path):
            return {"id": LEGACY_CLASS, "name": "Existing chat", "last_activity": activity}
    raise UnknownClass("The existing chat is unavailable.")


def read_record(root, path, model):
    data = storage.read_file(root, path)
    if data is None:
        return None
    try:
        return model.model_validate_json(data)
    except ValidationError as exc:
        raise ValueError(f"Invalid metadata in {path}.") from exc


def read_class(root, class_id):
    """Read a named class belonging to this wiki while holding the wiki lock."""
    if not isinstance(class_id, str) or not RECORD_ID.fullmatch(class_id):
        raise UnknownClass("Select a class from this course.")
    record = read_record(root, CLASS_RECORD.format(class_id), ClassRecord)
    if record is None or record.id != class_id:
        raise UnknownClass("The selected class does not belong to the course.")
    return record

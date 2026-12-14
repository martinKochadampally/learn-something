"""Stored spaced reviews and their scheduling rules."""

from datetime import date, timedelta
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, TypeAdapter

from ..courses.records import COURSE_SETTINGS
from ..persistence import storage


REVIEW_PATH = "study/reviews.json"
_REVIEW_GAPS = (1, 13, 16, 30)
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
LessonText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class StudyScope(BaseModel, extra="forbid"):
    request: str
    topic: ShortText
    course: ShortText | None
    passages: dict[int, dict]

    @property
    def concept_id(self):
        return Path(next(iter(self.passages.values()))["wiki_path"]).stem

    @property
    def concept(self):
        return next(iter(self.passages.values()))["title"]


class Review(StudyScope):
    prompt: str
    due: date
    stage: int = Field(default=0, ge=0, le=len(_REVIEW_GAPS))
    questions: list[LessonText] = Field(default_factory=list)


REVIEW_RECORDS = TypeAdapter(dict[str, Review])


class CourseGuidance(BaseModel):
    name: str
    instructions: str


def read_course(data):
    return CourseGuidance.model_validate_json(data) if data is not None else None


def read_reviews(data):
    return REVIEW_RECORDS.validate_json(data) if data is not None else {}


def ordered_reviews(records):
    return sorted(records.values(), key=lambda review: (review.due, review.concept.casefold()))


def list_reviews(root: Path, *, today: date) -> dict:
    """List due and upcoming concepts without contacting the model."""
    root = Path(root).resolve()
    with storage.locked(root):
        records = read_reviews(storage.read_file(root, REVIEW_PATH))
        course = read_course(storage.read_file(root, COURSE_SETTINGS))
    return {"status": "reviews", "reviews": [
        {"concept": record.concept, "course": course.name if course else record.course, "due": record.due.isoformat(),
         "ready": record.due <= today, "stage": record.stage}
        for record in ordered_reviews(records)
    ]}


def update_review(records, record, scope, details, prompt, lesson, previous, *,
                  today, new_topic, assisted, was_testing):
    if record is None and (lesson.question or previous and previous.question):
        record = Review(**details, prompt=prompt, due=today)
    if record is not None:
        if new_topic:
            record = Review(**details, prompt=prompt, due=record.due, stage=record.stage,
                            questions=record.questions)
        if lesson.question and (not record.questions or lesson.question != record.questions[-1]):
            record.questions = [*record.questions, lesson.question][-6:]
        counts_for_review = lesson.status == "needs_practice" or (lesson.status == "demonstrated" and not assisted)
        if record.due <= today and counts_for_review and (record.stage == 0 or was_testing):
            if lesson.status == "demonstrated":
                gap = _REVIEW_GAPS[min(record.stage, len(_REVIEW_GAPS) - 1)]
                record.stage = min(record.stage + 1, len(_REVIEW_GAPS))
            else:
                gap = 1
            record.due = today + timedelta(days=gap)
        records[scope.concept_id] = record
    return record

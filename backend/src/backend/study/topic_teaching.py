"""Load the teaching skill shipped with the topic tutor."""

from functools import cache
from importlib.resources import files


@cache
def teaching_skill() -> str:
    return files(__package__).joinpath("topic-teaching.md").read_text(encoding="utf-8").strip()

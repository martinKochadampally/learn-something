"""Markdown study records and adaptive quiz pacing."""

from datetime import datetime, timezone
import json
import re

from ..persistence import storage
from ..wiki import pages as wiki


PROFILE_PATH = "student.md"
PROGRESS_PATH = "progress.md"
EMPTY_PROFILE = """# Student

Fill in what you want your tutor to use. Update this file as your needs change.

## Goals and deadlines

## Prior knowledge and topics I find difficult

## Helpful explanations and practice formats

## Pace, session length, and accessibility needs

## How I prefer hints and feedback
"""
EMPTY_PROGRESS = "# Study progress\n"
PACING_PATH = "study/quiz-pacing.json"
_PACING_START = "<!-- learn-something:quiz-pacing -->"
_PACING_END = "<!-- /learn-something:quiz-pacing -->"
PACING_BLOCK = re.compile(re.escape(_PACING_START) + r".*?" + re.escape(_PACING_END), re.S)


def read_text(root, path):
    data = storage.read_file(root, path)
    return data.decode() if data is not None else ""


def study_plan_markdown(chat, plan):
    lines = [f"# {wiki.label(chat['title'])}", "", "## Study plan", "", "### Objectives", ""]
    for objective in plan["objectives"]:
        lines.extend([f"- {wiki.label(objective['goal'])}", f"  - Evidence — {wiki.label(objective['evidence'])}"])
    lines.extend(["", "### Teaching sequence", ""])
    lines.extend(f"{number}. {wiki.label(step)}" for number, step in enumerate(plan["sequence"], 1))
    lines.extend(["", "## Progress", ""])
    return "\n".join(lines) + "\n"


def read_pacing(root):
    return json.loads(read_text(root, PACING_PATH) or '{"extra_steps":0,"samples":[]}')


def update_pacing(pace, quiz):
    elapsed = quiz["submission"]["elapsed_seconds"]
    allowance = quiz["duration_seconds"]
    sample = "overtime" if elapsed > allowance else "comfortable" if elapsed <= allowance * 0.75 else "on time"
    samples = [*pace["samples"], sample][-5:]
    steps = pace["extra_steps"]
    if samples[-2:] == ["overtime"] * 2 and steps < 3:
        steps += 1
    elif samples[-3:] == ["comfortable"] * 3 and steps:
        steps -= 1
    return {"extra_steps": steps, "samples": [] if steps != pace["extra_steps"] else samples}


def profile_with_pacing(root, pace):
    existing = read_text(root, PROFILE_PATH) or EMPTY_PROFILE
    extra = pace["extra_steps"] * 25
    timing = f"Allow {extra}% extra time based on recent quiz completion times." if extra else "Use the tutor’s recommended time."
    samples = ", ".join(pace["samples"])
    summary = f"\n- Recent rounds since the last adjustment — {samples}." if samples else ""
    block = f"{_PACING_START}\n## Quiz pacing\n\n- {timing}{summary}\n{_PACING_END}"
    if PACING_BLOCK.search(existing):
        return PACING_BLOCK.sub(lambda _: block, existing, count=1)
    separator = "\n" if existing.endswith("\n") else "\n\n"
    return existing + separator + block + "\n"


def quiz_round_markdown(root, chat, state, quiz):
    original = read_text(root, chat["progress_path"])
    timestamp = datetime.fromisoformat(quiz["submission"]["submitted_at"]).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"### Round {len(state['graded_quizzes'])} — {timestamp}", ""]
    if state["completed"]:
        lines.append("Mastery demonstrated. Topic completed.")
    objectives = state["plan"]["objectives"]
    demonstrated = set(state["demonstrated"])
    met = ", ".join(wiki.label(item["goal"]) for item in objectives if item["id"] in demonstrated)
    gaps = ", ".join(wiki.label(item["goal"]) for item in objectives if item["id"] not in demonstrated)
    if met:
        lines.append(f"- Demonstrated — {met}")
    if gaps:
        lines.append(f"- Still practicing — {gaps}")
    for row in state["feedback"]:
        label = f"Recall · {wiki.label(row['recall_topic'])}" if row["recall_topic"] else "Quiz feedback"
        result = "Correct" if row["correct"] else "Needs practice"
        lines.append(f"- {label} · {result} — {wiki.label(row['feedback'])}")
    if not state["completed"]:
        lines.append(f"- Next — {wiki.label(state['next_step'])}")
    return original.rstrip() + "\n\n" + "\n".join(lines) + "\n"


def course_milestone(root, chat):
    existing = read_text(root, PROGRESS_PATH) or EMPTY_PROGRESS
    class_marker = f"<!-- learn-something:class:{chat['class_id']} -->"
    start = existing.find(class_marker)
    title = wiki.label(chat["title"])
    milestone = f"- [{title}]({chat['progress_path']}) · Completed"
    if start < 0:
        heading = wiki.label(chat.get("class_name") or "Class")
        return existing.rstrip() + f"\n\n{class_marker}\n## {heading} topic progress\n\n{milestone}\n"
    heading_start = existing.index("\n", start) + 1
    next_heading = existing.find("\n## ", heading_start)
    if next_heading < 0:
        return existing.rstrip() + f"\n{milestone}\n"
    group_end = existing.rfind("\n<!-- learn-something:class:", heading_start, next_heading)
    boundary = group_end if group_end >= 0 else next_heading
    return existing[:boundary].rstrip() + f"\n{milestone}\n\n" + existing[boundary:].lstrip("\n")


def lesson_progress_entry(session, review, *, was_testing):
    lesson = session.lesson
    topic = wiki.label(session.topic)
    if session.course:
        topic = f"{wiki.label(session.course)} / {topic}"
    statuses = {"unassessed": "Unassessed", "needs_practice": "Needs practice",
                "demonstrated": "Demonstrated in this reply"}
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"## {timestamp} — {topic}", "", f"- Status: {statuses[lesson.status]}"]
    if lesson.observation:
        lines.append(f"- Observation: {wiki.label(lesson.observation)}")
    if was_testing:
        lines.append("- Activity: Retention review")
    lines.append(f"- Next step: {wiki.label(lesson.next_step)}")
    if review is not None:
        lines.append(f"- Review for {wiki.label(review.concept)}: {review.due.isoformat()}")
    return "\n".join(lines) + "\n"

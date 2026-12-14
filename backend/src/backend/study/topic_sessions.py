"""Persist and advance a topic chat and its accepted quiz answers."""

from datetime import UTC, datetime, timedelta
import json
from pathlib import PurePosixPath

from ..courses.records import COURSE_SETTINGS
from ..persistence import storage
from . import progress, quiz as tutor
from .teaching import ChatConflict


def _now():
    return datetime.now(UTC)


def _state_path(chat):
    return PurePosixPath(chat["progress_path"]).with_name("session.json").as_posix()


def _load(root, chat):
    data = storage.read_file(root, _state_path(chat))
    return json.loads(data) if data is not None else None


def _encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def _save(root, chat, state, writes=None):
    storage.commit(root, {**(writes or {}), _state_path(chat): _encode(state)}, set())


def _status(state):
    if state is None or state["quiz"] is None and not state["completed"]:
        return "not_started"
    if state["completed"]:
        return "completed"
    return "grading" if state["quiz"]["submission"] is not None else "quiz_pending"


def state_status(root, chat):
    """Read the chat status without contacting the tutor."""
    with storage.locked(root):
        return _status(_load(root, chat))


def _view(chat, state):
    quiz = state["quiz"] if state else None
    public_quiz = None
    if quiz:
        keys = ("id", "type", "prompt", "choices", "recall_topic")
        questions = [{key: question[key] for key in keys} for question in quiz["questions"]]
        public_quiz = {key: quiz[key] for key in ("id", "duration_seconds", "started_at", "deadline", "draft")}
        public_quiz.update(questions=questions, submitted=quiz["submission"] is not None)
    return {
        "chat_id": chat["chat_id"], "title": chat["title"], "topic": chat["title"],
        "wiki_path": chat["wiki_path"], "progress_path": chat["progress_path"], "status": _status(state),
        "plan": state["plan"] if state else None, "entries": state["entries"] if state else [],
        "feedback": state["feedback"] if state else [], "quiz": public_quiz,
        "server_now": _now().isoformat(),
    }


def open_chat(root, chat):
    """Load the public chat, with keys and rubrics retained on the backend."""
    with storage.locked(root):
        return _view(chat, _load(root, chat))


def _page(root, chat, pages, limit):
    row = pages.get(chat["wiki_page_id"], {})
    path = row.get("path", chat["wiki_path"])
    return progress.read_text(root, path)[:limit]


def _context(root, chat, completed_topics):
    pages = storage.load(root)["pages"]
    text = _page(root, chat, pages, 22_000)
    if not text.strip():
        raise ValueError("The topic wiki page is missing or empty.")
    course = json.loads(progress.read_text(root, COURSE_SETTINGS) or "{}")
    profile = progress.PACING_BLOCK.sub("", progress.read_text(root, progress.PROFILE_PATH))
    recall = []
    for candidate in completed_topics:
        if (candidate.get("class_id") != chat["class_id"] or candidate["wiki_page_id"] == chat["wiki_page_id"]
                or _status(_load(root, candidate)) != "completed"):
            continue
        content = _page(root, candidate, pages, 4_000)
        if not content.strip():
            continue
        recap = progress.read_text(root, candidate["progress_path"])[-1200:]
        recall.append({"wiki_page_id": candidate["wiki_page_id"], "title": candidate["title"],
                       "text": content, "progress": recap})
        if len(recall) == 4:
            break
    return {"topic": chat["title"], "topic_page": text, "student": profile[:5_000],
            "course_guidance": course.get("instructions", ""), "recall_topics": recall}


def _install_lesson(state, entry, quiz, pace):
    quiz["duration_seconds"] = min(7200, round(quiz["base_duration_seconds"] * (1 + 0.25 * pace["extra_steps"])))
    state["entries"].append({"role": "tutor", **entry})
    state["question_history"].extend(question["prompt"] for question in quiz["questions"])
    state["quiz"] = quiz


def start_chat(root, chat, *, invoke, completed_topics=(), on_diagnostic=None):
    """Create the durable study plan before creating the first lesson."""
    with storage.locked(root):
        state = _load(root, chat)
        if _status(state) != "not_started":
            return _view(chat, state)
        context = _context(root, chat, completed_topics)
        if state is None:
            plan = tutor.make_plan(invoke, context, on_diagnostic)
            state = {"plan": plan, "quiz": None, "entries": [], "demonstrated": [], "feedback": [],
                     "next_step": None, "completed": False, "question_history": [], "graded_quizzes": []}
            _save(root, chat, state, {chat["progress_path"]: progress.study_plan_markdown(chat, plan).encode()})
    entry, quiz = tutor.make_lesson(invoke, context, state, on_diagnostic)
    with storage.locked(root):
        state = _load(root, chat)
        if _status(state) != "not_started":
            return _view(chat, state)
        _install_lesson(state, entry, quiz, progress.read_pacing(root))
        _save(root, chat, state)
        return _view(chat, state)


def _require_quiz(state, quiz_id):
    quiz = state["quiz"] if state else None
    if quiz is None or quiz["id"] != quiz_id:
        raise ChatConflict("That quiz is no longer active. Reload the topic chat.")
    return quiz


def start_quiz(root, chat, quiz_id):
    """Start the server-side clock once for this quiz."""
    with storage.locked(root):
        state = _load(root, chat)
        quiz = _require_quiz(state, quiz_id)
        if quiz["started_at"] is None:
            now = _now()
            quiz["started_at"] = now.isoformat()
            quiz["deadline"] = (now + timedelta(seconds=quiz["duration_seconds"])).isoformat()
            _save(root, chat, state)
        return _view(chat, state)


def _answers(quiz, answers, *, complete):
    questions = {question["id"]: question for question in quiz["questions"]}
    if not isinstance(answers, dict) or answers.keys() - questions.keys():
        raise ValueError("Answers must refer to questions in the active quiz.")
    cleaned = {}
    for key, value in answers.items():
        if not isinstance(value, str) or len(value) > 2000 or "\x00" in value:
            raise ValueError("Each answer must be text up to 2,000 characters.")
        if value.strip() and questions[key]["type"] == "multiple_choice" and value not in questions[key]["choices"]:
            raise ValueError("Choose one of the listed quiz options.")
        if value.strip():
            cleaned[key] = value
    if complete and cleaned.keys() != questions.keys():
        raise ValueError("Answer every question before submitting the quiz.")
    return cleaned


def save_draft(root, chat, quiz_id, answers):
    """Save a draft while the quiz remains open for answers."""
    with storage.locked(root):
        state = _load(root, chat)
        quiz = _require_quiz(state, quiz_id)
        if quiz["submission"] is not None:
            return _view(chat, state)
        if quiz["started_at"] is None:
            raise ValueError("Start the quiz before saving answers.")
        quiz["draft"] = _answers(quiz, answers, complete=False)
        _save(root, chat, state)
        return _view(chat, state)


def _assessment(state, quiz):
    assessment = quiz["assessment"]
    questions = {question["id"]: question for question in quiz["questions"]}
    grades = {grade["question_id"]: grade for grade in assessment["grades"]}
    demonstrated = set(state["demonstrated"])
    final_application = False
    passed_current_questions = True
    feedback = []
    for key, question in questions.items():
        grade = grades[key]
        if question["recall_page_id"] is None:
            passed_current_questions &= grade["correct"]
            if grade["correct"]:
                demonstrated.update(question["objective_ids"])
                final_application |= question["application"] and question["type"] == "short_answer"
        feedback.append({**grade, "prompt": question["prompt"], "recall_topic": question["recall_topic"]})
    state["demonstrated"] = sorted(demonstrated)
    state["feedback"] = feedback
    state["next_step"] = assessment["next_step"]
    objectives = {objective["id"] for objective in state["plan"]["objectives"]}
    state["completed"] = (quiz["final_check"] and passed_current_questions and final_application
                          and objectives <= demonstrated)


def _record(root, chat, state, quiz, followup):
    entries = state["entries"]
    answers = quiz["submission"]["answers"]
    entries.append({"role": "student", "text": "\n\n".join(
        f"{question['prompt']}\n{answers[question['id']]}" for question in quiz["questions"]
    )})
    entries.append({"role": "tutor", "text": "\n".join(
        f"- {('Recall · ' + row['recall_topic'] + ' — ') if row['recall_topic'] else ''}{row['feedback']}"
        for row in state["feedback"]
    )})
    state["graded_quizzes"].append(quiz["id"])
    pace = progress.update_pacing(progress.read_pacing(root), quiz)
    writes = {chat["progress_path"]: progress.quiz_round_markdown(root, chat, state, quiz).encode(),
              progress.PACING_PATH: _encode(pace), progress.PROFILE_PATH: progress.profile_with_pacing(root, pace).encode()}
    if state["completed"]:
        state["quiz"] = None
        entries.append({"role": "tutor", "text": "You demonstrated the study objectives and applied them independently. This topic is complete."})
        writes[progress.PROGRESS_PATH] = progress.course_milestone(root, chat).encode()
    else:
        entry, next_quiz = followup
        _install_lesson(state, entry, next_quiz, pace)
    _save(root, chat, state, writes)
    return _view(chat, state)


def submit_quiz(root, chat, quiz_id, answers, *, invoke, completed_topics=(), on_diagnostic=None):
    """Accept and time answers before calling the grader, then advance once."""
    with storage.locked(root):
        state = _load(root, chat)
        if state and quiz_id in state["graded_quizzes"]:
            return _view(chat, state)
        quiz = _require_quiz(state, quiz_id)
        if quiz["started_at"] is None:
            raise ValueError("Start the quiz before submitting answers.")
        if quiz["submission"] is None:
            now = _now()
            accepted = _answers(quiz, answers, complete=True)
            elapsed = max(0, (now - datetime.fromisoformat(quiz["started_at"])).total_seconds())
            quiz["draft"] = accepted
            quiz["submission"] = {"answers": accepted, "submitted_at": now.isoformat(), "elapsed_seconds": elapsed}
            _save(root, chat, state)

    assessment = quiz["assessment"]
    if assessment is None:
        assessment = tutor.grade(invoke, quiz, state["plan"], on_diagnostic)
    with storage.locked(root):
        state = _load(root, chat)
        if quiz_id in state["graded_quizzes"]:
            return _view(chat, state)
        quiz = _require_quiz(state, quiz_id)
        if quiz["assessment"] is None:
            quiz["assessment"] = assessment
            _save(root, chat, state)
        _assessment(state, quiz)
        if state["completed"]:
            return _record(root, chat, state, quiz, None)
        context = _context(root, chat, completed_topics)

    followup = tutor.make_lesson(invoke, context, state, on_diagnostic)
    with storage.locked(root):
        current = _load(root, chat)
        if quiz_id in current["graded_quizzes"]:
            return _view(chat, current)
        return _record(root, chat, state, quiz, followup)

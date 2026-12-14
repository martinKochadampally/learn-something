"""Browser operations for topic quizzes, saved chats, and reviews."""

from ..courses.records import LEGACY_CLASS, UnknownClass
from ..persistence import storage, topic_registry
from ..study import progress, teaching, topic_sessions


def chat_root(catalog, course_id, class_id):
    if class_id != "review":
        catalog.class_record(course_id, class_id)
    return catalog.root(course_id)


class StudyOperations:
    def __init__(self, catalog, model_for_run):
        self.catalog = catalog
        self.model_for_run = model_for_run

    def chat_open(self, run, course_id: str, class_id: str, before: int | None = None):
        root = chat_root(self.catalog, course_id, class_id)
        return teaching.chat_open(root, class_id, before=before)

    def _teach(self, root, class_id, run, **turn):
        invoke = self.model_for_run(run)
        latest = teaching.teach(root, class_id=class_id, invoke=invoke,
                                on_diagnostic=lambda code: run.diagnostic(run.last_call_id, code),
                                **turn)
        result = teaching.chat_open(root, class_id)
        if latest["status"] == "no_review":
            result["latest"] = latest
        if latest.get("warnings"):
            result["warnings"] = latest["warnings"]
        return result

    def chat_turn(self, run, course_id: str, class_id: str, text: str, topic: bool = False,
                  expected_cursor: int | None = None):
        root = chat_root(self.catalog, course_id, class_id)
        turn = {"request": text} if topic else {"text": text}
        return self._teach(root, class_id, run, expected_cursor=expected_cursor, **turn)

    def _topic_root(self, course_id, class_id):
        if class_id in (LEGACY_CLASS, "review"):
            raise UnknownClass("Select a class with topic chats.")
        return chat_root(self.catalog, course_id, class_id)

    @staticmethod
    def _completed_topics(root, chat):
        return [row for row in topic_registry.list_topics(root, chat["class_id"])
                if row["chat_id"] and row["chat_id"] != chat["chat_id"]
                and topic_sessions.state_status(root, row) == "completed"]

    def _topic_model(self, run):
        return {"invoke": self.model_for_run(run),
                "on_diagnostic": lambda code: run.diagnostic(run.last_call_id, code)}

    def topic_list(self, run, course_id: str, class_id: str):
        root = self._topic_root(course_id, class_id)
        record = self.catalog.class_record(course_id, class_id)
        topics = topic_registry.list_topics(root, class_id)
        for row in topics:
            row["status"] = topic_sessions.state_status(root, row) if row["chat_id"] else "not_started"
        return {"topics": topics, "class_name": record["name"], "has_history": bool(record["last_activity"])}

    def topic_open(self, run, course_id: str, class_id: str, wiki_page_id: str):
        root = self._topic_root(course_id, class_id)
        chat = topic_registry.reserve(root, class_id, wiki_page_id)
        if chat["setup_status"] == "ready":
            return topic_sessions.open_chat(root, chat)
        result = topic_sessions.start_chat(root, chat, completed_topics=self._completed_topics(root, chat),
                                           **self._topic_model(run))
        topic_registry.mark_ready(root, class_id, chat["chat_id"])
        return result

    def topic_turn(self, run, course_id: str, class_id: str, chat_id: str, text: str,
                   expected_cursor: int | None = None):
        root = self._topic_root(course_id, class_id)
        chat = topic_registry.get(root, class_id, chat_id)
        if topic_sessions.state_status(root, chat) == "completed":
            raise ValueError("This topic chat is complete.")
        raise ValueError("Continue this topic through its quiz.")

    def topic_progress(self, run, course_id: str, class_id: str, chat_id: str):
        root = self._topic_root(course_id, class_id)
        chat = topic_registry.get(root, class_id, chat_id)
        path = chat["progress_path"]
        with storage.locked(root):
            text = progress.read_text(root, path)
        return {"text": text, "path": path}

    def topic_quiz_start(self, run, course_id: str, class_id: str, chat_id: str, quiz_id: str):
        root = self._topic_root(course_id, class_id)
        return topic_sessions.start_quiz(root, topic_registry.get(root, class_id, chat_id), quiz_id)

    def topic_quiz_draft(self, run, course_id: str, class_id: str, chat_id: str, quiz_id: str,
                         answers: dict[str, str]):
        root = self._topic_root(course_id, class_id)
        return topic_sessions.save_draft(root, topic_registry.get(root, class_id, chat_id), quiz_id, answers)

    def topic_quiz_submit(self, run, course_id: str, class_id: str, chat_id: str, quiz_id: str,
                          answers: dict[str, str]):
        root = self._topic_root(course_id, class_id)
        chat = topic_registry.get(root, class_id, chat_id)
        return topic_sessions.submit_quiz(root, chat, quiz_id, answers,
                                          completed_topics=self._completed_topics(root, chat), **self._topic_model(run))

    def review_list(self, run, course_id: str):
        return teaching.reviews(self.catalog.root(course_id))

    def review_start(self, run, course_id: str):
        return self._teach(self.catalog.root(course_id), "review", run, start_review=True)

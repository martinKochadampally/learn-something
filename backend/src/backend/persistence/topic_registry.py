"""Map a class and stable wiki page to its persistent topic chat."""

from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import stat
from uuid import uuid4

from ..courses.records import LEGACY_CLASS, read_class
from . import storage


_DATABASE = "study/topic-chats.sqlite3"
_SCHEMA = """
    CREATE TABLE IF NOT EXISTS topic_chats (
        chat_id TEXT PRIMARY KEY NOT NULL,
        class_id TEXT NOT NULL,
        wiki_page_id TEXT NOT NULL,
        progress_path TEXT UNIQUE NOT NULL,
        setup_status TEXT NOT NULL CHECK (setup_status IN ('reserved', 'ready')),
        UNIQUE (class_id, wiki_page_id)
    )
"""


class UnknownTopic(ValueError):
    """The wiki page or chat is unavailable in the selected class."""


def _pages(root):
    for page_id, page in storage.load(root)["pages"].items():
        path = Path(page["path"])
        if path.is_relative_to("wiki") and path.suffix.lower() == ".md" and path.name.lower() != "index.md":
            yield page_id, page


def _page(root, page_id):
    for candidate, page in _pages(root):
        if candidate == page_id:
            return page
    raise UnknownTopic("Choose a topic from this class’s wiki.")


def _regular(path):
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(mode):
        raise ValueError(f"Expected a regular file at {path.name}.")
    return True


@contextmanager
def _database(root, *, create=False):
    """Open SQLite while the caller holds the course's wiki lock."""
    path = Path(root).absolute() / _DATABASE
    exists = _regular(path)
    if not exists and not create:
        yield None
        return
    if not stat.S_ISDIR(path.parent.lstat().st_mode):
        raise ValueError("Expected a study directory for topic chats.")
    for suffix in ("-journal", "-wal", "-shm"):
        _regular(path.with_name(path.name + suffix))
    if not exists:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        os.close(os.open(path, flags, 0o600))

    db = sqlite3.connect(f"{path.as_uri()}?mode=rw", uri=True)
    try:
        db.row_factory = sqlite3.Row
        if create:
            db.execute(_SCHEMA)
        elif db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'topic_chats'").fetchone() is None:
            # The process may have stopped just after creating the database file.
            yield None
            return
        with db:
            yield db
    finally:
        db.close()


def _record(class_record, page_id, page, row=None):
    return {
        "class_id": class_record.id,
        "class_name": class_record.name,
        "wiki_page_id": page_id,
        "wiki_path": page["path"],
        "title": page["title"],
        "chat_id": row["chat_id"] if row is not None else None,
        "progress_path": row["progress_path"] if row is not None else None,
        "setup_status": row["setup_status"] if row is not None else "unstarted",
    }


def list_topics(root: Path, class_id: str) -> list[dict]:
    """List topics without creating chats or a database for an unused course."""
    if class_id == LEGACY_CLASS:
        return []
    with storage.locked(root):
        class_record = read_class(root, class_id)
        pages = sorted(_pages(root), key=lambda item: (item[1]["title"].casefold(), item[0]))
        with _database(root) as db:
            rows = {} if db is None else {row["wiki_page_id"]: row for row in db.execute(
                "SELECT * FROM topic_chats WHERE class_id = ?", (class_id,),
            )}
        return [_record(class_record, page_id, page, rows.get(page_id)) for page_id, page in pages]


def reserve(root: Path, class_id: str, wiki_page_id: str) -> dict:
    """Reserve the same chat and path across retries and concurrent starts."""
    with storage.locked(root):
        class_record = read_class(root, class_id)
        page = _page(root, wiki_page_id)
        with _database(root, create=True) as db:
            chat_id = uuid4().hex
            progress_path = f"study/classes/{class_id}/topics/{chat_id}/progress.md"
            db.execute(
                """INSERT INTO topic_chats (chat_id, class_id, wiki_page_id, progress_path, setup_status)
                   VALUES (?, ?, ?, ?, 'reserved') ON CONFLICT (class_id, wiki_page_id) DO NOTHING""",
                (chat_id, class_id, wiki_page_id, progress_path),
            )
            row = db.execute(
                "SELECT * FROM topic_chats WHERE class_id = ? AND wiki_page_id = ?", (class_id, wiki_page_id),
            ).fetchone()
        return _record(class_record, wiki_page_id, page, row)


def _chat(db, class_id, chat_id):
    row = None if db is None else db.execute(
        "SELECT * FROM topic_chats WHERE class_id = ? AND chat_id = ?", (class_id, chat_id),
    ).fetchone()
    if row is None:
        raise UnknownTopic("The topic chat does not belong to this class.")
    return row


def get(root: Path, class_id: str, chat_id: str) -> dict:
    """Find a chat and resolve its current wiki path through the page ID."""
    with storage.locked(root):
        class_record = read_class(root, class_id)
        with _database(root) as db:
            row = _chat(db, class_id, chat_id)
        page_id = row["wiki_page_id"]
        return _record(class_record, page_id, _page(root, page_id), row)


def mark_ready(root: Path, class_id: str, chat_id: str) -> dict:
    """Finish a reservation once the study plan has been saved."""
    with storage.locked(root):
        class_record = read_class(root, class_id)
        with _database(root) as db:
            row = _chat(db, class_id, chat_id)
            page_id = row["wiki_page_id"]
            page = _page(root, page_id)
            if storage.read_file(root, row["progress_path"]) is None:
                raise ValueError("Save the topic’s study plan before marking its chat ready.")
            db.execute("UPDATE topic_chats SET setup_status = 'ready' WHERE chat_id = ?", (chat_id,))
            row = _chat(db, class_id, chat_id)
        return _record(class_record, page_id, page, row)

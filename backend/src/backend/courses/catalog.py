"""Course library, links, and staged wiki publication."""

from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import shutil
import tempfile
from uuid import uuid4

from ..persistence import storage
from .records import (
    CLASS_RECORD, COURSE_SETTINGS, LEGACY_CLASS, RECORD_ID, ClassRecord, CourseDetails,
    CourseRecord, UnknownClass, class_view, encode_record, legacy_view, now_iso,
    read_class, read_record, validate_text,
)


_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


class UnknownCourse(ValueError):
    """The course ID is unrecognized or the linked wiki is unavailable."""


class DuplicateCourse(ValueError):
    """The wiki is already registered in this library."""


def _directory_sync(path):
    fd = os.open(path, _DIRECTORY_FLAGS)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@dataclass
class StagedCourse:
    path: Path
    fd: int

    def close(self, *, published=False):
        try:
            if not published:
                shutil.rmtree(self.path, ignore_errors=True)
        finally:
            os.close(self.fd)


class Catalog:
    """Find course wikis and update their metadata through wiki transactions."""

    def __init__(self, library: Path):
        self.library = Path(library).expanduser().resolve()
        self.managed = self.library / "courses"
        self.links = self.library / "links"
        self.staging = self.library / ".staging"
        self.library.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self._locked():
            for directory in (self.managed, self.links, self.staging):
                directory.mkdir(mode=0o700, exist_ok=True)
                if directory.is_symlink() or not directory.is_dir():
                    raise ValueError(f"Expected a library directory at {directory.name}.")
            self._recover_staging()

    @contextmanager
    def _locked(self):
        fd = os.open(self.library, _DIRECTORY_FLAGS)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)

    def _recover_staging(self):
        for path in self.staging.iterdir():
            if not RECORD_ID.fullmatch(path.name) or path.is_symlink() or not path.is_dir():
                continue
            try:
                fd = os.open(path, _DIRECTORY_FLAGS)
            except FileNotFoundError:
                continue
            try:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    continue
                shutil.rmtree(path, ignore_errors=True)
            finally:
                os.close(fd)

    def new_staging(self):
        with self._locked():
            path = self.staging / uuid4().hex
            path.mkdir(mode=0o700)
            fd = os.open(path, _DIRECTORY_FLAGS)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX)
            except BaseException:
                os.close(fd)
                raise
        return StagedCourse(path, fd)

    def publish(self, stage, course_id):
        destination = self.managed / course_id
        with self._locked():
            if destination.exists() or (self.links / f"{course_id}.json").exists():
                raise ValueError("A course with that identifier already exists.")
            stage.path.rename(destination)
            _directory_sync(self.managed)
            _directory_sync(self.staging)
        return destination

    def _entries(self):
        for path in self.managed.iterdir():
            if RECORD_ID.fullmatch(path.name) and not path.is_symlink() and path.is_dir():
                yield path.name, path
        for path in self.links.glob("*.json"):
            if RECORD_ID.fullmatch(path.stem) and not path.is_symlink() and path.is_file():
                yield path.stem, self._linked_root(path)

    def _linked_root(self, path):
        try:
            root = Path(json.loads(path.read_bytes())["root"])
            if root.is_absolute() and ".." not in root.parts:
                return root
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid linked course entry {path.name}.") from exc
        raise ValueError(f"Invalid linked course entry {path.name}.")

    def root(self, course_id):
        if not isinstance(course_id, str) or not RECORD_ID.fullmatch(course_id):
            raise UnknownCourse("Select a course from the course list.")
        managed = self.managed / course_id
        link = self.links / f"{course_id}.json"
        if managed.is_dir() and not managed.is_symlink():
            candidate = managed
        elif link.is_file() and not link.is_symlink():
            candidate = self._linked_root(link)
        else:
            raise UnknownCourse("The selected course is unavailable.")
        if candidate.resolve() != candidate or not candidate.is_dir():
            raise UnknownCourse("The linked wiki directory is unavailable.")
        return candidate

    def _settings(self, root, course_id):
        record = read_record(root, COURSE_SETTINGS, CourseRecord)
        if record is None or record.id != course_id:
            raise UnknownCourse("Course settings are missing or do not match this course.")
        return record

    def list(self):
        with self._locked():
            entries = list(self._entries())
        result = []
        for course_id, root in entries:
            if root.resolve() != root or not root.is_dir():
                continue
            with storage.locked(root):
                result.append({**self._settings(root, course_id).model_dump(), "root": str(root)})
        return sorted(result, key=lambda row: (row["name"].casefold(), row["id"]))

    def link(self, path):
        root = Path(path).expanduser().resolve(strict=True)
        if root.is_relative_to(self.staging):
            raise ValueError("Choose a published wiki directory.")
        with self._locked():
            entries = dict(self._entries())
            if root in entries.values():
                raise DuplicateCourse("That wiki already belongs to a course in this library.")
            with storage.locked(root):
                storage.load(root)
                record = read_record(root, COURSE_SETTINGS, CourseRecord)
                if record is None:
                    now = now_iso()
                    record = CourseRecord(
                        id=uuid4().hex,
                        name=" ".join(root.name.split())[:160] or "Existing wiki",
                        instructions="Teach from the cited course material and check understanding with short practice questions.",
                        created_at=now,
                        updated_at=now,
                    )
                    storage.commit(root, {COURSE_SETTINGS: encode_record(record)}, set())
                if not RECORD_ID.fullmatch(record.id) or record.id in entries:
                    raise ValueError("The wiki course identifier is invalid or already in use.")
                self._write_link(record.id, root)
        return {**record.model_dump(), "root": str(root)}

    def _write_link(self, course_id, root):
        with tempfile.NamedTemporaryFile(dir=self.links, prefix=".link-", delete=False) as stream:
            temp = Path(stream.name)
            try:
                stream.write(json.dumps({"root": str(root)}).encode())
                stream.flush()
                os.fsync(stream.fileno())
                temp.replace(self.links / f"{course_id}.json")
                _directory_sync(self.links)
            finally:
                temp.unlink(missing_ok=True)

    def settings(self, course_id):
        root = self.root(course_id)
        with storage.locked(root):
            return {**self._settings(root, course_id).model_dump(), "root": str(root)}

    def save_settings(self, course_id, name, instructions):
        details = CourseDetails(name=name, instructions=instructions)
        root = self.root(course_id)
        with storage.locked(root):
            record = self._settings(root, course_id).model_copy(
                update={**details.model_dump(), "updated_at": now_iso()},
            )
            storage.commit(root, {COURSE_SETTINGS: encode_record(record)}, set())
        return {**record.model_dump(), "root": str(root)}

    def classes(self, course_id):
        root = self.root(course_id)
        with storage.locked(root):
            rows = self._class_rows(root)
            try:
                rows.append(legacy_view(root))
            except UnknownClass:
                pass
        return sorted(rows, key=lambda row: row["last_activity"] or row.get("created_at", ""), reverse=True)

    def _class_rows(self, root):
        directory = root / "study/classes"
        if not directory.is_dir() or directory.is_symlink():
            return []
        return [self._class_record(root, path.name) for path in directory.iterdir()
                if RECORD_ID.fullmatch(path.name) and not path.is_symlink() and path.is_dir()]

    def _class_record(self, root, class_id):
        if class_id == LEGACY_CLASS:
            return legacy_view(root)
        return class_view(root, read_class(root, class_id))

    def class_record(self, course_id, class_id):
        root = self.root(course_id)
        with storage.locked(root):
            return self._class_record(root, class_id)

    def create_class(self, course_id, name=None):
        root = self.root(course_id)
        with storage.locked(root):
            if name is None:
                names = {row["name"].casefold() for row in self._class_rows(root)}
                number = next(i for i in range(1, len(names) + 2) if f"class {i}" not in names)
                name = f"Class {number}"
            record = ClassRecord(id=uuid4().hex, name=validate_text(name, "Class name", 160), created_at=now_iso())
            storage.commit(root, {CLASS_RECORD.format(record.id): encode_record(record)}, set())
        return {**record.model_dump(), "last_activity": None}

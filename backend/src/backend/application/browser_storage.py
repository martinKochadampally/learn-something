"""Choose and remember the browser app's course library."""

import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

from pydantic import ValidationError

from ..courses.records import RECORD_ID
from .dispatcher import OperationDispatcher, Request, _error, _request_id


def _xdg_base(name: str, fallback: Path) -> Path:
    path = Path(os.environ.get(name, ""))
    return path if path.is_absolute() else fallback


def _locations(home: Path) -> tuple[Path, Path]:
    if sys.platform == "darwin":
        return (home / "Library/Application Support/Learn Something",
                home / "Library/Preferences/Learn Something/storage.json")
    return (_xdg_base("XDG_DATA_HOME", home / ".local/share") / "learn-something",
            _xdg_base("XDG_CONFIG_HOME", home / ".config") / "learn-something/storage.json")


def _has_legacy_courses(path: Path) -> bool:
    return any(RECORD_ID.fullmatch(entry.name) and not entry.is_symlink() and entry.is_dir()
               for entry in (path / "courses").glob("*")) or any(
        RECORD_ID.fullmatch(entry.stem) and not entry.is_symlink() and entry.is_file()
        for entry in (path / "links").glob("*.json")
    )


class BrowserStorage:
    """Serve setup operations until a library is ready for study operations."""

    def __init__(self, settings, library: Path | None):
        self.settings = settings
        self.default, self.preference = _locations(Path.home())
        self.legacy = Path.home() / ".local/share/llm-wiki"
        if library is not None:
            self.override = "--library"
        elif settings.library_path is not None:
            self.override = "LIBRARY_PATH"
        else:
            self.override = None
        self.path = library if library is not None else settings.library_path
        self.operations = None
        self.opened = False
        self.error = None
        self._load()

    def _load(self):
        self.error = None
        try:
            if self.override:
                if not self.opened:
                    self.path = self.path.expanduser().resolve()
                self._open(self.path, create=not self.opened, existing=self.opened)
                return
            self.path = None
            try:
                saved = json.loads(self.preference.read_text(encoding="utf-8"))
            except FileNotFoundError:
                if _has_legacy_courses(self.legacy):
                    self.path = self.legacy.resolve()
                    self._open(self.path, remember=True)
                return
            if not isinstance(saved, str) or not Path(saved).is_absolute():
                raise ValueError("The saved storage folder is invalid.")
            self.path = Path(saved)
            self._open(self.path, existing=True)
        except (OSError, RuntimeError, ValueError) as error:
            self.error = str(error)

    def _open(self, path: Path, *, create=False, existing=False, remember=False):
        if create:
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not path.is_dir() or path.resolve() != path:
            raise ValueError(f"The storage folder is unavailable: {path}")
        if existing and not all((path / name).is_dir() for name in ("courses", "links")):
            raise ValueError(f"The saved course library is unavailable: {path}")
        with NamedTemporaryFile(dir=path, prefix=".storage-check-"):
            pass
        settings = self.settings
        if "usage_log_path" not in settings.model_fields_set:
            settings = settings.model_copy(update={"usage_log_path": path / "usage.jsonl"})
        operations = OperationDispatcher(settings, path)
        try:
            for directory in (operations.catalog.managed, operations.catalog.links, operations.catalog.staging):
                with NamedTemporaryFile(dir=directory, prefix=".storage-check-"):
                    pass
            if remember:
                self._save(path)
        except OSError:
            operations.close()
            raise
        self.operations = operations
        self.opened = True
        self.path = path
        self.error = None

    def _save(self, path: Path):
        self.preference.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with TemporaryDirectory(dir=self.preference.parent) as directory:
            pending = Path(directory) / self.preference.name
            with pending.open("w", encoding="utf-8") as stream:
                json.dump(str(path), stream)
                stream.flush()
                os.fsync(stream.fileno())
            pending.replace(self.preference)

    def _status(self):
        return {"ready": self.operations is not None, "default_path": str(self.default),
                "path": str(self.path) if self.path is not None else None,
                "override": self.override, "error": self.error}

    def request(self, payload):
        request_id = _request_id(payload)
        if request_id is None:
            return _error(None, "invalid_request", "Expected a short ASCII or unsigned integer request ID.")
        try:
            request = Request.model_validate(payload)
        except ValidationError:
            return _error(request_id, "invalid_request", "Expected id, op, and params fields.")

        if self.operations and not all(path.is_dir() for path in (
            self.path, self.operations.catalog.managed, self.operations.catalog.links, self.operations.catalog.staging,
        )):
            self.close()
            self.error = f"The storage folder is unavailable: {self.path}"

        if request.op == "storage.status" and not request.params:
            return {"id": request_id, "result": self._status()}
        if request.op == "storage.retry" and not request.params:
            if self.operations is None:
                self._load()
            return {"id": request_id, "result": self._status()}
        if request.op == "storage.select":
            if self.operations or self.override:
                return _error(request_id, "conflict", "The storage location is already configured.")
            value = request.params.get("path", "")
            if request.params.keys() - {"path"} or not isinstance(value, str) or "\x00" in value:
                return _error(request_id, "invalid_request", "Enter a valid storage folder path.")
            try:
                path = Path(value.strip()).expanduser() if value.strip() else self.default
                if not path.is_absolute():
                    raise ValueError("Enter an absolute folder path, such as /Users/me/Study.")
                path = path.resolve()
                same_folder = path == self.path
                self._open(path, create=not same_folder, existing=same_folder, remember=True)
            except (OSError, RuntimeError, ValueError) as error:
                return _error(request_id, "storage_error", str(error))
            return {"id": request_id, "result": self._status()}
        if self.operations is None:
            return _error(request_id, "storage_unavailable", "Set up your storage folder to continue.")
        return self.operations.request(payload)

    def close(self):
        if self.operations is not None:
            self.operations.close()
            self.operations = None

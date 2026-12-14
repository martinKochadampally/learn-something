"""Browser operations for wiki pages, archived sources, and study files."""

from hashlib import sha256
from pathlib import Path

from ..persistence import storage
from ..study import progress, teaching
from .study import chat_root


_MAX_EDIT = 256 * 1024
_FILES = {"profile": progress.PROFILE_PATH, "progress": progress.PROGRESS_PATH, "schema": "SCHEMA.md",
          "ingest_log": "log.md"}
_EDITABLE = {"profile", "schema"}


class Conflict(ValueError):
    """An editable resource changed since the client read it."""


def _text(data):
    return data.decode() if data is not None else ""


def _revision(data):
    return sha256(data).hexdigest() if data is not None else "missing"


class LibraryOperations:
    def __init__(self, catalog):
        self.catalog = catalog

    @staticmethod
    def _library(root):
        state = storage.load(root)
        pages = {"wiki/index.md": "Wiki index"}
        for page in state["pages"].values():
            path = Path(page["path"])
            pages[path.as_posix()] = page["title"]
            for folder in path.parents:
                if folder == Path("wiki"):
                    break
                pages.setdefault((folder / "index.md").as_posix(), folder.name)
        sources = {source["path"]: source["name"] for source in state["sources"].values()}
        return pages, sources

    def library_list(self, run, course_id: str):
        root = self.catalog.root(course_id)
        with storage.locked(root):
            pages, sources = self._library(root)
        return {"pages": [{"title": title, "path": path} for path, title in sorted(pages.items())],
                "sources": [{"name": name, "path": path} for path, name in sorted(sources.items())]}

    def library_read(self, run, course_id: str, path: str):
        root = self.catalog.root(course_id)
        relative, _, fragment = path.partition("#")
        with storage.locked(root):
            pages, sources = self._library(root)
            if relative in pages:
                contents = storage.read_file(root, relative)
                if contents is None:
                    raise ValueError("The wiki page is missing. Run the wiki check.")
                return {"text": _text(contents), "path": relative}
            if relative in sources:
                target = root / relative
                if not target.is_relative_to(root / "raw") or target.resolve() != target or not target.is_file():
                    raise ValueError("The archived source is missing or invalid. Run the wiki check.")
                return {"absolute_path": str(target), "path": relative, "location": fragment,
                        "filename": sources[relative]}
        raise ValueError("Choose a page or archived source from this course's library.")

    def file_read(self, run, course_id: str, kind: str, class_id: str | None = None):
        if kind == "prompt":
            if class_id is None:
                raise ValueError("Open a class before viewing its teaching strategy.")
            root = chat_root(self.catalog, course_id, class_id)
            path = teaching.chat_prompt_path(class_id)
        else:
            root = self.catalog.root(course_id)
            path = _FILES.get(kind)
            if path is None:
                raise ValueError("Unknown study file.")
        with storage.locked(root):
            data = storage.read_file(root, path)
        return {"text": _text(data), "path": path, "revision": _revision(data)}

    def file_write(self, run, course_id: str, kind: str, text: str, revision: str):
        if kind not in _EDITABLE:
            raise ValueError("This study file is read-only.")
        data = text.encode()
        if len(data) > _MAX_EDIT or "\x00" in text:
            raise ValueError("The study file is too large or contains invalid text.")
        root = self.catalog.root(course_id)
        path = _FILES[kind]
        with storage.locked(root):
            if revision != _revision(storage.read_file(root, path)):
                raise Conflict("The file changed after opening it. Reload before saving.")
            storage.commit(root, {path: data}, set())
        return {"status": "saved", "revision": _revision(data)}

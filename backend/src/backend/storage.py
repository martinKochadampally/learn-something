"""Wiki storage. Hold locked(root) across each read, search, or read/modify/commit."""

from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tomllib
import unicodedata
from uuid import uuid4


_MANIFEST = ".state/manifest.json"
_DEFAULTS = {
    "model": "deepseek-flash",
    "openai_model": "gpt-5-mini",
    "ollama_url": "http://localhost:11434",
    "ollama_model": "mistral:latest",
    "max_pages_per_folder": 20,
}
_SCHEMA = """# Study wiki editorial rules

Use a Study Concept page for a concept and a Source Summary for each lecture.
Give each page YAML frontmatter with type, title, a one-line description, and
a stable x-study-page-id. Cite claims with Markdown footnotes linking to the
archived original. Show its filename and page or slide number in the link text.
Keep earlier evidence and attribute disagreements to the respective lectures.
List each direct page and child index as `- [Title](relative-link) - description`.
Keep okf_version: "0.3" in the root index frontmatter.
"""
_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_TXN = re.compile(r"txn-[0-9a-f]{32}\.(stage|undo|done)")


@contextmanager
def _directory(base, parts=(), *, create=False):
    """Walk relative to pinned directories without following a symlink."""
    fd = os.dup(base)
    try:
        for part in parts:
            if create:
                try:
                    os.mkdir(part, dir_fd=fd)
                except FileExistsError:
                    pass
                else:
                    os.fsync(fd)
            child = os.open(part, _DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


@contextmanager
def _root(root, *, create=False):
    path = Path(root).absolute()
    if ".." in path.parts:
        raise ValueError(f"Parent traversal in wiki root: {root}")
    # macOS exposes its system temporary directories through /var and /tmp.
    if os.uname().sysname == "Darwin" and path.parts[1:2] in (("var",), ("tmp",)):
        alias = Path("/", path.parts[1])
        if alias.is_symlink() and alias.resolve() == Path("/private", alias.name):
            path = Path("/private", *path.parts[1:])
    anchor = os.open(path.anchor, _DIR_FLAGS)
    try:
        with _directory(anchor, path.parts[1:], create=create) as fd:
            yield fd
    finally:
        os.close(anchor)


def _path(name):
    if not isinstance(name, str) or "\x00" in name or "\\" in name:
        raise ValueError(f"Invalid wiki path: {name!r}")
    parts = name.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError(f"Expected a relative wiki file path: {name!r}")
    if parts[0].casefold() == ".state" and name != _MANIFEST:
        raise ValueError(f"Reserved storage path: {name!r}")
    return Path(name)


def _mode(base, path):
    try:
        with _directory(base, path.parts[:-1]) as parent:
            mode = os.stat(path.name, dir_fd=parent, follow_symlinks=False).st_mode
    except FileNotFoundError:
        return None
    if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
        raise ValueError(f"Expected a regular file or directory: {path}")
    return mode


def _read(base, path):
    with _directory(base, path.parts[:-1]) as parent:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError(f"Expected a regular file: {path}")
            return stream.read()


def load(root: Path) -> dict:
    with _root(root) as base:
        manifest = json.loads(_read(base, Path(_MANIFEST)))
    if (not isinstance(manifest, dict) or type(manifest.get("revision")) is not int
            or manifest["revision"] < 0 or not isinstance(manifest.get("pages"), dict)
            or not isinstance(manifest.get("sources"), dict)):
        raise ValueError("Invalid wiki manifest")
    return manifest


def config(root: Path) -> dict:
    with _root(root) as base:
        settings = _DEFAULTS | tomllib.loads(_read(base, Path("wiki.toml")).decode())
    for key in ("model", "openai_model", "ollama_url", "ollama_model"):
        if not isinstance(settings[key], str) or not settings[key].strip():
            raise ValueError(f"Expected a nonempty {key} in wiki.toml")
    limit = settings["max_pages_per_folder"]
    if type(limit) is not int or limit < 1:
        raise ValueError("Expected a positive max_pages_per_folder in wiki.toml")
    return {key: settings[key] for key in _DEFAULTS}


def _save(fd, name, data):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(name, flags, 0o600, dir_fd=fd), "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _unlink(fd, name):
    try:
        os.unlink(name, dir_fd=fd)
    except FileNotFoundError:
        pass


def _link_regular(src_fd, src, dst_fd, dst):
    os.link(src, dst, src_dir_fd=src_fd, dst_dir_fd=dst_fd, follow_symlinks=False)
    if not stat.S_ISREG(os.stat(dst, dir_fd=dst_fd, follow_symlinks=False).st_mode):
        raise ValueError(f"Invalid backup file: {src}")


def _restore(base, txn):
    plan = json.loads(_read(txn, Path("plan.json")))
    for i, (name, existed) in enumerate(plan["files"]):
        path = _path(name)
        try:
            with _directory(base, path.parts[:-1]) as parent:
                if existed:
                    # Keep backups intact so a second crash can replay the undo.
                    _unlink(txn, "restore")
                    _link_regular(txn, f"old-{i}", txn, "restore")
                    os.replace("restore", path.name, src_dir_fd=txn, dst_dir_fd=parent)
                else:
                    _unlink(parent, path.name)
                os.fsync(parent)
        except FileNotFoundError:
            if existed:
                raise
    for name in reversed(plan["directories"]):
        path = _path(name)
        try:
            with _directory(base, path.parts[:-1]) as parent:
                os.rmdir(path.name, dir_fd=parent)
                os.fsync(parent)
        except FileNotFoundError:
            pass


def _rename_phase(state, old, new):
    os.rename(old, new, src_dir_fd=state, dst_dir_fd=state)
    os.fsync(state)


def _recover(base, state):
    for name in os.listdir(state):
        match = _TXN.fullmatch(name)
        if not match:
            continue
        if match[1] == "undo":
            with _directory(state, [name]) as txn:
                _restore(base, txn)
            done = name.removesuffix(".undo") + ".done"
            _rename_phase(state, name, done)
            name = done
        elif match[1] == "done":
            # A process can die between renaming the journal and syncing state.
            os.fsync(state)
        shutil.rmtree(name, dir_fd=state)
        os.fsync(state)


@contextmanager
def _locked(root, *, create=False):
    with _root(root, create=create) as base, _directory(base, [".state"], create=create) as state:
        fcntl.flock(state, fcntl.LOCK_EX)
        try:
            _recover(base, state)
            yield base, state
        finally:
            fcntl.flock(state, fcntl.LOCK_UN)


@contextmanager
def locked(root: Path):
    """Serialize callers on the stable .state directory inode and recover first."""
    with _locked(root):
        yield


def _prepare(base, txn, writes, deletes):
    files = []
    directories = set()
    paths = [_path(name) for name in sorted(writes.keys() | deletes)]
    canonical = set()
    for i, path in enumerate(paths):
        name = str(path)
        key = unicodedata.normalize("NFD", name).casefold()
        if key in canonical or (name in writes and name in deletes):
            raise ValueError(f"Conflicting transaction path: {name}")
        canonical.add(key)
        mode = _mode(base, path)
        if mode is not None:
            if not stat.S_ISREG(mode):
                raise ValueError(f"Expected a file: {name}")
            with _directory(base, path.parts[:-1]) as parent:
                _link_regular(parent, path.name, txn, f"old-{i}")
        files.append((name, mode is not None))
        if name in writes:
            if not isinstance(writes[name], bytes):
                raise TypeError(f"Expected bytes for {name}")
            _save(txn, f"new-{i}", writes[name])
            for directory in path.parents:
                if directory == Path(".") or _mode(base, directory) is not None:
                    break
                directories.add(directory)
    for path in paths:
        if any(unicodedata.normalize("NFD", str(p)).casefold() in canonical for p in path.parents):
            raise ValueError(f"A transaction target is also a parent of {path}")
    ordered = sorted(directories, key=lambda p: (len(p.parts), p))
    plan = {"files": files, "directories": [str(p) for p in ordered]}
    _save(txn, "plan.json", json.dumps(plan).encode())
    os.fsync(txn)
    return paths


def _commit(base, state, writes, deletes):
    if not writes and not deletes:
        return
    prefix = "txn-" + uuid4().hex
    stage, undo, done = (prefix + suffix for suffix in (".stage", ".undo", ".done"))
    os.mkdir(stage, 0o700, dir_fd=state)
    try:
        with _directory(state, [stage]) as txn:
            paths = _prepare(base, txn, writes, deletes)
            _rename_phase(state, stage, undo)
            for i, path in enumerate(paths):
                if str(path) in writes:
                    with _directory(base, path.parts[:-1], create=True) as parent:
                        os.replace(f"new-{i}", path.name, src_dir_fd=txn, dst_dir_fd=parent)
                        os.fsync(parent)
                elif _mode(base, path) is not None:
                    with _directory(base, path.parts[:-1]) as parent:
                        os.unlink(path.name, dir_fd=parent)
                        os.fsync(parent)
            # This durable rename is the commit marker. Only cleanup follows.
            _rename_phase(state, undo, done)
    except BaseException:
        _recover(base, state)
        raise
    shutil.rmtree(done, dir_fd=state)
    os.fsync(state)


def commit(root: Path, writes: dict[str, bytes], deletes: set[str]) -> None:
    """Apply caller-supplied files together. The caller must hold locked(root)."""
    with _root(root) as base, _directory(base, [".state"]) as state:
        _commit(base, state, writes, deletes)


def init(root: Path) -> dict:
    """Initialize missing wiki files under the same lock used by other callers."""
    defaults = {
        _MANIFEST: json.dumps({"revision": 0, "pages": {}, "sources": {}}, indent=2) + "\n",
        "wiki.toml": "".join(f"{k} = {json.dumps(v)}\n" for k, v in _DEFAULTS.items()),
        "SCHEMA.md": _SCHEMA,
        "wiki/index.md": '---\nokf_version: "0.3"\n---\n\n# Wiki\n',
        "log.md": "# Ingest log\n",
    }
    with _locked(root, create=True) as (base, state):
        writes = {}
        for name, content in defaults.items():
            mode = _mode(base, Path(name))
            if mode is None:
                writes[name] = content.encode()
            elif not stat.S_ISREG(mode):
                raise ValueError(f"Expected a file: {name}")
        with _directory(base, ["raw"], create=True):
            _commit(base, state, writes, set())
    return {"status": "ready", "root": str(Path(root).absolute())}

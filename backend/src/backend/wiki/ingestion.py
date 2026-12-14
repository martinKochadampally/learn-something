"""Use cases for planning, applying and checking study wiki changes."""

import copy
from dataclasses import dataclass, field
from datetime import date
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from ..models.providers import command_model
from ..persistence import storage
from ..settings import Settings
from ..telemetry import Run
from . import compiler
from . import pages as wiki
from .extract import extract


@dataclass
class IngestPlan:
    root: Path
    revision: int
    writes: dict[str, bytes]
    deletes: set[str]
    result: dict
    preconditions: dict[str, str | None] = field(default_factory=dict)
    diffs: dict[str, str] = field(default_factory=dict)
    brief: dict = field(default_factory=dict)


class StaleIngestPlan(ValueError):
    """The wiki no longer matches the assumptions used by an import plan."""


def _header(index):
    text = (index or b"").decode()
    match = re.match(r"\A---\n.*?\n---\n", text, re.S)
    if not match:
        raise ValueError("Missing OKF root index metadata")
    return match.group().rstrip() + "\n"


def _fingerprint(data):
    return None if data is None else hashlib.sha256(data).hexdigest()


def _source_data(path):
    if path.suffix.lower() not in {".pdf", ".pptx"}:
        raise ValueError(f"Unsupported file type for {path.name}. Expected PDF or PPTX.")
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Choose a regular PDF or PPTX file.")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            return stream.read()
    finally:
        os.close(fd)


def _merge(state, proposals, digest, invoke):
    pages = state["pages"]
    known_locations = state["sources"][digest]["locations"]
    for proposal in proposals:
        pid = proposal["id"]
        if not re.fullmatch(r"[a-z0-9-]{1,180}", pid):
            raise ValueError("Invalid generated page ID")
        if pid not in pages:
            page = {k: proposal[k] for k in ("id", "type", "title", "description")}
            page.update(paragraphs=[], related=[])
            wiki.place(page, pages, invoke)
            pages[pid] = page
        page = pages[pid]
        by_text = {p["text"]: p for p in page["paragraphs"]}
        for paragraph in proposal["paragraphs"]:
            text = paragraph["text"]
            if text not in by_text:
                by_text[text] = {"text": text, "evidence": []}
                page["paragraphs"].append(by_text[text])
            for ref in paragraph["evidence"]:
                if ref not in known_locations:
                    raise ValueError("Unknown source passage")
                evidence = {"source": digest, "id": ref}
                if evidence not in by_text[text]["evidence"]:
                    by_text[text]["evidence"].append(evidence)
        page["related"] = list(dict.fromkeys(page["related"] + proposal["related"]))


def _plan(root, path, run, settings):
    state = storage.load(root)
    revision = state["revision"]
    data = _source_data(path)
    digest = hashlib.sha256(data).hexdigest()
    if digest in state["sources"]:
        return IngestPlan(root, revision, {}, set(), {"status": "duplicate", "changes": [], "warnings": [], "diff": ""})
    with tempfile.TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / path.name
        snapshot.write_bytes(data)
        passages, warnings = extract(snapshot)
    for number, passage in enumerate(passages, 1):
        passage["id"] = f"{digest[:16]}-{number}"
    model = command_model(settings, run)
    primary = model("primary")
    schema = storage.read_file(root, "SCHEMA.md")
    if schema is None:
        raise ValueError("Missing SCHEMA.md")
    proposals = compiler.compile_source(primary, path.name, passages, state["pages"], schema.decode())
    if not proposals:
        return IngestPlan(root, revision, {}, set(), {"status": "no_updates", "changes": [],
                          "warnings": warnings + ["No new cited concepts or updates."], "diff": ""})
    updated = copy.deepcopy(state)
    raw = f"raw/{digest}{path.suffix.lower()}"
    updated["sources"][digest] = {"name": path.name, "path": raw,
                                  "locations": {p["id"]: p["location"] for p in passages}}
    _merge(updated, proposals, digest, model("secondary"))
    wiki.rebalance(updated["pages"], settings.max_pages_per_folder, primary)
    index = storage.read_file(root, "wiki/index.md")
    header = _header(index)
    old = wiki.render(state, header)
    new = wiki.render(updated, header)
    deletes = set(old) - set(new)
    writes = {}
    preconditions = {"SCHEMA.md": _fingerprint(schema),
                     ".state/manifest.json": _fingerprint(storage.read_file(root, ".state/manifest.json"))}
    changes, diffs = [], {}
    for name in sorted(set(old) | set(new)):
        before = index if name == "wiki/index.md" else storage.read_file(root, name)
        preconditions[name] = _fingerprint(before)
        if name in old and before != old[name].encode() and not (revision == 0 and name == "wiki/index.md"):
            raise ValueError(f"Managed file changed outside the CLI: {name}")
        if name not in old and before is not None:
            raise ValueError(f"Destination already exists: {name}")
        after = new.get(name)
        if after is not None and before == after.encode():
            continue
        if after is not None:
            writes[name] = after.encode()
        action = "delete" if after is None else "create" if before is None else "update"
        changes.append(f"{action} {name}")
        diffs[name] = "".join(difflib.unified_diff((before or b"").decode().splitlines(True),
                                                  (after or "").splitlines(True), name, name))
    for pid, page in state["pages"].items():
        destination = updated["pages"][pid]["path"]
        if destination != page["path"]:
            changes.append(f"move {page['path']} -> {destination}")
    updated["revision"] += 1
    if storage.read_file(root, raw) is not None:
        raise ValueError(f"Raw archive destination already exists: {raw}")
    preconditions[raw] = None
    writes[raw] = data
    writes[".state/manifest.json"] = json.dumps(updated, ensure_ascii=False, indent=2).encode()
    entry = f"\n## [{date.today()}] ingest | {wiki.label(path.name)}\n\n"
    entry += usage_line(run.summary()) + "\n\n"
    log = storage.read_file(root, "log.md")
    preconditions["log.md"] = _fingerprint(log)
    writes["log.md"] = (log or b"") + (entry + "\n".join("- " + c for c in changes) + "\n").encode()
    brief = {
        "filename": path.name,
        "concepts": [{"title": proposal["title"][:180], "description": proposal["description"][:500]}
                     for proposal in proposals[:24]],
        "lecture_excerpts": [passage["text"][:600] for passage in passages[:6]],
    }
    return IngestPlan(root, revision, writes, deletes, {"status": "planned", "changes": changes,
                      "warnings": warnings, "diff": "".join(diffs.values())}, preconditions, diffs, brief)


def usage_line(usage):
    return (f"Known tokens: {usage['input_tokens']} input, {usage['output_tokens']} output, "
            f"{usage['total_tokens']} total. Model attempts: {usage['attempts']}, "
            f"incomplete usage: {usage['incomplete_calls']}.")


def plan_ingest(root: Path, path: Path, *, run=None, settings=None) -> IngestPlan:
    root = Path(root).resolve()
    if run is None:
        run = Run("ingest", None)
    with storage.locked(root):
        plan = _plan(root, Path(path), run, settings if settings is not None else Settings())
        plan.result["usage"] = run.summary()
        return plan


def apply_ingest(root: Path, plan: IngestPlan, *, additional_writes=None):
    root = Path(root).resolve()
    if root != plan.root:
        raise ValueError("Ingest plan belongs to another wiki")
    with storage.locked(root):
        if storage.load(root)["revision"] != plan.revision:
            raise StaleIngestPlan("Wiki changed after planning. Generate a new preview.")
        if plan.writes:
            for name, expected in plan.preconditions.items():
                try:
                    current = _fingerprint(storage.read_file(root, name))
                except (OSError, ValueError) as exc:
                    raise StaleIngestPlan(f"{name} changed after planning. Generate a new preview.") from exc
                if current != expected:
                    raise StaleIngestPlan(f"{name} changed after planning. Generate a new preview.")
            additions = additional_writes or {}
            if additions.keys() & (plan.writes.keys() | plan.deletes):
                raise ValueError("Additional files overlap the import plan.")
            storage.commit(root, plan.writes | additions, plan.deletes)
    return {**plan.result, "status": "ingested" if plan.writes else plan.result["status"], "diff": ""}


def ingest(root: Path, path: Path, dry_run=False, *, run=None, settings=None):
    root = Path(root).resolve()
    if not root.exists():
        if dry_run:
            with tempfile.TemporaryDirectory() as directory:
                preview_root = Path(directory).resolve()
                storage.init(preview_root)
                return plan_ingest(preview_root, path, run=run, settings=settings).result
        storage.init(root)
    plan = plan_ingest(root, path, run=run, settings=settings)
    return plan.result if dry_run else apply_ingest(root, plan)


def check(root: Path, *, settings=None) -> list[str]:
    root = Path(root).resolve()
    findings = []
    with storage.locked(root):
        state = storage.load(root)
        limit = (settings if settings is not None else Settings()).max_pages_per_folder
        counts = {}
        for pid, page in state["pages"].items():
            if pid != page["id"]:
                findings.append(f"Page ID mismatch: {pid}")
            folder = Path(page["path"]).parent
            counts[folder] = counts.get(folder, 0) + 1
        for folder, count in counts.items():
            if count > limit:
                findings.append(f"{folder} exceeds the folder limit ({count})")
        for digest, source in state["sources"].items():
            raw = storage.read_file(root, source["path"])
            if raw is None or hashlib.sha256(raw).hexdigest() != digest:
                findings.append(f"Missing or changed source: {source['name']}")
        try:
            expected = wiki.render(state, _header(storage.read_file(root, "wiki/index.md")))
            for name, body in expected.items():
                if state["revision"] == 0 and name == "wiki/index.md":
                    continue
                if storage.read_file(root, name) != body.encode():
                    findings.append(f"Missing or modified wiki file: {name}")
            for path in (root / "wiki").rglob("*.md"):
                if str(path.relative_to(root)) not in expected:
                    findings.append(f"Unindexed file: {path.relative_to(root)}")
        except (KeyError, ValueError) as exc:
            findings.append(f"Invalid wiki metadata or reference: {exc}")
    return findings

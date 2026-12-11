"""Use cases for planning, applying and checking study wiki changes."""
import copy
from dataclasses import dataclass
from datetime import date
import difflib
import hashlib
import json
from pathlib import Path
import re
import tempfile

from . import compiler, storage, wiki
from .extract import extract
from .settings import Settings


@dataclass
class IngestPlan:
    root: Path
    revision: int
    writes: dict[str, bytes]
    deletes: set[str]
    result: dict


def _read(root, relative):
    path = root / relative
    if Path(relative).is_absolute() or ".." in Path(relative).parts or path.resolve() != path:
        raise ValueError(f"Invalid managed path: {relative}")
    return path.read_bytes() if path.exists() else None


def _header(root):
    text = (_read(root, "wiki/index.md") or b"").decode()
    match = re.match(r"\A---\n.*?\n---\n", text, re.S)
    if not match:
        raise ValueError("Missing OKF root index metadata")
    return match.group().rstrip() + "\n"


def _merge(state, proposals, digest, provider):
    pages = state["pages"]
    known_locations = state["sources"][digest]["locations"]
    for proposal in proposals:
        pid = proposal["id"]
        if not re.fullmatch(r"[a-z0-9-]{1,180}", pid):
            raise ValueError("Invalid generated page ID")
        if pid not in pages:
            page = {k: proposal[k] for k in ("id", "type", "title", "description")}
            page.update(paragraphs=[], related=[])
            wiki.place(page, pages, provider)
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


def _plan(root, path):
    config = storage.config(root)
    state = storage.load(root)
    revision = state["revision"]
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest in state["sources"]:
        return IngestPlan(root, revision, {}, set(), {"status": "duplicate", "changes": [], "warnings": [], "diff": ""})
    with tempfile.TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / path.name
        snapshot.write_bytes(data)
        passages, warnings = extract(snapshot)
    for number, passage in enumerate(passages, 1):
        passage["id"] = f"{digest[:16]}-{number}"
    provider = Settings().ingestion_provider(config)
    schema = _read(root, "SCHEMA.md")
    if schema is None:
        raise ValueError("Missing SCHEMA.md")
    proposals = compiler.compile_source(provider, path.name, passages, state["pages"], schema.decode())
    updated = copy.deepcopy(state)
    raw = f"raw/{digest}{path.suffix.lower()}"
    updated["sources"][digest] = {"name": path.name, "path": raw,
                                  "locations": {p["id"]: p["location"] for p in passages}}
    _merge(updated, proposals, digest, provider)
    wiki.rebalance(updated["pages"], config["max_pages_per_folder"], provider)
    header = _header(root)
    old = wiki.render(state, header)
    new = wiki.render(updated, header)
    deletes = set(old) - set(new)
    writes = {}
    changes, diff = [], []
    for name in sorted(set(old) | set(new)):
        before = _read(root, name)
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
        diff.extend(difflib.unified_diff((before or b"").decode().splitlines(True),
                                         (after or "").splitlines(True), name, name))
    for pid, page in state["pages"].items():
        destination = updated["pages"][pid]["path"]
        if destination != page["path"]:
            changes.append(f"move {page['path']} -> {destination}")
    updated["revision"] += 1
    if _read(root, raw) is not None:
        raise ValueError(f"Raw archive destination already exists: {raw}")
    writes[raw] = data
    writes[".state/manifest.json"] = json.dumps(updated, ensure_ascii=False, indent=2).encode()
    entry = f"\n## [{date.today()}] ingest | {wiki.label(path.name)}\n\n"
    writes["log.md"] = (_read(root, "log.md") or b"") + (entry + "\n".join("- " + c for c in changes) + "\n").encode()
    return IngestPlan(root, revision, writes, deletes, {"status": "planned", "changes": changes,
                      "warnings": warnings, "diff": "".join(diff)})


def plan_ingest(root: Path, path: Path) -> IngestPlan:
    root = Path(root).resolve()
    with storage.locked(root):
        return _plan(root, Path(path))


def apply_ingest(root: Path, plan: IngestPlan):
    root = Path(root).resolve()
    if root != plan.root:
        raise ValueError("Ingest plan belongs to another wiki")
    with storage.locked(root):
        if storage.load(root)["revision"] != plan.revision:
            raise ValueError("Wiki changed after planning. Run ingest again.")
        if plan.writes:
            storage.commit(root, plan.writes, plan.deletes)
    return {**plan.result, "status": "ingested" if plan.writes else "duplicate", "diff": ""}


def ingest(root: Path, path: Path, dry_run=False):
    plan = plan_ingest(root, path)
    return plan.result if dry_run else apply_ingest(root, plan)


def check(root: Path) -> list[str]:
    root = Path(root).resolve()
    findings = []
    with storage.locked(root):
        state = storage.load(root)
        limit = storage.config(root)["max_pages_per_folder"]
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
            raw = _read(root, source["path"])
            if raw is None or hashlib.sha256(raw).hexdigest() != digest:
                findings.append(f"Missing or changed source: {source['name']}")
        try:
            expected = wiki.render(state, _header(root))
            for name, body in expected.items():
                if state["revision"] == 0 and name == "wiki/index.md":
                    continue
                if _read(root, name) != body.encode():
                    findings.append(f"Missing or modified wiki file: {name}")
            for path in (root / "wiki").rglob("*.md"):
                if str(path.relative_to(root)) not in expected:
                    findings.append(f"Unindexed file: {path.relative_to(root)}")
        except (KeyError, ValueError) as exc:
            findings.append(f"Invalid wiki metadata or reference: {exc}")
    return findings

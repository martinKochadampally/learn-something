"""Organize managed pages and render a browsable OKF bundle."""
from collections import defaultdict
import json
import os
from pathlib import PurePosixPath as Path
import re

from . import compiler


def label(text):
    return " ".join(text.split()).replace("[", "［").replace("]", "］")


def folder_catalog(pages):
    folders = {Path("wiki")}
    for page in pages.values():
        folders.update(p for p in Path(page["path"]).parents if p != Path("."))
    return folders


def folder_card(folder, pages):
    titles = [p["title"] for p in pages.values() if Path(p["path"]).is_relative_to(folder)]
    return {"id": str(folder), "title": folder.name.replace("-", " ").title(),
            "description": "Includes " + ", ".join(label(s) for s in titles[:5])}


def place(page, pages, provider):
    folder = Path("wiki")
    folders = folder_catalog(pages)
    while True:
        children = sorted(f for f in folders if f.parent == folder)
        if not children:
            break
        choice = compiler.route(provider, page, [folder_card(f, pages) for f in children])
        if choice is None:
            break
        folder = Path(choice)
    page["path"] = str(folder / (page["id"] + ".md"))


def rebalance(pages, limit, provider):
    direct = defaultdict(list)
    for page in pages.values():
        direct[Path(page["path"]).parent].append(page)
    pending = [folder for folder in direct if len(direct[folder]) > limit]
    while pending:
        folder = pending.pop()
        members = direct.pop(folder, [])
        if len(members) <= limit:
            direct[folder] = members
            continue
        groups = compiler.split(provider, members)
        if len(groups) < 2 or any(len(name) > 100 for name in groups):
            raise ValueError(f"Invalid topic split for {folder}. Retry ingestion.")
        for name, ids in groups.items():
            child = folder / name
            if len(child.parts) > 32:
                raise ValueError("Folder split exceeds maximum depth")
            for pid in ids:
                page = pages[pid]
                page["path"] = str(child / Path(page["path"]).name)
                direct[child].append(page)
            if len(direct[child]) > limit:
                pending.append(child)


def link(source, target):
    return os.path.relpath(target, Path(source).parent)


def page_markdown(page, pages, sources):
    metadata = {k: page[k] for k in ("type", "title", "description")}
    metadata["x-study-page-id"] = page["id"]
    path = page["path"]
    lines = ["---", *(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k,v in metadata.items()),
             "---", "", "# " + label(page["title"]), ""]
    notes = {}
    for para in page["paragraphs"]:
        refs = []
        for evidence in para["evidence"]:
            source = sources[evidence["source"]]
            location = source["locations"][evidence["id"]]
            kind, number, *qualifiers = location.split()
            filename = label(source["name"]) + (" (notes)" if qualifiers else "")
            target = link(path, source["path"])
            note = f"[{filename}, {kind} {number}]({target}#{kind}={number})"
            refs.append(notes.setdefault(note, len(notes)+1))
        text = " ".join(para["text"].split())
        lines.extend([text + "".join(f"[^{i}]" for i in dict.fromkeys(refs)), ""])
    if page["related"]:
        lines.extend(["## Related pages", ""])
        for pid in page["related"]:
            other = pages[pid]
            lines.append(f"- [{label(other['title'])}]({link(path, other['path'])})")
        lines.append("")
    lines.extend(f"[^{i}]: {note}" for note, i in notes.items())
    return "\n".join(lines) + "\n"


def render(state, root_header):
    pages = state["pages"]
    docs = {p["path"]: page_markdown(p, pages, state["sources"]) for p in pages.values()}
    folders = folder_catalog(pages)
    for folder in folders:
        path = str(folder / "index.md")
        lines = [root_header if folder == Path("wiki") else "", "# " + label(folder.name.title()), ""]
        for child in sorted(f for f in folders if f.parent == folder):
            card = folder_card(child, pages)
            lines.append(f"- [{label(card['title'])}]({child.name}/index.md) - {card['description']}")
        for page in sorted(pages.values(), key=lambda p: p["title"].casefold()):
            if Path(page["path"]).parent == folder:
                lines.append(f"- [{label(page['title'])}]({link(path,page['path'])}) - {label(page['description'])}")
        docs[path] = "\n".join(lines).strip() + "\n"
    return docs

"""Command-line interface for the study wiki."""

import argparse
import json
from pathlib import Path
import sys

from . import search, service, storage


def _parser():
    parser = argparse.ArgumentParser(description="Build and query a cited study wiki.")
    parser.add_argument("--json", action="store_true", help="print machine-readable output")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, description in (
        ("init", "Initialize a study wiki"),
        ("ingest", "Compile a PDF or PowerPoint into the wiki"),
        ("search", "Find cited excerpts"),
        ("ask", "Answer a question using cited excerpts"),
        ("check", "Check wiki integrity"),
    ):
        command = commands.add_parser(name, help=description, description=description)
        command.add_argument("root", type=Path, help="wiki project directory")
        command.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                             help="print machine-readable output")
        if name == "ingest":
            command.add_argument("path", type=Path, help="source PDF or PPTX")
            command.add_argument("--dry-run", action="store_true", help="preview proposed edits")
        if name in ("search", "ask"):
            command.add_argument("query", help="search terms or question")
            command.add_argument("--limit", type=int, default=5, help="maximum excerpts (default 5)")
    return parser


def _run(args):
    root = args.root.resolve()
    if args.command == "init":
        storage.init(root)
        return {"status": "ready", "root": str(root)}
    if args.command in ("ingest", "check"):
        if args.command == "ingest":
            return service.ingest(root, args.path, dry_run=args.dry_run)
        return {"findings": service.check(root)}

    if args.limit < 1 or not args.query.strip():
        raise ValueError("Supply a nonempty query and a positive limit.")
    retrieve = search.ask if args.command == "ask" else search.search
    with storage.locked(root):
        config = storage.config(root)
        return retrieve(root, args.query, ollama_url=config["ollama_url"],
                        model=config["ollama_model"], limit=args.limit)


def _human(command, result):
    if command == "init":
        print(f"Wiki ready at {result['root']}")
    elif command == "check":
        print("\n".join(result["findings"]) or "No findings.")
    elif command == "ingest":
        print(result["status"])
        for change in result["changes"]:
            print(change)
        if result.get("diff"):
            print(result["diff"], end="" if result["diff"].endswith("\n") else "\n")
    else:
        if result.get("answer"):
            print(result["answer"])
        for number, row in enumerate(result["results"], 1):
            print(f"[{number}] {row['title']} ({row['wiki_path']})")
            print(row["excerpt"])
            for source in row["citations"]:
                print(f"  {source['filename']}, {source['kind']} {source['number']} ({source['raw_link']})")
        if command == "search" and not result["results"]:
            print("No matching excerpts.")
        if result.get("truncated"):
            print("Search reached its traversal limit.", file=sys.stderr)
    for warning in result.get("warnings", []):
        print(f"Warning: {warning}", file=sys.stderr)
    if result.get("error"):
        print(result["error"], file=sys.stderr)


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = _run(args)
    except Exception as exc:
        if args.json:
            print(json.dumps({"error": str(exc)}))
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        _human(args.command, result)
    return int(bool(result.get("error") or result.get("findings")))


if __name__ == "__main__":
    raise SystemExit(main())

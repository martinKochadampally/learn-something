"""Command-line interface for the study wiki."""

import argparse
import json
from pathlib import Path
import sys

from .application import results
from .models.providers import command_model
from .persistence import storage
from .settings import Settings
from .study import teaching
from .telemetry import Run
from .wiki import ingestion


def _parser():
    parser = argparse.ArgumentParser(description="Build and query a cited study wiki.")
    parser.add_argument("--json", action="store_true", help="print machine-readable output")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, description in (
        ("init", "Initialize a study wiki"),
        ("ingest", "Compile a PDF or PowerPoint into the wiki"),
        ("search", "Find cited excerpts"),
        ("ask", "Answer a question using cited excerpts"),
        ("teach", "Start, continue, or revisit a tutoring session"),
        ("review", "List scheduled reviews or start the next due review"),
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
        if name == "teach":
            turn = command.add_mutually_exclusive_group()
            turn.add_argument("request", nargs="?", help="course, topic, or study goal")
            turn.add_argument("--reply", help="reply to the latest tutor question or ask for a hint")
        if name == "review":
            command.add_argument("--start", action="store_true", help="start the next due review")
    return parser


def _run(args, run, settings):
    root = args.root.resolve()
    if args.command == "init":
        storage.init(root)
        return {"status": "ready", "root": str(root)}
    if args.command in ("ingest", "check"):
        if args.command == "ingest":
            return ingestion.ingest(root, args.path, dry_run=args.dry_run, run=run, settings=settings)
        return {"findings": ingestion.check(root, settings=settings)}

    if args.command in ("teach", "review"):
        if args.command == "review" and not args.start:
            return teaching.reviews(root)
        invoke = command_model(settings, run)(settings.chat_model_role)

        def tutor(**turn):
            return teaching.teach(root, **turn, invoke=invoke,
                                  on_diagnostic=lambda code: run.diagnostic(run.last_call_id, code))

        if args.command == "review":
            return tutor(start_review=True)
        return tutor(request=args.request, reply=args.reply)

    invoke = command_model(settings, run)("secondary")
    return results.retrieve(root, args.query, answer=args.command == "ask",
                               limit=args.limit, invoke=invoke, run=run)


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
    elif result.get("status") == "reviews":
        if not result["reviews"]:
            print("No reviews scheduled yet.")
        for review in result["reviews"]:
            label = f"{review['course']} / {review['concept']}" if review["course"] else review["concept"]
            print(f"{review['due']}  {label}" + (" (due)" if review["ready"] else ""))
    elif command in ("teach", "review"):
        if result["status"] == "lesson":
            topic = result["topic"]
            print(f"{result['course']} / {topic}" if result["course"] else topic)
            for block in result["blocks"]:
                references = " ".join(f"[{i}]" for i in block["ids"])
                print(f"\n{block['text']} {references}")
        if result.get("question"):
            print(f"\n{result['question']}")
            for letter, option in zip("ABCD", result.get("choices", [])):
                print(f"  {letter}. {option}")
        for citation in result.get("citations", []):
            print(f"[{citation['id']}] {citation['title']} ({citation['wiki_path']})")
            for source in citation["sources"]:
                print(f"  {source['filename']}, {source['kind']} {source['number']} ({source['raw_link']})")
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
    run = None
    try:
        settings = Settings()
        run = Run(args.command, settings.usage_log_path)
        result = _run(args, run, settings)
    except Exception as exc:
        if run is None:
            run = Run(args.command, None)
        if isinstance(exc, ValueError) and run.last_call_id:
            run.diagnostic(run.last_call_id, "validation_error")
        result = {"error": str(exc)}

    failed = results.finish_result(run, result)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        if "error" in result and "results" not in result:
            print(f"Error: {result['error']}", file=sys.stderr)
            for warning in result.get("warnings", []):
                print(f"Warning: {warning}", file=sys.stderr)
        else:
            _human(args.command, result)
        print(ingestion.usage_line(result["usage"]))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

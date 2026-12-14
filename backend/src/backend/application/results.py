"""Application operations shared by the command line and terminal worker."""

from ..persistence import storage
from ..wiki import search


def retrieve(root, query, *, answer, limit, invoke, run):
    if limit < 1 or not query.strip():
        raise ValueError("Supply a nonempty query and a positive limit.")
    operation = search.ask if answer else search.search
    with storage.locked(root):
        return operation(root, query, invoke=invoke, limit=limit,
                         on_diagnostic=lambda code: run.diagnostic(run.last_call_id, code))


def finish_result(run, result):
    failed = bool(result.get("error") or result.get("findings"))
    run.finish("error" if failed else "success")
    result.update(run_id=run.run_id, usage=run.summary())
    if run.warnings:
        result.setdefault("warnings", []).extend(run.warnings)
    return failed

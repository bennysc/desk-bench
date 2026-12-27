"""Every counted trial on a frozen version's tasks, as JSON for charts. Trials choose tasks; they are not scores.

uv run python scripts/export_trials.py v0.1 OUT.json [OTHER_WORKTREE...] [--late]

A trial counts for a task only if it ran on exactly that task: same start, prompt, goal and limits. Fields that were added to the
format later, and still have their default value, make no difference. The setup is kept apart, so a task that was also
tried with the app's own programming switched on shows up under both.
"""

from __future__ import annotations

import dataclasses
import hashlib
import itertools
import json
import sys
from pathlib import Path
from typing import Any

from deskbench.task import Task, public_tasks
from deskbench.tries import untouched

HERE = Path(__file__).parent.parent


def default(f: dataclasses.Field[Any]) -> Any:
    return f.default if f.default_factory is dataclasses.MISSING else f.default_factory()


def versions(task: Task) -> set[str]:
    """The fingerprints this task can have had, whichever of today's fields the format had at the time."""
    d = vars(task)
    late = [f.name for f in dataclasses.fields(Task) if f.name == "app" or default(f) == d[f.name]]
    out = set()
    for n in range(len(late) + 1):
        for gone in itertools.combinations(late, n):
            text = json.dumps({k: v for k, v in d.items() if k not in gone}, default=vars, sort_keys=True)
            out.add(hashlib.sha256(text.encode()).hexdigest()[:10])
    return out


def unfinished(r: dict[str, Any], folder: Path) -> bool:
    """Whether the model had the task and hit a limit: our time limit, or the longest answer its maker allows."""
    log = folder / "cli.jsonl"
    return r["end"] == "cli_timeout" or (
        r["end"] == "cli_error"
        and log.exists()
        and "output token maximum" in log.read_text(encoding="utf-8", errors="replace")
    )


def outcome(task: Task, r: dict[str, Any]) -> str:
    if r["end"] in ("cli_timeout", "cli_error"):
        return "did not finish"
    if r["grade"]["passed"]:
        return "solved"
    if r["end"] != "done":
        return "ran out of turns"
    return "gave up" if untouched(task, r) else "wrong result"  # it stopped by itself, having changed nothing


def counted(version: str, more: list[str], late: bool = False) -> list[dict[str, Any]]:
    """One row per counted trial, with the folder it is in. With late, also those that hit a limit unfinished: they do not count."""
    known: dict[str, tuple[Task, str]] = {}
    for t in public_tasks([version]):
        for setup in {t.mode, "standard"}:
            for v in versions(dataclasses.replace(t, mode=setup) if t.mode else t):
                known[v] = (t, setup)
    rows: list[dict[str, Any]] = []
    seen = set()
    for root in [HERE, *map(Path, more)]:
        history = root / "runs" / "tries.jsonl"
        for line in history.read_text(encoding="utf-8").splitlines() if history.exists() else []:
            batch = json.loads(line)
            if batch["version"] not in known:
                continue
            for path in (root / "runs" / f"try-{batch['when']}").glob(f"{batch['task']}_*/result.json"):
                r = json.loads(path.read_text(encoding="utf-8"))
                stopped = late and unfinished(r, path.parent)
                if r["run"] in seen or not (r["valid"] or stopped) or r["short"] not in batch["solved"]:
                    continue
                seen.add(r["run"])
                rows.append(
                    {"task": batch["task"], "model": r["short"], "setup": batch["setup"], "outcome": outcome(known[batch["version"]][0], r),
                     "steps": r["steps"], "minutes": round(r["seconds"] / 60, 1), "progress": round(r["grade"]["progress"], 2), "folder": path.parent}
                )  # fmt: skip
    return sorted(rows, key=lambda r: (r["task"], r["model"], r["setup"]))


def main() -> None:
    version, out, *more = [a for a in sys.argv[1:] if a != "--late"]
    rows = [{k: v for k, v in r.items() if k != "folder"} for r in counted(version, more, late="--late" in sys.argv)]
    Path(out).write_text("[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]\n", encoding="utf-8", newline="\n")
    print(len(rows), "runs")


if __name__ == "__main__":
    main()

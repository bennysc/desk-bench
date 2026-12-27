"""A cheap trial of draft tasks, to improve them before any real benchmarking.

A few testers do each task, on a subscription through their command-line agents or on cheap models over the API. The
report says what each result suggests about the task. The signals are hints for whoever is improving it. They never
change a grade, and trial results are never published as benchmark results.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from typing import Any

from .clis import CLIS, Cli
from .env import ROOT, Setup
from .geometry import Fact, compare
from .models import MODELS, Model
from .replay import write_replay
from .runlog import read_jsonl
from .runner import Limits, run_task
from .task import Task, public_tasks

HISTORY = ROOT / "runs" / "tries.jsonl"
DEFAULT = ("cc-haiku", "cc-sonnet", "agy-helium")  # weak, middling, and another maker
Run = dict[str, Any]


def testers(names: list[str] | None) -> list[Model | Cli]:
    if not names:
        found: list[Model | Cli] = [CLIS[n] for n in DEFAULT if CLIS[n].available]
        return found or [MODELS["deepseek-flash"], MODELS["glm-flash"]]
    for n in names:
        if n not in CLIS and n not in MODELS:
            raise SystemExit(f"No tester {n}. There are: {', '.join([*CLIS, *MODELS])}")
        if n in CLIS and not CLIS[n].available:
            raise SystemExit(f"{n} needs the {CLIS[n].kind} command, which is not installed")
    return [CLIS.get(n) or MODELS[n] for n in names]


def passed(r: Run) -> bool:
    return bool(r["valid"] and r["grade"]["passed"])


def untouched(task: Task, r: Run) -> bool:
    """Said done with everything still as it was. A failure, but of another kind than a wrong answer."""
    begin, final = [Fact.of(f) for f in task.begin], [Fact.of(f) for f in r["final"]]
    return bool(r["valid"] and r["end"] == "done" and compare(final, begin)["passed"])


def same_mistake(runs: list[Run]) -> list[Run]:
    """The largest group of different testers whose wrong drawings agree with each other."""
    best: list[Run] = []
    failed = [r for r in runs if r["valid"] and not passed(r) and r["steps"] > 1]
    for r in failed:
        mine = [Fact.of(f) for f in r["final"]]
        group = {o["short"]: o for o in failed if compare([Fact.of(f) for f in o["final"]], mine)["passed"]}
        if len(group) > max(1, len(best)):
            best = list(group.values())
    return best


OUTCOMES = ("pass", "fail", "gave up", "out of time")


def outcome(task: Task, r: Run) -> str:
    """How a run ended, in the one set of words used in every table, film and page. "Not run" is the fifth."""
    if r["end"] in ("cli_timeout", "cli_error"):
        return "out of time"  # minutes, or the longest answer the maker of the model allows
    if r["grade"]["passed"]:
        return "pass"
    if r["end"] == "step_limit":
        return "out of time"
    return "gave up" if r["end"] == "done" and untouched(task, r) else "fail"


def judge(task: Task, runs: list[Run]) -> tuple[str, list[str]]:
    """One word for the task as it stands, and the reasons to look further."""
    notes = []
    count = [r for r in runs if r["valid"]]
    solved = [r for r in count if passed(r)]
    if void := [r for r in runs if not r["valid"]]:
        notes.append(
            "Did not count: " + ", ".join(f"{r['short']} ({r['end']})" for r in void) + ". Our side or theirs."
        )
    if late := [r["short"] for r in runs if r["late"]]:
        notes.append(f"The app was still busy when a screenshot was taken: {', '.join(late)}. Check the harness.")
    if cut := [r["short"] for r in runs if r["cut_off"]]:
        notes.append(f"Replies hit the length limit: {', '.join(cut)}.")
    unsent = [r["short"] for r in count if r["end"] == "done" and r["requests_sent"] < len(task.stages)]
    if unsent:
        notes.append(
            f"Said done before every request had arrived: {', '.join(unsent)}. Either it made a mistake earlier, or the "
            "request was wrongly held back. Read that run."
        )
    if group := same_mistake(runs):
        names = ", ".join(r["short"] for r in group)
        notes.append(f"{names} made the same wrong drawing. Read the prompt again: it may allow that reading.")
    if not count:
        return "broken", notes
    if group and len(solved) <= len(count) / 2:
        return "unclear", notes
    if not solved:
        notes.append("The oracle passes, so it can be done. Find out whether testers misread it or could not do it.")
        return "unsolved", notes
    if len(solved) == len(count):
        return "easy", notes
    return "useful", notes


MEANING = {
    "broken": "No run counted. Fix the harness first.",
    "unclear": "Testers agree with each other and not with the goal. Suspect the prompt.",
    "unsolved": "Nobody solved it.",
    "easy": "Everyone solved it. Fine as a warm-up, but it does not tell models apart.",
    "useful": "Some solved it and some did not.",
}


def lost(r: Run) -> str:
    """How one failed run went: what was wrong at the end, and its last few steps."""
    g, folder = r["grade"], Path(r["folder"])
    out = [f"**{r['short']}** ended `{r['end']}` after {r['steps']} steps. [Replay]({folder / 'replay.html'})"]
    if r.get("error"):
        out.append(f"- Error: {r['error'][:300]}")
    out += [f"- Wrong or missing: `{json.dumps(m)[:220]}`" for m in g["misses"][:3]]
    out += [f"- Extra: `{json.dumps(m)[:160]}`" for m in g["extra"][:3]]
    for row in read_jsonl(folder / "agent.jsonl")[-4:]:
        said = " ".join((row.get("reasoning") or row.get("text") or "").split())[:200]
        did = "; ".join(f"{c['name']} {c['arguments']}" for c in row["calls"])[:260]
        out.append(f"- Step {row['step']}: `{did}` {said}")
    return "\n".join(out)


def fingerprint(task: Task) -> str:
    """Changes whenever the task does."""
    return hashlib.sha256(json.dumps(task, default=vars, sort_keys=True).encode()).hexdigest()[:10]


def report(tasks: list[Task], runs: list[Run], setup: str) -> tuple[str, list[Run]]:
    past = read_jsonl(HISTORY)
    out, rows = [f"# Trial, {setup} setup", ""], []
    for task in tasks:
        mine = [r for r in runs if r["task"] == task.id]
        word, notes = judge(task, mine)
        by = defaultdict(list)
        for r in mine:
            by[r["short"]].append(r)
        moves = len(task.oracle) + sum(len(s.oracle) for s in task.stages)
        row: Run = {
            "task": task.id, "version": fingerprint(task), "setup": task.mode or setup, "verdict": word,
            "solved": {k: f"{sum(map(passed, v))}/{sum(r['valid'] for r in v)}" for k, v in by.items()},
            "steps": {k: median(r["steps"] for r in v) for k, v in by.items()}, "oracle_steps": moves,
        }  # fmt: skip
        out += [f"## {task.id}: {word}", MEANING[word], "", f"> {task.prompt}", ""]
        out += [
            f"- **{k}** solved {row['solved'][k]}, {row['steps'][k]:g} steps (oracle {moves}), "
            f"typed commands in {sum(bool(r.get('typed_commands')) for r in v)} of {len(v)} runs"
            for k, v in by.items()
        ]
        gave_up = Counter(r["short"] for r in mine if untouched(task, r))
        out += [f"- {k} gave up without changing anything in {n} of {len(by[k])} runs" for k, n in gave_up.items()]
        out += [f"- {n}" for n in notes]
        out += [
            f"- LOOK: {r['run']} tried to leave the app: {r['reached_out'][:2]}" for r in mine if r.get("reached_out")
        ]
        for old in [p for p in past if p["task"] == task.id and p["setup"] == (task.mode or setup)][-3:]:
            same = "same task" if old["version"] == row["version"] else "older version"
            out.append(f"- Earlier trial ({same}): {old['verdict']}, solved {old['solved']}")
        out += ["", *(lost(r) + "\n" for r in mine if not passed(r))]
        rows.append(row)
    return "\n".join(out), rows


def trial(
    only: list[str] | None, names: list[str] | None, setup: Setup, repeat: int, parallel: int, steps: int
) -> Path:
    tasks, who = public_tasks(only), testers(names)
    folder = ROOT / "runs" / f"try-{datetime.now(UTC):%Y%m%d-%H%M%S}"
    jobs = [(t, w) for _ in range(repeat) for t in tasks for w in who]

    def one(job: tuple[Task, Model | Cli]) -> Run:
        task, tester = job
        r = run_task(task, tester, setup, folder, Limits(steps=steps, cost_usd=2))
        r["folder"] = str(folder / r["run"])
        r.setdefault("grade", {"passed": False, "misses": [], "extra": []})
        r.setdefault("final", [])
        write_replay(folder / r["run"])
        mark = "solved" if passed(r) else "failed" if r["valid"] else f"did not count ({r['end']})"
        print(f"{task.id:14} {tester.short:15} {mark}, {r['steps']} steps, {r['seconds']:.0f} s", flush=True)
        return r

    with ThreadPoolExecutor(parallel) as pool:
        runs = list(pool.map(one, jobs))
    text, rows = report(tasks, runs, setup)
    (folder / "report.md").write_text(text, encoding="utf-8", newline="\n")
    with HISTORY.open("a", encoding="utf-8") as f:
        f.writelines(json.dumps({"when": folder.name[4:], **r}) + "\n" for r in rows)
    for r in rows:
        print(f"{r['task']:14} {r['verdict'].upper():9} solved {r['solved']}")
    return folder / "report.md"

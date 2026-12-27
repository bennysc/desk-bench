"""Many tasks from a few templates, for training. Each one is checked like a benchmark task before it is written."""

from __future__ import annotations

import json
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random
from typing import Any, cast

from .build import check_headless, exam, solve
from .env import ContainerEnv, Setup, setup_of
from .geometry import facts
from .task import Task, public_tasks
from .templates import PUBLIC, make
from .vary import interruption, place, same_job, sheet, spread, zoom
from .world import random_world

COMMANDS = {"on": (True,), "off": (False,), "both": (True, False)}


def draft(env: ContainerEnv, template: str, seed: int, i: int, requests: int, commands: str, still: bool) -> Task:
    """One variation. The template picks the job and its sizes; the rest is picked here."""
    rng = Random(f"vary:{seed}:{template}:{i}")
    task = make(PUBLIC[template], seed, i)
    task.id = f"{template}-s{seed}-{i:05}"
    typed = rng.choice(COMMANDS[commands])
    if not task.mode:  # the others are only fair in one setup
        task.mode = setup_of(typed, True)
    elif task.mode == "by-hand":  # a typed name only starts a tool there, so both are fair
        task.mode = setup_of(typed, False)
    if task.app != "cadcraft":
        # Moving, zooming and extra requests are only written for flat drawings. The template's own numbers still vary.
        still, requests = True, 0
    if not still:
        drawn = [f for s in solve(env, task)["states"] for f in facts(s)]
        if rng.random() < 0.5 or not sheet(task, rng, drawn):
            place(task, rng)
        task.world = random_world(rng).to_json()
    states = solve(env, task)["states"]
    if not still:
        if not task.needs_view:
            zoom(task, rng, [f for s in (states[0], states[-1]) for f in facts(s)])
    for _ in range(rng.randint(0, 0 if task.needs_view else requests)):
        state = solve(env, task)["states"][-1]
        if stage := interruption(task, state, rng):
            task.stages.append(stage)
    return task


def generate(
    names: list[str],
    count: int,
    seed: int,
    requests: int,
    commands: str,
    exams: str,
    parallel: int,
    still: bool,
    out: Path,
) -> int:
    """`count` tasks per template. Returns how many drafts were thrown away."""
    t0 = time.time()
    taken = public_tasks()  # a benchmark task must never turn up in training
    kept: list[Task] = []
    why: Counter[str] = Counter()
    apps = {n: make(PUBLIC[n], seed, 1).app for n in names}
    jobs = [(n, i) for n in names for i in range(1, count + 1)]

    def one(batch: list[tuple[str, int]]) -> list[tuple[Task | None, str]]:
        done: list[tuple[Task | None, str]] = []
        for app in sorted({apps[name] for name, _ in batch}):
            with ContainerEnv(app=app) as env:
                for name, i in [b for b in batch if apps[b[0]] == app]:
                    try:
                        task = draft(env, name, seed, i, requests, commands, still)
                        bad, _ = check_headless(env, task)
                    except Exception as ex:
                        bad = [f"{type(ex).__name__}: {str(ex)[:160]}"]
                    done.append((None, f"{name}: {bad[0]}") if bad else (task, ""))
        return done

    with ThreadPoolExecutor(parallel) as pool:
        for part in pool.map(one, [jobs[k::parallel] for k in range(min(parallel, len(jobs)))]):
            for task, reason in part:
                if task is None:
                    why[reason] += 1
                elif any(same_job(task, o) for o in [*taken, *kept] if o.template == task.template):
                    why[f"{task.template}: the same job as another task"] += 1
                else:
                    kept.append(task)
    kept.sort(key=lambda t: t.id)
    drafted = time.time() - t0

    pick = (
        kept
        if exams == "all"
        else []
        if exams in ("none", "0")
        else kept[:: max(1, len(kept) // int(exams))][: int(exams)]
    )
    with ThreadPoolExecutor(parallel) as pool:
        for task, bad in zip(pick, pool.map(_sit, pick), strict=True):
            if bad:
                kept.remove(task)
                why[f"{task.template}: {bad[0][:300]}"] += 1

    out.mkdir(parents=True, exist_ok=True)
    for t in kept:
        t.save(out)
    summary = {
        "asked": len(jobs), "kept": len(kept), "exams": len(pick), "thrown_away": dict(why.most_common()),
        "with_requests": dict(sorted(Counter(len(t.stages) for t in kept).items())),
        "modes": dict(Counter(t.mode for t in kept)), **spread(kept),
        "seconds": {"drafts": round(drafted), "exams": round(time.time() - t0 - drafted)},
    }  # fmt: skip
    (out / "batch.txt").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return sum(why.values())


def _sit(task: Task) -> list[str]:
    """The oracle takes the test in the very place and setup the task was made for."""
    try:
        return exam(task, cast(Setup, task.mode), None)
    except Exception as ex:
        return [repr(ex)[:300]]


def load_folder(folder: Path) -> list[Any]:
    from .task import load

    return [load(p) for p in sorted(folder.glob("*.json"))]

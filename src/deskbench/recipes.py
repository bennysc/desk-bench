"""Proves the command-to-mouse table: every recipe must draw exactly what its command draws."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from random import Random
from typing import Any

from .apps import module
from .env import SETUPS, ContainerEnv, Setup
from .geometry import compare, facts
from .hand import perform

EXACT = 1e-6  # mm. Both routes run the same engine on the same typed values, so nothing larger is acceptable.


def check_case(
    env: ContainerEnv,
    start: list[dict[str, Any]],
    step: dict[str, Any],
    sabotage: Any = None,
    app: str = "cadcraft",
    setup: str = "",
) -> list[str]:
    """Do one command by mouse in the open app and by command with no window, and compare."""
    m = module(app, setup)
    undo_arrays = [{"cmd": "explode", "handles": ["@made"]}] if step.get("associative") else []
    made = env.replay([start, [{**step, "id": "made"} if undo_arrays else step], undo_arrays])
    look = m.Look(made["states"][0], made["names"][0], m.CASE_VIEW)
    ops = m.recipe(step, look)
    if sabotage:
        ops = sabotage(ops)
    env.call("fresh", start=start, setup=m.setup(m.CASE_VIEW, start))
    bad = []
    if len(env.state()["entities"]) != len(made["states"][0]):
        return ["the start drawing is different"]
    late = perform(env, ops)
    state = env.state()
    if late:
        bad.append(f"{late} actions had not settled")
    if state["cmdline"]["prompt"].strip() != "Command:":
        bad.append(f"left a command open: {state['cmdline']['prompt']}")
    got, want = env.flat_entities(), made["states"][2]
    r = compare(facts(got), facts(want), EXACT)
    if not r["passed"]:
        bad.append(
            f"different result, {len(r['misses'])} missing: {str(r['misses'][:2])[:300]} extra {str(r['extra'][:2])[:200]}"
        )
    elif len(got) != len(want):
        bad.append(f"{len(got)} objects instead of {len(want)}")
    return bad


def check_all(
    rounds: int, parallel: int, setup: Setup = "controls", size: tuple[int, int] = (1280, 720), app: str = "cadcraft"
) -> int:
    """Every recipe with fresh random values each round. Returns the number of failures."""

    setup = setup if setup in SETUPS[app] else SETUPS[app][0]
    m = module(app, setup)

    def one(cmd: str) -> tuple[str, int, list[str]]:
        bad, n = [], 0
        with ContainerEnv(setup, app) as env:
            env.reset(size, 1, [])
            for k in range(rounds):
                for i, (*start, step) in enumerate(m.cases(cmd, Random(f"{cmd}:{k}"))):
                    n += 1
                    try:
                        found = check_case(env, start, step, app=app, setup=setup)
                    except Exception as ex:
                        found = [repr(ex)[:300]]
                    bad += [f"round {k} case {i}: {b}\n        {step}" for b in found]
        return cmd, n, bad

    failures = 0
    with ThreadPoolExecutor(parallel) as pool:
        for cmd, n, bad in pool.map(one, sorted(set(m.RECIPES) - {"view"})):
            failures += len(bad)
            print(
                f"{cmd:12} {'ok ' if not bad else 'BAD'} {n} cases", *bad[:4], sep="\n    " if bad else "", flush=True
            )
    return failures

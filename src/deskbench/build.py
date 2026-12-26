"""Makes tasks and checks them. A task that fails any check is thrown away, not patched."""

from __future__ import annotations

import base64
import io
import math
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from .env import ROOT, ContainerEnv, Setup
from .geometry import Fact, arc, circle, compare, facts, line, merged, polyline
from .hand import perform
from .task import Task, ready, score
from .templates import PUBLIC, make


def fill(env: ContainerEnv, task: Task) -> dict[str, Any]:
    """Run the solution without a window and store what it drew as the goal."""
    parts = [task.start, task.solution] + ([task.change.solution] if task.change else [])
    made = env.replay(parts)
    task.goal = [f.to_json() for f in facts(made["states"][1])]
    if task.change:
        task.change.goal = [f.to_json() for f in facts(made["states"][2])]
    return made


def read_dxf(data: bytes) -> list[Fact]:
    """The saved file as an independent library sees it."""
    import ezdxf

    out: list[Fact] = []
    e: Any
    for e in ezdxf.read(io.StringIO(data.decode("utf-8").replace("\r\n", "\n"))).modelspace():  # type: ignore[attr-defined]
        kind = e.dxftype()
        if kind == "LINE":
            out.append(line(e.dxf.start.x, e.dxf.start.y, e.dxf.end.x, e.dxf.end.y))
        elif kind == "CIRCLE":
            out.append(circle(e.dxf.center.x, e.dxf.center.y, e.dxf.radius))
        elif kind == "ARC":
            a, b = math.radians(e.dxf.start_angle), math.radians(e.dxf.end_angle)
            out.append(arc(e.dxf.center.x, e.dxf.center.y, e.dxf.radius, a, b))
        elif kind == "LWPOLYLINE":
            out += polyline([(p[0], p[1], p[2]) for p in e.get_points("xyb")], e.closed)
        else:
            out.append(Fact("other", (), kind))
    return merged(out)


def wrong(goal: list[Fact]) -> Iterator[tuple[str, list[Fact]]]:
    for i, f in enumerate(goal):
        rest = goal[:i] + goal[i + 1 :]
        yield f"missing {f.kind} {i}", rest
        yield f"duplicate {f.kind} {i}", [*goal, f]
        yield f"{f.kind} {i} half a millimetre off", [*rest, f.moved(0.5, 0)]
        if f.kind == "circle":
            yield f"circle {i} too large", [*rest, circle(f.nums[0], f.nums[1], f.nums[2] + 0.5)]
            yield f"circle {i} drawn with its diameter as radius", [*rest, circle(f.nums[0], f.nums[1], 2 * f.nums[2])]


def check_headless(env: ContainerEnv, task: Task) -> list[str]:
    """Fills in the goal and returns what is wrong with the task."""
    bad: list[str] = []
    made = fill(env, task)
    begin, goal = facts(made["states"][0]), [Fact.of(f) for f in task.goal]
    final = [Fact.of(f) for f in task.change.goal] if task.change else goal
    if any(f.kind == "other" for f in final):
        bad.append("the goal contains objects the grader cannot compare")
    if compare(begin, goal)["passed"]:
        bad.append("the start file already passes")
    if not compare(read_dxf(base64.b64decode(made["dxf"])), final)["passed"]:
        bad.append("ezdxf reads the saved file differently")
    if task.change and compare(goal, final)["passed"]:
        bad.append("ignoring the change passes")
    bad += [f"passes when wrong: {why}" for why, f in wrong(final) if compare(merged(f), final)["passed"]]
    if not compare(facts(env.replay([task.start, task.solution[::-1]])["states"][1]), goal)["passed"]:
        bad.append("doing the steps in reverse order fails")
    return bad


def check_gui(task: Task, setup: Setup, size: tuple[int, int]) -> list[str]:
    """The scripted hand must pass, including the change."""
    bad: list[str] = []
    with ContainerEnv(setup) as env:
        env.reset(size, 1, task.setup, task.start)
        if env.state()["undo"]:
            bad.append("the start file can be undone")
        late, before = perform(env, task.gui), None
        if task.change:
            state = env.state()
            if not ready(task.change, state["entities"], state["cmdline"]["prompt"]):
                bad.append("the change is never sent")
            before = state["entities"]
            late += perform(env, task.change.gui)
        result = score(task, env.flat_entities(), before)
    if not result["passed"] or not result.get("change", {}).get("applied", True):
        bad.append(f"scripted hand fails ({late} late): {str(result)[:700]}")
    return bad


GUI_CHECKS: list[tuple[Setup, tuple[int, int]]] = [("controls", (1920, 1080)), ("standard", (1280, 720))]


def build(seed: int, each: int, parallel: int) -> int:
    """Writes every public task that passes all checks. Returns how many did not."""
    tasks = [make(t, seed, i) for t in PUBLIC.values() for i in range(1, each + 1)]
    bad: dict[str, list[str]] = {}
    with ContainerEnv() as env:
        for t in tasks:
            bad[t.id] = check_headless(env, t)

    def hand(job: tuple[Task, Setup, tuple[int, int]]) -> list[str]:
        try:
            return [f"{job[1]} {job[2][0]}x{job[2][1]}: {b}" for b in check_gui(*job)]
        except Exception as ex:
            return [f"{job[1]} {job[2][0]}x{job[2][1]}: {ex!r}"[:600]]

    jobs = [(t, *c) for t in tasks if not bad[t.id] for c in GUI_CHECKS]
    with ThreadPoolExecutor(parallel) as pool:
        for job, found in zip(jobs, pool.map(hand, jobs), strict=True):
            bad[job[0].id] += found
    folder = ROOT / "tasks"
    folder.mkdir(exist_ok=True)
    for t in tasks:
        if bad[t.id]:
            (folder / f"{t.id}.json").unlink(missing_ok=True)
            print(f"{t.id:10} THROWN AWAY", *bad[t.id], sep="\n    ")
        else:
            t.save(folder)
            print(f"{t.id:10} ok  {len(t.goal)} facts" + ("  with a change" if t.change else ""))
    return sum(bool(b) for b in bad.values())

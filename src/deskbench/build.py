"""Makes tasks and checks them. A task that fails any check is thrown away, not patched."""

from __future__ import annotations

import base64
import io
import math
import tempfile
import time
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, cast

from .apps import NoRoute, module
from .env import ROOT, SETUPS, ContainerEnv, Setup
from .geometry import TOLERANCE, Fact, arc, circle, compare, facts, line, merged, polyline, progress
from .hand import perform
from .oracle import Oracle, compile_steps
from .recipes import EXACT
from .runner import Limits, run_task
from .task import Op, Step, Task, ready
from .templates import PUBLIC, make

MOST_ACTIONS = 0.6  # of the turns a task allows. An oracle needing more leaves a model too few to recover from a slip


def solve(env: ContainerEnv, task: Task) -> dict[str, Any]:
    """Run every command without a window. Fills in the goals, the milestones and the oracle.

    Returns the objects after each command: the start first, then one entry per command, changes included.
    """
    every: list[Step] = [*task.steps, *(s for stage in task.stages for s in stage.steps)]
    made = env.replay([task.start, *([s] for s in every)])
    states, names, n = made["states"], made["names"], len(task.steps)
    ops = compile_steps(every, states[:-1], names[:-1], task.view, task.app, task.mode)
    begin, goal = facts(states[0]), facts(states[n])
    task.begin = [f.to_json() for f in begin]
    task.goal, task.oracle = [f.to_json() for f in goal], [op for o in ops[:n] for op in o]
    task.milestones = [progress(facts(s), begin, goal) for s in states[: n + 1]]
    for stage in task.stages:
        here, n = n, n + len(stage.steps)
        stage.goal = [f.to_json() for f in facts(states[n])]
        stage.oracle = [op for o in ops[here:n] for op in o]
    return {**made, "ops": ops}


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
        elif kind == "TEXT":
            out.append(Fact("text", (e.dxf.insert.x, e.dxf.insert.y, e.dxf.height, e.dxf.rotation), e.dxf.text))
        elif kind == "MTEXT":
            out.append(Fact("mtext", (e.dxf.insert.x, e.dxf.insert.y, e.dxf.char_height, e.get_rotation()), e.text))
        elif kind == "DIMENSION":
            names = ("linear", "aligned", "angular", "diameter", "radius")
            turn = f" {e.dxf.angle % 180:g}" if e.dimtype == 0 else ""
            spots = [
                e.dxf.get(k, (0, 0, 0))[i] for k in ("defpoint2", "defpoint3", "defpoint", "defpoint4") for i in (0, 1)
            ]
            words = "" if e.dxf.text == "<>" else e.dxf.text
            out.append(Fact("dim", (e.get_measurement(), *spots), f"{names[e.dimtype]}{turn}:{words}"))
        elif kind == "IMAGE":
            (w, h), u, v = e.dxf.image_size.vec2, e.dxf.u_pixel, e.dxf.v_pixel
            name = e.image_def.dxf.filename.rsplit("/", 1)[-1]
            out.append(Fact("image", (e.dxf.insert.x, e.dxf.insert.y, u.x * w, u.y * w, v.x * h, v.y * h), name))
        else:
            out.append(Fact("other", (), kind))
    return merged(out)


def _doable_without_looking(task: Task, every: list[Step], made: dict[str, Any]) -> bool:
    keep = [k for k, s in enumerate(every) if s["cmd"] != "view"]
    try:
        compile_steps(
            [every[k] for k in keep],
            [made["states"][k] for k in keep],
            [made["names"][k] for k in keep],
            task.view,
            task.app,
            task.mode,
        )
    except NoRoute:
        return False
    return True


def wrong(goal: list[Fact], tolerance: float = TOLERANCE) -> Iterator[tuple[str, list[Fact]]]:
    off = max(0.5, 3 * tolerance)
    for i, f in enumerate(goal):
        rest = goal[:i] + goal[i + 1 :]
        yield f"missing {f.kind} {i}", rest
        yield f"duplicate {f.kind} {i}", [*goal, f]
        yield f"{f.kind} {i} {off:g} mm off", [*rest, f.moved(off, 0)]
        if f.kind == "circle":
            yield f"circle {i} too large", [*rest, circle(f.nums[0], f.nums[1], f.nums[2] + off)]
            yield f"circle {i} drawn with its diameter as radius", [*rest, circle(f.nums[0], f.nums[1], 2 * f.nums[2])]


def check_headless(env: ContainerEnv, task: Task) -> tuple[list[str], dict[str, Any]]:
    """Fills in the task and returns what is wrong with it, and what each command made."""
    bad: list[str] = []
    made = solve(env, task)
    states, n = made["states"], len(task.steps)
    every = [*task.steps, *(s for stage in task.stages for s in stage.steps)]
    goal, final = [Fact.of(f) for f in task.goal], task.final
    if any(f.kind == "other" for f in final):
        bad.append("the goal contains objects the grader cannot compare")
    if "dxf" in made and not compare(read_dxf(base64.b64decode(made["dxf"])), final, EXACT)["passed"]:
        bad.append("ezdxf reads the saved file differently")
    bad += [
        f"passes when wrong: {why}"
        for why, f in wrong(final, task.tolerance)
        if compare(merged(f), final, task.tolerance)["passed"]
    ]

    looks = [k for k, s in enumerate(every) if s["cmd"] == "view"]
    if task.needs_view:
        # What must be read off a scan cannot be judged from the clicks alone.
        scanned = any(f.kind == "image" for f in facts(states[0]))
        if not scanned and _doable_without_looking(task, every, made):
            bad.append("needs_view is set, but everything can be clicked from the first view")
    elif looks:
        bad.append("a step changes the view, but needs_view is not set")
    elif unseen := module(task.app).hidden([*facts(states[0]), *final], task.view):
        bad.append(f"{len(unseen)} shapes start out of sight or under a panel, such as {unseen[0].to_json()}")

    # Milestones: the goal is reached by the last command, not before, and no command moves away from it.
    if (
        task.milestones[0] != 0
        or task.milestones[-1] != 1
        or any(compare(facts(s), goal, task.tolerance)["passed"] for s in states[:n])
    ):
        bad.append(f"milestones do not run from 0 to the goal at the last command: {task.milestones}")
    if any(b < a for a, b in zip(task.milestones, task.milestones[1:], strict=False)):
        bad.append(f"a command undoes earlier progress: {task.milestones}")
    before = goal
    for k, stage in enumerate(task.stages, 1):
        now = [Fact.of(f) for f in stage.goal]
        if compare(before, now, task.tolerance)["passed"]:
            bad.append(f"ignoring change {k} passes")
        before = now

    # Each request goes out when the one before it is finished, and not earlier.
    at = n
    for k, stage in enumerate(task.stages):
        if not ready(task, k, states[at], "Command:"):
            bad.append(f"change {k + 1} is never sent to an agent that finishes everything first")
        if k and any(ready(task, k, states[q], "Command:") for q in range(at - len(task.stages[k - 1].steps) + 1)):
            bad.append(f"change {k + 1} is sent before change {k} is finished")
        at += len(stage.steps)

    # Every command is needed.
    for k, step in enumerate(every):
        if k in looks:
            continue
        try:
            without = env.replay([task.start, every[:k] + every[k + 1 :]])["states"][1]
        except Exception:
            continue  # a later command needs what this one makes
        if compare(facts(without), final, task.tolerance)["passed"]:
            bad.append(f"command {k + 1} ({step['cmd']}) is not needed")

    # The same shapes made another way pass too.
    outlines = [e["handle"] for e in states[-1] if e["geometry"]["type"] == "lwPolyline"]
    if outlines:
        pieces = env.replay([task.start, every, [{"cmd": "explode", "handles": outlines}]])["states"][2]
        if len(pieces) == len(states[-1]) or not compare(facts(pieces), final, EXACT)["passed"]:
            bad.append("outlines drawn as separate lines fail")
    if not any("@" in str(s) for s in every) and len(every) > 1:
        if not compare(facts(env.replay([task.start, every[::-1]])["states"][1]), final)["passed"]:
            bad.append("doing the steps in reverse order fails")
    for k, way in enumerate(task.other_ways, 1):
        if sorted(s["cmd"] for s in way) == sorted(s["cmd"] for s in task.steps):
            bad.append(f"other way {k} uses the same commands, so it proves nothing")
        if not compare(facts(env.replay([task.start, way])["states"][1]), goal, EXACT)["passed"]:
            bad.append(f"other way {k} ends in a different drawing, so the prompt may allow two answers")
    if env.replay([task.start, every])["states"][1] != states[-1]:
        bad.append("building it twice gives different results")
    longest = len(task.oracle) + sum(len(s.oracle) for s in task.stages)
    most = round(MOST_ACTIONS * task.max_steps)
    if longest > most:
        bad.append(f"the oracle needs {longest} actions, more than {most}")
    return bad, made


def check_steps(task: Task, made: dict[str, Any], setup: Setup, size: tuple[int, int]) -> list[str]:
    """After every single command, the drawing made by mouse must equal the one made by the command."""
    every = [*task.steps, *(s for stage in task.stages for s in stage.steps)]
    with ContainerEnv(setup, task.app) as env:
        env.reset(size, 1, task.setup, task.start)
        state = env.state()
        if state["undo"]:
            return ["the start file can be undone"]
        todo: list[list[Op]] = [[], *made["ops"]]
        for k, ops in enumerate(todo):
            what = f"after command {k} ({every[k - 1]['cmd']})" if k else "at the start"
            late = perform(env, ops)
            state = env.state()
            r = compare(facts(state["entities"]), facts(made["states"][k]), EXACT)
            if not r["passed"] or len(state["entities"]) != len(made["states"][k]):
                return [f"mouse and command differ {what}: {str(r['misses'][:2])[:300]} {str(r['extra'][:2])[:200]}"]
            if k and every[k - 1]["cmd"] == "view":
                (x0, y0), (x1, y1) = every[k - 1]["p1"], every[k - 1]["p2"]
                cx, cy = state["view"]["center"]
                if max(abs(cx - (x0 + x1) / 2), abs(cy - (y0 + y1) / 2)) > 0.01 * abs(y1 - y0):
                    return [f"{what}: the app shows another place, {state['view']}"]
            if late or state["cmdline"]["prompt"].strip() != "Command:":
                return [f"{what}: {late} actions unsettled, prompt {state['cmdline']['prompt']!r}"]
    return []


def exam(task: Task, setup: Setup, size: tuple[int, int] | None, out: Path | None = None) -> list[str]:
    """The oracle takes the test through the same runner and grader as a model. Only a perfect score will do."""
    with tempfile.TemporaryDirectory() as tmp:
        r = run_task(task, Oracle(task), setup, out or Path(tmp), Limits(), size, tolerance=EXACT)
    g = r.get("grade") or {}
    n = len(task.stages)
    perfect = (
        r["end"] == "done"
        and g.get("passed") is True
        and g["progress"] == 1
        and not (g["unexpected"] or g["misses"] or r["bad_actions"] or r["late"] or r["typed_commands"])
        and r["requests_sent"] == n
        and abs(r["reward"]["total"] - 1) < 0.001
        and (not n or g["change"] == {"sent": n, "applied": True, "old_gone": True})
    )
    return (
        []
        if perfect
        else [
            f"the oracle does not score perfectly: {r['end']} {r.get('error', '')} {str(g)[:500]} reward {r.get('reward')}"[
                :900
            ]
        ]
    )


GUI_CHECKS: list[tuple[Setup, tuple[int, int]]] = [("controls", (1920, 1080)), ("standard", (1280, 720))]


def gui_checks(task: Task) -> list[tuple[Setup, tuple[int, int]]]:
    """Both screens, each with the other setup. An app that has only one gets that twice, and so does work by hand."""
    if task.mode.endswith("by-hand"):
        return [(cast(Setup, task.mode), size) for _, size in GUI_CHECKS]
    return [(s if s in SETUPS[task.app] else SETUPS[task.app][0], size) for s, size in GUI_CHECKS]


def check_gui(job: tuple[Task, dict[str, Any], Setup, tuple[int, int], str]) -> list[str]:
    task, made, setup, size, what = job
    try:
        found = check_steps(task, made, setup, size) if what == "steps" else exam(task, setup, size)
    except Exception as ex:
        found = [repr(ex)[:600]]
    return [f"{what}, {setup} {size[0]}x{size[1]}: {b}" for b in found]


def make_one(job: tuple[str, int, int]) -> tuple[Task, float]:
    t = time.time()
    return make(PUBLIC[job[0]], *job[1:]), time.time() - t


def build(seed: int, each: int, parallel: int, only: list[str] | None = None, quick: bool = False) -> int:
    """Writes every public task that passes all checks. Returns how many did not.

    `quick` leaves out the checks in the real app, which take minutes. For drafts only: see if a task is worth proving.
    """
    began = time.time()
    wanted = [(name, seed, i) for name in PUBLIC for i in range(1, each + 1) if not only or name in only]
    with ProcessPoolExecutor(
        min(parallel, len(wanted))
    ) as makers:  # the search for one right answer is plain computing
        drafts = list(makers.map(make_one, wanted))
    tasks = [t for t, _ in drafts]
    slow, took = max(drafts, key=lambda d: d[1])
    print(f"made in {time.time() - began:.0f} s, the longest {slow.id} with {took:.0f} s", flush=True)
    began = time.time()
    bad: dict[str, list[str]] = {}
    made: dict[str, dict[str, Any]] = {}

    def without_window(app: str) -> None:
        with ContainerEnv(SETUPS[app][0], app=app) as env:
            for t in [t for t in tasks if t.app == app]:
                try:
                    bad[t.id], made[t.id] = check_headless(env, t)
                except Exception as ex:
                    bad[t.id] = [repr(ex)[:600]]

    with ThreadPoolExecutor(parallel) as pool:
        list(pool.map(without_window, sorted({t.app for t in tasks})))
    print(f"checked without a window in {time.time() - began:.0f} s", flush=True)
    began = time.time()
    folder = ROOT / "tasks"
    folder.mkdir(exist_ok=True)

    def finish(t: Task) -> None:
        if bad[t.id]:
            (folder / f"{t.id}.json").unlink(missing_ok=True)
            print(f"{t.id:12} THROWN AWAY", *bad[t.id], sep="\n    ", flush=True)
            return
        t.save(folder)
        steps = len(t.oracle) + sum(len(s.oracle) for s in t.stages)
        proof = "DRAFT, not proven in the app; the oracle plans" if quick else "oracle perfect in"
        print(f"{t.id:12} ok  {len(t.final)} facts, {len(t.stages)} changes, {proof} {steps} actions", flush=True)

    good = [t for t in tasks if not bad[t.id] and not quick]
    left = {t.id: [(t, made[t.id], *c, what) for c in gui_checks(t) for what in ("steps", "exam")] for t in good}
    for t in tasks:
        if t.id not in left:
            finish(t)
    with ThreadPoolExecutor(parallel) as pool:
        running = {pool.submit(check_gui, job): job for jobs in left.values() for job in jobs}
        for done in as_completed(running):
            job = running[done]
            bad[job[0].id] += done.result()
            left[job[0].id].remove(job)
            if not left[job[0].id]:
                finish(job[0])
    print(f"proven in the apps in {time.time() - began:.0f} s", flush=True)
    return sum(bool(b) for b in bad.values())

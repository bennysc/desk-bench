"""Ways to turn one good task into many. Each takes a task and a random generator, and leaves the job itself intact.

A variation may only do what it can prove is safe: it works on the commands and on the few words of a prompt it fully
understands, and leaves a task alone otherwise. Everything it makes goes through the same checks as a new task.
"""

from __future__ import annotations

import copy
import math
import re
from random import Random
from typing import Any

from . import where
from .apps import cadcraft
from .geometry import Fact, distance, error, facts, points_on
from .task import Stage, Step, Task
from .templates import around

# What moves with the part, and what does not. A parameter in neither list means the task cannot be moved.
POINTS = {"p1", "p2", "p3", "center", "base", "side", "pick", "at"}
LISTS = {"points", "vertices"}
FIXED = {"id", "cmd", "radius", "closed", "handles", "handle", "h1", "h2", "delta", "angle", "factor", "erase", "distance",
         "d1", "d2", "rows", "cols", "rowSpacing", "colSpacing", "count", "associative", "height", "text", "rotation", "png", "width"}  # fmt: skip
NUMBER = r"-?\d+(?:\.\d+)?"
PLACE = re.compile(rf"(?<![\d.,]){NUMBER},\s?{NUMBER}(?![\d])")
ORIGIN = re.compile(r"(?<![\d.,-])0,0(?!\d|\.\d)")  # also at the end of a sentence


def _shifted(step: Step, dx: float, dy: float) -> Step:
    def move(p: Any) -> Any:
        if isinstance(p, dict):
            return {**p, "p": move(p["p"])}
        return [p[0] + dx, p[1] + dy]

    out = {}
    for k, v in step.items():
        if k not in POINTS | LISTS | FIXED:
            raise ValueError(f"cannot move a step with {k!r}")
        out[k] = move(v) if k in POINTS else [move(p) for p in v] if k in LISTS else v
    return out


def movable(task: Task) -> bool:
    """Only if the prompts name no place at all, or a single anchor at 0,0 that can be rewritten."""
    text = " ".join([task.prompt, *(s.prompt for s in task.stages)])
    if task.app != "cadcraft":
        return False
    if re.search(r"\b(origin|axis|axes|coordinate|x ?=|y ?=)", text, re.I) or "@circle:" in str(task):
        return False
    places = PLACE.findall(text)
    return all(ORIGIN.fullmatch(p) for p in places) and (bool(places) or bool(task.start))


def _places(task: Task) -> list[str]:
    return PLACE.findall(" ".join([task.prompt, *(s.prompt for s in task.stages)]))


def _reworded(task: Task, before: list[str]) -> None:
    """The oracle follows the commands and never reads the prompt, so it cannot notice words left behind."""
    now = _places(task)
    if len(now) != len(before) or set(now) & set(before):
        raise ValueError(f"the job moved, but the prompt still names {sorted(set(now) & set(before))}")


def place(task: Task, rng: Random) -> bool:
    """Put the whole job somewhere else in the drawing."""
    if not movable(task):
        return False
    before = _places(task)
    dx, dy = (rng.choice([-1, 1]) * rng.randint(20, 600) / 2 for _ in "xy")
    task.prompt = ORIGIN.sub(f"{where.n(dx)},{where.n(dy)}", task.prompt)
    task.start = [_shifted(s, dx, dy) for s in task.start]
    task.steps = [_shifted(s, dx, dy) for s in task.steps]
    for stage in task.stages:
        stage.prompt = ORIGIN.sub(f"{where.n(dx)},{where.n(dy)}", stage.prompt)
        stage.steps = [_shifted(s, dx, dy) for s in stage.steps]
    task.other_ways = [[_shifted(s, dx, dy) for s in way] for way in task.other_ways]
    task.view = [[x + dx, y + dy] for x, y in task.view]
    _reworded(task, before)
    return True


def sheet(task: Task, rng: Random, shapes: list[Fact]) -> bool:
    """Say where the part goes by its place on a sheet, a large rectangle that is already in the drawing.

    `shapes` is everything the task ever draws. Only for tasks that start empty and name one anchor.
    """
    text = " ".join([task.prompt, *(s.prompt for s in task.stages)])
    anchor = re.compile(r"\b(?:at|on) 0,0(?!\d|\.\d)")
    if task.start or not movable(task) or len(ORIGIN.findall(text)) != 1 or len(anchor.findall(task.prompt)) != 1:
        return False
    xs, ys = zip(*(p for f in shapes for p in points_on(f)), strict=True)
    for _ in range(40):
        w = round(max(xs) - min(xs)) + rng.randint(3, 12) * 10
        h = round(max(ys) - min(ys)) + rng.randint(3, 9) * 10
        x0, y0 = (rng.choice([-1, 1]) * rng.randint(0, 400) / 2 for _ in "xy")
        words, (dx, dy) = where.inside(rng, ("the sheet", x0, y0, x0 + w, y0 + h))
        gap = min(min(xs) + dx - x0, min(ys) + dy - y0, x0 + w - max(xs) - dx, y0 + h - max(ys) - dy)
        if gap >= 5:
            break
    else:
        return False
    words = words.removeprefix("inside the sheet, ")
    task.prompt = "The large rectangle already in the drawing is the sheet. Leave it as it is. " + anchor.sub(
        lambda m: words, task.prompt
    )
    task.steps = [_shifted(s, dx, dy) for s in task.steps]
    for stage in task.stages:
        stage.steps = [_shifted(s, dx, dy) for s in stage.steps]
    task.other_ways = [[_shifted(s, dx, dy) for s in way] for way in task.other_ways]
    task.start = [{"id": "sheet", "cmd": "rectang", "p1": [x0, y0], "p2": [x0 + w, y0 + h]}]
    task.view = around(x0, y0, x0 + w, y0 + h)
    if _places(task):
        raise ValueError("the prompt still names the old place")
    return True


def zoom(task: Task, rng: Random, shapes: list[Fact]) -> bool:
    """Start a little further out, and not quite centred, with everything still in sight."""
    (x0, y0), (x1, y1) = task.view
    w, h = x1 - x0, y1 - y0
    for _ in range(12):
        k = rng.uniform(1.05, 1.3)
        cx = (x0 + x1) / 2 + rng.uniform(-0.12, 0.12) * w
        cy = (y0 + y1) / 2 + rng.uniform(-0.12, 0.12) * h
        view = [
            [round(cx - k * w / 2, 2), round(cy - k * h / 2, 2)],
            [round(cx + k * w / 2, 2), round(cy + k * h / 2, 2)],
        ]
        if not cadcraft.hidden(shapes, view):
            task.view = view
            return True
    return False


def _fits(new: Fact, others: list[Fact], view: list[list[float]]) -> bool:
    """Clear of everything else, so nothing merges, and in plain sight."""
    apart = all(min(distance(o, *p) for p in points_on(new)) >= 1.5 for o in others)
    return apart and not cadcraft.hidden([new], view)


def interruption(task: Task, state: list[dict[str, Any]], rng: Random) -> Stage | None:
    """A new request about one circle of the finished drawing, or none if nothing can be asked without doubt.

    `state` is the drawing once everything asked so far is done.
    """
    shapes = facts(state)
    circles = [f for f in shapes if f.kind == "circle"]
    rects = where.rectangles(state)
    end = " Leave everything else as it is."
    for _ in range(60):
        kind = rng.choice(["shift", "place", "place", "resize", "resize", "erase", "add", "add"])
        if kind == "add":
            place, (x, y) = where.somewhere(rng, circles, rects, task.view)
            says, wide = where.size(rng, circles)
            if wide >= 3 and _fits(Fact("circle", (x, y, wide / 2)), shapes, task.view):
                step = {"cmd": "circle", "center": [x, y], "radius": wide / 2}
                return Stage(f"Add one more circle with {says}. Its centre goes {place}.{end}", [step])
            continue
        if not circles:
            continue
        k = rng.randrange(len(circles))
        if not (ways := where.names(circles, k)):
            continue
        name = rng.choice(ways)
        x, y, r = circles[k].nums
        ref = "@circle:" + ",".join(repr(v) for v in (x, y, r))
        others = [f for f in shapes if f is not circles[k]]
        if kind == "erase" and len(circles) > 1:
            return Stage(f"Actually, delete {name}.{end}", [{"cmd": "erase", "handles": [ref]}])
        if kind == "shift":
            word, sx, sy = rng.choice([("to the right", 1, 0), ("to the left", -1, 0), ("up", 0, 1), ("down", 0, -1)])
            far = rng.randint(6, 30) / 2
            text, to = f"Move {name} {where.n(far)} mm {word}.{end}", (x + sx * far, y + sy * far)
        elif kind == "place":
            place, to = where.somewhere(rng, circles, rects, task.view, skip=k)
            text = f"Move {name} so that its centre is {place}.{end}"
        if kind in ("shift", "place"):
            if math.dist(to, (x, y)) >= 3 and _fits(Fact("circle", (*to, r)), others, task.view):
                return Stage(text, [{"cmd": "move", "handles": [ref], "delta": [to[0] - x, to[1] - y]}])
        if kind == "resize":
            says, wide = where.size(rng, circles, 2 * r, skip=k)
            differs = abs(wide - 2 * r) > 0.25 * min(wide, 2 * r)
            if wide >= 3 and differs and _fits(Fact("circle", (x, y, wide / 2)), others, task.view):
                text = f"Change {name} to {says}, with its centre where it is.{end}"
                return Stage(text, [{"cmd": "scale", "handles": [ref], "base": [x, y], "factor": wide / 2 / r}])
    return None


def same_job(a: Task, b: Task) -> bool:
    """Whether two tasks ask for the same thing in the same place."""

    def alike(p: list[Any], q: list[Any]) -> bool:
        left = [Fact.of(f) for f in q]
        return len(p) == len(q) and all(any(error(Fact.of(f), g) < 1e-3 for g in left) for f in p)

    return (
        len(a.stages) == len(b.stages)
        and alike(a.begin, b.begin)
        and alike(a.goal, b.goal)
        and all(alike(s.goal, t.goal) for s, t in zip(a.stages, b.stages, strict=True))
    )


def clone(task: Task) -> Task:
    return copy.deepcopy(task)


def spread(tasks: list[Task]) -> dict[str, Any]:
    """How different a batch really is, for the report."""
    corner = [min((f[1] for f in (t.goal or t.begin) if len(f) > 1), default=0.0) for t in tasks]
    mid = sum(corner) / max(1, len(corner))
    return {
        "prompts": len({t.prompt for t in tasks}),
        "requests": len({s.prompt for t in tasks for s in t.stages}),
        "screens": len({tuple(t.world.get("screen", ())) for t in tasks}),
        "windowed": sum(bool(t.world.get("window")) for t in tasks),
        "place_spread_mm": round(math.sqrt(sum((c - mid) ** 2 for c in corner) / max(1, len(corner)))),
    }

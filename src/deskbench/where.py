"""Many ways to say where something goes or how big it is.

The numbers in the sentence come first and the exact place is worked out from them, so the words and the goal
can never disagree. The goal itself is always plain coordinates, however it was put into words.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from random import Random
from typing import Any

from .geometry import Fact

Point = tuple[float, float]
Said = tuple[str, Point]
Rect = tuple[str, float, float, float, float]  # what to call it, then left, bottom, right, top


def n(v: float) -> str:
    return f"{round(v, 4):g}"


def names(circles: list[Fact], k: int) -> list[str]:
    """Every way to point at one circle that fits no other, and by a margin anyone can see."""
    x, y, r = circles[k].nums
    rest = [c.nums for i, c in enumerate(circles) if i != k]
    if not rest:
        return ["the circle"]
    out = []
    if all(r > 1.25 * o[2] for o in rest):
        out.append("the largest circle")
    if all(1.25 * r < o[2] for o in rest):
        out.append("the smallest circle")
    if all(abs(r - o[2]) > 0.2 * max(r, o[2]) for o in rest):
        out.append(f"the {n(2 * r)} mm diameter circle")
    gap = 4.0
    sides = (
        (1, 0, "furthest to the right"),
        (-1, 0, "furthest to the left"),
        (1, 1, "highest up"),
        (-1, 1, "lowest down"),
    )
    for sign, axis, word in sides:
        if all(sign * ((x, y)[axis] - o[axis]) > gap for o in rest):
            out.append(f"the circle whose centre is {word}")
    level, beside = any(abs(o[1] - y) < 1e-6 for o in rest), any(abs(o[0] - x) < 1e-6 for o in rest)
    for sx, across in ((1, "right"), (-1, "left")):
        for sy, up in ((1, "top"), (-1, "bottom")):
            edge = all(sx * (x - o[0]) > gap or abs(o[0] - x) < 1e-6 for o in rest)
            end = all(sy * (y - o[1]) > gap or abs(o[1] - y) < 1e-6 for o in rest)
            if level and beside and edge and end:
                out.append(f"the circle in the {up} {across} corner")
    return out


def rectangles(entities: list[dict[str, Any]]) -> list[Rect]:
    """Upright rectangles that can be named without doubt."""
    found = []
    for e in entities:
        g = e["geometry"]
        if (
            g["type"] != "lwPolyline"
            or not g["closed"]
            or len(g["vertices"]) != 4
            or any(v["bulge"] for v in g["vertices"])
        ):
            continue
        xs, ys = sorted({v["p"]["x"] for v in g["vertices"]}), sorted({v["p"]["y"] for v in g["vertices"]})
        if len(xs) == 2 and len(ys) == 2:
            found.append((xs[0], ys[0], xs[1], ys[1]))

    def area(r: tuple[float, float, float, float]) -> float:
        return (r[2] - r[0]) * (r[3] - r[1])

    if len(found) == 1:
        return [("the rectangle", *found[0])]
    out: list[Rect] = []
    for r in found:
        rest = [o for o in found if o is not r]
        if all(area(r) > 1.25 * area(o) for o in rest):
            out.append(("the largest rectangle", *r))
        elif all(1.25 * area(r) < area(o) for o in rest):
            out.append(("the smallest rectangle", *r))
        elif all(r[0] < o[0] - 4 for o in rest):
            out.append(("the rectangle furthest to the left", *r))
        elif all(r[2] > o[2] + 4 for o in rest):
            out.append(("the rectangle furthest to the right", *r))
    return out


def _half(rng: Random, low: float, high: float) -> float:
    return rng.randint(math.ceil(2 * low), max(math.ceil(2 * low), math.floor(2 * high))) / 2


def inside(rng: Random, rect: Rect, plain: bool = False) -> Said:
    """Somewhere inside a rectangle, by distance or share, from either side."""
    name, x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0
    left, low = rng.random() < 0.5, rng.random() < 0.5
    side, end = "left" if left else "right", "bottom" if low else "top"
    how = "mm" if plain else rng.choice(["mm", "percent", "mixed"])
    if how == "mm":
        a, b = _half(rng, 0.1 * w, 0.9 * w), _half(rng, 0.1 * h, 0.9 * h)
        text = f"inside {name}, {n(a)} mm from {name}'s {side} edge and {n(b)} mm from {name}'s {end} edge"
    else:
        p = rng.randint(10, 90)
        a = w * p / 100
        across = f"{p}% of the way across from {name}'s {side} edge"
        if how == "percent":
            q = rng.randint(10, 90)
            b = h * q / 100
            text = f"inside {name}, {across} and {q}% of the way {'up' if low else 'down'} from {name}'s {end} edge"
        else:
            b = _half(rng, 0.1 * h, 0.9 * h)
            text = f"inside {name}, {across} and {n(b)} mm from {name}'s {end} edge"
    return text, (x0 + a if left else x1 - a, y0 + b if low else y1 - b)


def beside(rng: Random, name: str, c: Fact) -> Said:
    a, b = (rng.choice([-1, 1]) * _half(rng, 4, 45) for _ in "xy")
    text = f"{n(abs(a))} mm to the {'right' if a > 0 else 'left'} of and {n(abs(b))} mm {'above' if b > 0 else 'below'} the centre of {name}"
    return text, (c.nums[0] + a, c.nums[1] + b)


def around(rng: Random, name: str, c: Fact) -> Said:
    d, turn = _half(rng, 8, 50), rng.choice([15, 20, 30, 45, 60, 75])
    sx, sy = rng.choice([-1, 1]), rng.choice([-1, 1])
    text = (
        f"{n(d)} mm from the centre of {name}, in the direction {turn}° {'above' if sy > 0 else 'below'} "
        f"horizontal towards the {'right' if sx > 0 else 'left'}"
    )
    t = math.radians(turn)
    return text, (c.nums[0] + sx * d * math.cos(t), c.nums[1] + sy * d * math.sin(t))


def between(rng: Random, one: tuple[str, Fact], two: tuple[str, Fact]) -> Said:
    p = rng.choice([50, rng.randint(15, 85)])
    (x0, y0), (x1, y1) = one[1].nums[:2], two[1].nums[:2]
    spot = (x0 + (x1 - x0) * p / 100, y0 + (y1 - y0) * p / 100)
    if p == 50:
        return f"exactly halfway between the centres of {one[0]} and {two[0]}", spot
    return f"{p}% of the way along the straight line from the centre of {one[0]} to the centre of {two[0]}", spot


def absolute(rng: Random, view: list[list[float]]) -> Said:
    (x0, y0), (x1, y1) = view
    x, y = _half(rng, x0, x1), _half(rng, y0, y1)
    return f"at {n(x)},{n(y)}", (x, y)


def somewhere(rng: Random, circles: list[Fact], rects: list[Rect], view: list[list[float]], skip: int = -1) -> Said:
    """One place in one random wording. `skip` is a circle that must not be the reference, because it is the one to move."""
    known = [(rng.choice(ways), c) for k, c in enumerate(circles) if k != skip and (ways := names(circles, k))]
    kinds: list[Callable[[], Said]] = [lambda: absolute(rng, view)]
    if rects:
        kinds += [lambda: inside(rng, rng.choice(rects))] * 2
    if known:
        kinds += [lambda: beside(rng, *rng.choice(known)), lambda: around(rng, *rng.choice(known))]
    if len(known) > 1:
        kinds += [lambda: between(rng, *rng.sample(known, 2))]
    return rng.choice(kinds)()


def size(rng: Random, circles: list[Fact], now: float | None = None, skip: int = -1) -> tuple[str, float]:
    """A diameter in words, and its value. `now` is the current diameter, when something is being resized."""
    known = [(rng.choice(ways), c) for k, c in enumerate(circles) if k != skip and (ways := names(circles, k))]
    kinds = ["plain"] + ["same", "share"] * bool(known) + ["times"] * bool(now)
    kind = rng.choice(kinds)
    if kind == "times" and now:
        k = rng.choice([0.5, 0.6, 0.75, 1.4, 1.5, 1.75, 2])
        return f"{n(k)} times its current diameter", k * now
    if kind in ("same", "share"):
        name, c = rng.choice(known)
        if kind == "same":
            return f"the same diameter as {name}", 2 * c.nums[2]
        k = rng.choice([0.5, 0.75, 1.5, 2])
        return f"{n(k)} times the diameter of {name}", 2 * k * c.nums[2]
    d = _half(rng, 3, 24)
    return f"a diameter of {n(d)} mm", d

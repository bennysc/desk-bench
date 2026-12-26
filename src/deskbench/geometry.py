"""What a drawing looks like, whatever objects it was made from.

A rectangle drawn as one polyline, as four lines, or from another corner gives the same facts. Polylines are
split into lines and arcs, and pieces that continue each other end to end are joined. Nothing else is
forgiven: overlapping copies stay separate, so a duplicate still counts as something extra.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

TOLERANCE = 0.01  # mm. Typed values and object snaps are exact; a hand-placed click is not.


@dataclass(frozen=True)
class Fact:
    """kind and its numbers. line: x1 y1 x2 y2. circle: x y r. arc: x y r, then start and end point."""

    kind: str
    nums: tuple[float, ...]
    note: str = ""

    def to_json(self) -> list[Any]:
        return [self.kind, *(round(n, 6) + 0.0 for n in self.nums)] + ([self.note] if self.note else [])

    @staticmethod
    def of(row: Sequence[Any]) -> Fact:
        nums = tuple(float(n) for n in row[1:] if not isinstance(n, str))
        return Fact(row[0], nums, next((n for n in row[1:] if isinstance(n, str)), ""))

    def moved(self, dx: float, dy: float) -> Fact:
        """The same shape shifted. The third number of a circle or arc is its radius, not a position."""
        pos = [i for i in range(len(self.nums)) if not (self.kind in ("circle", "arc") and i == 2)]
        nums = list(self.nums)
        for k, i in enumerate(pos):
            nums[i] += dx if k % 2 == 0 else dy
        return replace(self, nums=tuple(nums))


def line(x1: float, y1: float, x2: float, y2: float) -> Fact:
    a, b = sorted([(x1, y1), (x2, y2)], key=lambda p: (round(p[0], 3), round(p[1], 3)))
    return Fact("line", (*a, *b))


def circle(x: float, y: float, r: float) -> Fact:
    return Fact("circle", (x, y, r))


def arc(x: float, y: float, r: float, start: float, end: float) -> Fact:
    """Counter-clockwise from start to end, in radians."""
    p = (x + r * math.cos(start), y + r * math.sin(start), x + r * math.cos(end), y + r * math.sin(end))
    return Fact("arc", (x, y, r, *p))


def _edge(p: tuple[float, float], q: tuple[float, float], bulge: float) -> Fact | None:
    if math.dist(p, q) < 1e-9:
        return None
    if abs(bulge) < 1e-9:
        return line(*p, *q)
    # bulge = tan(sweep / 4), positive when the arc runs counter-clockwise from p to q.
    h = (1 - bulge * bulge) / (4 * bulge)
    cx = (p[0] + q[0]) / 2 - h * (q[1] - p[1])
    cy = (p[1] + q[1]) / 2 + h * (q[0] - p[0])
    a, b = (p, q) if bulge > 0 else (q, p)
    return arc(cx, cy, math.dist((cx, cy), p), math.atan2(a[1] - cy, a[0] - cx), math.atan2(b[1] - cy, b[0] - cx))


def polyline(points: Sequence[tuple[float, float, float]], closed: bool) -> list[Fact]:
    """Points are x, y and the bulge of the edge that leaves them."""
    ends = list(points[1:]) + ([points[0]] if closed else [])
    return [f for p, q in zip(points, ends, strict=False) if (f := _edge((p[0], p[1]), (q[0], q[1]), p[2]))]


def _same(a: tuple[float, ...], b: tuple[float, ...]) -> bool:
    return math.dist(a, b) <= TOLERANCE


def _joined(a: Fact, b: Fact) -> Fact | None:
    """One line or arc in place of two that touch at an end and run on in the same direction."""
    if a.kind != b.kind:
        return None
    if a.kind == "line":
        ends = [(a.nums[0], a.nums[1]), (a.nums[2], a.nums[3])]
        others = [(b.nums[0], b.nums[1]), (b.nums[2], b.nums[3])]
        for i in range(2):
            for j in range(2):
                if _same(ends[i], others[j]):
                    p, m, q = ends[1 - i], ends[i], others[1 - j]
                    u, v = (m[0] - p[0], m[1] - p[1]), (q[0] - m[0], q[1] - m[1])
                    size = math.hypot(*u) * math.hypot(*v)
                    if size and u[0] * v[0] + u[1] * v[1] > 0 and abs(u[0] * v[1] - u[1] * v[0]) <= 1e-6 * size:
                        return line(*p, *q)
    if a.kind == "arc" and _same(a.nums[:2], b.nums[:2]) and abs(a.nums[2] - b.nums[2]) <= TOLERANCE:
        x, y, r = a.nums[:3]
        for one, two in ((a, b), (b, a)):
            if _same(one.nums[5:7], two.nums[3:5]):
                if _same(two.nums[5:7], one.nums[3:5]):
                    return circle(x, y, r)
                if _sweep(one) + _sweep(two) < 2 * math.pi:
                    return Fact("arc", (x, y, r, *one.nums[3:5], *two.nums[5:7]))
    return None


def _sweep(a: Fact) -> float:
    x, y, _, x1, y1, x2, y2 = a.nums
    return (math.atan2(y2 - y, x2 - x) - math.atan2(y1 - y, x1 - x)) % (2 * math.pi)


def merged(facts: list[Fact]) -> list[Fact]:
    out = list(facts)
    again = True
    while again:
        again = False
        for i in range(len(out)):
            for j in range(i + 1, len(out)):
                if f := _joined(out[i], out[j]):
                    out = [*out[:i], *out[i + 1 : j], *out[j + 1 :], f]
                    again = True
                    break
            if again:
                break
    return sorted(out, key=lambda f: (f.kind, f.nums, f.note))


def facts(entities: list[dict[str, Any]]) -> list[Fact]:
    """Read CADCraft objects. Anything we do not know is kept whole, so it can never pass unnoticed."""
    out: list[Fact] = []
    for e in entities:
        g = e["geometry"]
        if g["type"] == "line":
            out.append(line(g["a"]["x"], g["a"]["y"], g["b"]["x"], g["b"]["y"]))
        elif g["type"] == "circle":
            out.append(circle(g["center"]["x"], g["center"]["y"], g["radius"]))
        elif g["type"] == "arc":
            out.append(arc(g["center"]["x"], g["center"]["y"], g["radius"], g["start"], g["end"]))
        elif g["type"] == "lwPolyline":
            out += polyline([(v["p"]["x"], v["p"]["y"], v["bulge"]) for v in g["vertices"]], g["closed"])
        else:
            out.append(Fact("other", (), g["type"] + ":" + json.dumps(g, sort_keys=True)))
    return merged(out)


def error(a: Fact, b: Fact) -> float:
    """The largest difference between two facts in mm; infinite when they are different kinds of thing."""
    if a.kind != b.kind or a.note != b.note or len(a.nums) != len(b.nums):
        return math.inf
    off = max((abs(x - y) for x, y in zip(a.nums, b.nums, strict=True)), default=0.0)
    if a.kind == "line":  # a line has no direction
        off = min(off, max(abs(x - y) for x, y in zip(a.nums, (*b.nums[2:], *b.nums[:2]), strict=True)))
    return off


def progress(got: list[Fact], begin: list[Fact], want: list[Fact], tolerance: float = TOLERANCE) -> float:
    """Share of the work that is done: shapes to add that are there, and shapes to remove that are gone.

    The start scores 0 and the goal 1. Shapes that were right from the beginning earn nothing.
    """
    add, remove = _unmatched(want, begin, tolerance), _unmatched(begin, want, tolerance)
    kept = _unmatched(want, add, tolerance)
    spare = _unmatched(got, kept, tolerance)  # what the agent has beyond the shapes that should not change
    todo = len(_unmatched(add, spare, tolerance))
    left = len(remove) - len(_unmatched(remove, spare, tolerance))
    total = len(add) + len(remove)
    return round(1 - (todo + left) / total, 3) if total else 1.0


def _unmatched(these: list[Fact], those: list[Fact], tolerance: float) -> list[Fact]:
    """What is in the first list and not in the second, counting repeats."""
    left, out = list(those), []
    for f in these:
        best = min(left, key=lambda g: error(f, g), default=None)
        if best is not None and error(f, best) <= tolerance:
            left.remove(best)
        else:
            out.append(f)
    return out


def compare(
    got: list[Fact], want: list[Fact], tolerance: float = TOLERANCE, begin: list[Fact] | None = None
) -> dict[str, Any]:
    """Outcome (is it right?), progress (how much of it?) and accuracy (how far off are the misses?)."""
    missing, left = _unmatched(want, got, tolerance), _unmatched(got, want, tolerance)
    misses, spare = [], list(left)
    for f in missing:
        near = min(spare, key=lambda g: error(f, g), default=None)
        off = error(f, near) if near is not None else math.inf
        if near is not None and off < math.inf:
            spare.remove(near)
        misses.append({"want": f.to_json(), "nearest": near.to_json() if off < math.inf and near else None,
                       "off_by": round(off, 4) if off < math.inf else None})  # fmt: skip
    return {
        "passed": not missing and not left,
        "facts": f"{len(want) - len(missing)}/{len(want)}",
        "progress": progress(got, begin or [], want, tolerance),
        "unexpected": len(left),
        "misses": misses,
        "extra": [f.to_json() for f in left],
    }


def points_on(f: Fact, count: int = 41) -> list[tuple[float, float]]:
    """Points spread along a shape, leaving out its very ends."""
    ts = [(k + 0.5) / count for k in range(count)]
    if f.kind == "line":
        x1, y1, x2, y2 = f.nums
        return [(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t) for t in ts]
    if f.kind in ("circle", "arc"):
        x, y, r = f.nums[:3]
        first = math.atan2(f.nums[4] - y, f.nums[3] - x) if f.kind == "arc" else 0.0
        sweep = _sweep(f) if f.kind == "arc" else 2 * math.pi
        return [(x + r * math.cos(first + sweep * t), y + r * math.sin(first + sweep * t)) for t in ts]
    return []


def distance(f: Fact, x: float, y: float) -> float:
    """From a point to the nearest place on a shape."""
    if f.kind == "line":
        x1, y1, x2, y2 = f.nums
        size = (x2 - x1) ** 2 + (y2 - y1) ** 2
        t = max(0.0, min(1.0, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / size)) if size else 0.0
        return math.dist((x, y), (x1 + (x2 - x1) * t, y1 + (y2 - y1) * t))
    if f.kind == "circle":
        return abs(math.dist((x, y), f.nums[:2]) - f.nums[2])
    if f.kind == "arc":
        cx, cy, r, x1, y1, x2, y2 = f.nums
        start = math.atan2(y1 - cy, x1 - cx)
        if (math.atan2(y - cy, x - cx) - start) % (2 * math.pi) <= _sweep(f):
            return abs(math.dist((x, y), (cx, cy)) - r)
        return min(math.dist((x, y), (x1, y1)), math.dist((x, y), (x2, y2)))
    return math.inf

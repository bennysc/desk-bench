"""What a drawing looks like, whatever objects it was made from.

A rectangle drawn as one polyline, as four lines, or from another corner gives the same facts. Polylines are
split into lines and arcs, and pieces of one line are joined. Nothing else is forgiven: ink on top of ink stays
separate, so a duplicate still counts as something extra.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

TOLERANCE = 0.01  # mm. Typed values and object snaps are exact; a hand-placed click is not.


@dataclass(frozen=True)
class Fact:
    """kind and its numbers. line: x1 y1 x2 y2. circle: x y r. arc: x y r, then start and end point.

    text: x y height rotation, with the words as the note. dim: what it measures, then its four points.
    image: its corner, then its bottom and left edges as vectors, with the file name as the note.

    In 3D, where a plane or cylinder counts once per body however many faces it is cut into:
    solid: cube root of its volume, centre x y z. plane: normal, distance from 0,0,0. cylinder: axis, where the axis
    passes 0,0,0, radius. Both end with the square root of the area and the centre of the face. The roots make every
    number a length, so one tolerance fits all. face: any other surface, as the square root of its area and its centre.

    value: the row of a table, with its layer, field and value as the note. layer: how many shapes it has and how far
    they reach, with its name as the note.

    picture: the mean and the spread of each field of an output, from 0 to 255, with the output's name as the note.
    """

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
        """The same shape shifted. Not every number is a position, such as a radius or a text height."""
        fixed = {"circle": (2,), "arc": (2,), "text": (2, 3), "mtext": (2, 3), "dim": (0,), "image": (2, 3, 4, 5),
                 "solid": (0,), "face": (0,), "plane": range(5), "cylinder": range(8)}.get(self.kind, ())  # fmt: skip
        pos = [i for i in range(len(self.nums)) if i not in fixed]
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


def _off_line(p: tuple[float, ...], q: tuple[float, ...], m: tuple[float, ...]) -> float:
    """How far m is from the straight line through p and q."""
    return abs((q[0] - p[0]) * (m[1] - p[1]) - (q[1] - p[1]) * (m[0] - p[0])) / math.dist(p, q)


def _joined(a: Fact, b: Fact) -> list[Fact] | None:
    """Two pieces of one line or arc in their plainest form, or none if they already are.

    Pieces that touch become one. Pieces that overlap in part become the whole and the part covered twice. So the same
    ink always gives the same facts, in whatever pieces and order it was drawn, and ink on top of ink still counts.
    """
    if a.kind != b.kind:
        return None
    if a.kind == "line":
        a1, a2, b1, b2 = a.nums[:2], a.nums[2:], b.nums[:2], b.nums[2:]
        if max(a1[0], a2[0]) < min(b1[0], b2[0]) - TOLERANCE or max(b1[0], b2[0]) < min(a1[0], a2[0]) - TOLERANCE:
            return None
        ends = [a1, a2, b1, b2]
        p, q = max(((m, k) for m in ends for k in ends), key=lambda e: math.dist(*e))
        size = math.dist(p, q)
        if size <= TOLERANCE or any(_off_line(p, q, m) > TOLERANCE for m in ends):
            return None

        def along(m: tuple[float, ...]) -> float:
            return ((m[0] - p[0]) * (q[0] - p[0]) + (m[1] - p[1]) * (q[1] - p[1])) / size

        (a_low, a_high), (b_low, b_high) = sorted((a1, a2), key=along), sorted((b1, b2), key=along)
        low, high = max(a_low, b_low, key=along), min(a_high, b_high, key=along)
        shared = along(high) - along(low)
        if shared < -TOLERANCE:  # a gap between them
            return None
        whole = line(*min(a_low, b_low, key=along), *max(a_high, b_high, key=along))
        if shared <= TOLERANCE:
            return [whole]
        nested = (along(a_low) - along(b_low)) * (along(a_high) - along(b_high)) <= 0
        close = abs(along(a_low) - along(b_low)) <= TOLERANCE or abs(along(a_high) - along(b_high)) <= TOLERANCE
        return None if nested or close else [whole, line(*low, *high)]
    if a.kind == "arc" and _same(a.nums[:2], b.nums[:2]) and abs(a.nums[2] - b.nums[2]) <= TOLERANCE:
        x, y, r = a.nums[:3]
        for one, two in ((a, b), (b, a)):
            if _same(one.nums[5:7], two.nums[3:5]):
                if _same(two.nums[5:7], one.nums[3:5]):
                    return [circle(x, y, r)]
                if _sweep(one) + _sweep(two) < 2 * math.pi:
                    return [Fact("arc", (x, y, r, *one.nums[3:5], *two.nums[5:7]))]
    return None


def _sweep(a: Fact) -> float:
    x, y, _, x1, y1, x2, y2 = a.nums
    return (math.atan2(y2 - y, x2 - x) - math.atan2(y1 - y, x1 - x)) % (2 * math.pi)


def merged(facts: list[Fact]) -> list[Fact]:
    out: list[Fact] = []
    todo = sorted(facts, key=lambda f: (f.kind, f.nums, f.note), reverse=True)
    while todo:
        f = todo.pop()
        for i, g in enumerate(out if f.kind in ("line", "arc") else []):
            if (new := _joined(f, g)) is not None:
                del out[i]
                todo += new
                break
        else:
            out.append(f)
    return sorted(out, key=lambda f: (f.kind, f.nums, f.note))


def facts(entities: list[dict[str, Any]]) -> list[Fact]:
    """Read the app's objects. Anything we do not know is kept whole, so it can never pass unnoticed."""
    out: list[Fact] = []
    sizes = {e["at"] for e in entities if "at" in e}
    if sizes:  # the same part rebuilt at other sizes, see resizing.py
        out = facts([e for e in entities if "at" not in e])
        for size in sorted(sizes):
            there = facts([{k: v for k, v in e.items() if k != "at"} for e in entities if e.get("at") == size])
            out += [replace(f, note=f"{f.note} at {size}".strip()) for f in there]
        return out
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
        elif g["type"] in ("text", "mText"):
            words = g["value"] if g["type"] == "text" else g["contents"]
            nums = (g["insert"]["x"], g["insert"]["y"], g["height"], g["rotation"])
            out.append(Fact(g["type"].lower(), nums, words))
        elif g["type"] == "dimension":
            kind, more = next(iter(g["kind"].items())) if isinstance(g["kind"], dict) else (g["kind"], None)
            turn = f" {more['rotation'] % 180:g}" if isinstance(more, dict) and "rotation" in more else ""
            spots = [g[k][axis] for k in ("p13", "p14", "defpt", "p15") for axis in "xy"]
            out.append(Fact("dim", (g["measurement"], *spots), f"{kind}{turn}:{g['text']}"))
        elif g["type"] == "image":
            u, v, size = g["u"], g["v"], g["size"]
            edges = (u["x"] * size["x"], u["y"] * size["x"], v["x"] * size["y"], v["y"] * size["y"])
            out.append(Fact("image", (g["insert"]["x"], g["insert"]["y"], *edges), g["path"].rsplit("/", 1)[-1]))
        elif g["type"] == "solid":
            out.append(Fact("solid", (math.cbrt(g["volume"]), *g["mid"])))
        elif g["type"].startswith("other "):  # a cone or a fillet: its size, its middle and its kind say enough
            out.append(Fact("face", (math.sqrt(g["area"]), *g["mid"]), g["type"][6:]))
        elif g["type"] == "value":
            out.append(Fact("value", (g["row"],), g["value"]))
        elif g["type"] == "layer":
            out.append(Fact("layer", tuple(g["nums"]), e["handle"]))
        elif g["type"] == "picture":
            out.append(Fact("picture", tuple(g["fields"]), e["handle"]))
        elif g["type"] in ("plane", "cylinder"):
            out.append(Fact(g["type"], (*g["shape"], math.sqrt(g["area"]), *g["mid"])))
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
    # Most shapes are exactly the same in both lists. Taking those out first keeps drawings of hundreds of shapes fast.
    same = Counter(those) & Counter(these)
    rest, left, spare = [], [], dict(same)
    for f in these:
        if spare.get(f):
            spare[f] -= 1
        else:
            rest.append(f)
    for g in those:
        if same.get(g):
            same[g] -= 1
        else:
            left.append(g)
    out = []
    for f in rest:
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
    if f.kind in ("text", "mtext", "dim", "image"):
        return [p for part in _outline(f) for p in points_on(part, 5)]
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
    if f.kind in ("text", "mtext"):
        x0, y0, size, turn = f.nums
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        across, up = (x - x0) * c + (y - y0) * s, -(x - x0) * s + (y - y0) * c
        wide, low, high = _box(f)
        return math.hypot(max(0.0, -across, across - wide), max(0.0, low - up, up - high))
    if f.kind == "image":  # only its frame can be clicked
        return min(distance(part, x, y) for part in _outline(f))
    if f.kind == "dim":  # its number sits next to the middle of its line, in letters about 2.5 mm high
        return max(0.0, min(distance(part, x, y) for part in _outline(f)) - 5)
    return math.inf


def _box(f: Fact) -> tuple[float, float, float]:
    """About how wide a text is, and how far it reaches below and above its own corner."""
    size, rows = f.nums[2], f.note.replace("\\P", "\n").split("\n")
    wide, tall = max(len(r) for r in rows) * size * 0.95, len(rows) * size * 1.67
    return (wide, -tall, 0.0) if f.kind == "mtext" else (wide, -0.3 * size, size)


def _outline(f: Fact) -> list[Fact]:
    """Roughly the room a label takes up, as lines."""
    if f.kind == "dim":
        _, ax, ay, bx, by, x, y, cx, cy = f.nums
        kind = f.note.split(":")[0]
        if not kind.startswith(("linear", "aligned")):
            return [line(cx, cy, x, y)]
        turn = math.radians(float(kind.split()[1])) if " " in kind else math.atan2(by - ay, bx - ax)
        c, s = math.cos(turn), math.sin(turn)
        ends = [(x + t * c, y + t * s) for t in ((ax - x) * c + (ay - y) * s, (bx - x) * c + (by - y) * s)]
        return [line(ax, ay, *ends[0]), line(*ends[0], *ends[1]), line(*ends[1], bx, by)]
    if f.kind == "image":
        x, y, ux, uy, vx, vy = f.nums
        p = [(x, y), (x + ux, y + uy), (x + ux + vx, y + uy + vy), (x + vx, y + vy)]
        return [line(*a, *b) for a, b in zip(p, [*p[1:], p[0]], strict=True)]
    x, y, _, turn = f.nums
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    wide, low, high = _box(f)
    p = [(x + a * c - b * s, y + a * s + b * c) for a, b in ((0, low), (wide, low), (wide, high), (0, high))]
    return [line(*a, *b) for a, b in zip(p, [*p[1:], p[0]], strict=True)]

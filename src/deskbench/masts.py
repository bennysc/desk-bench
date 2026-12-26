"""QGIS template: choose sites for radio masts on a contour map, so that every village has a clear line of sight."""

from __future__ import annotations

import json
import math
from itertools import combinations
from random import Random
from typing import Any

from .sheets import feature, place
from .task import Step, Task

WIDE, HIGH = 6000, 4500  # metres
EVERY = 20  # metres between two contours
CELL = 50  # metres between the points where the height is worked out
TALL = 30  # a mast, and a receiver
CLEAR, BLOCKED = 15, 20  # how far a line of sight stays above the ground, or runs into it
SITES, VILLAGES, BUILD = 8, 11, 3
Point = tuple[float, float]
Hill = tuple[float, float, float, float, float, float]  # middle, height, length, width, direction


class Land:
    def __init__(self, hills: list[Hill], base: float = 100, tilt: float = 0.012) -> None:
        self.hills, self.base, self.tilt = hills, base, tilt
        self.grid = [[self.exact(i * CELL, j * CELL) for j in range(HIGH // CELL + 2)] for i in range(WIDE // CELL + 2)]

    def height(self, x: float, y: float) -> float:
        i, j = int(x // CELL), int(y // CELL)
        u, v, g = x / CELL - i, y / CELL - j, self.grid
        return (1 - v) * ((1 - u) * g[i][j] + u * g[i + 1][j]) + v * ((1 - u) * g[i][j + 1] + u * g[i + 1][j + 1])

    def exact(self, x: float, y: float) -> float:
        total = self.base + self.tilt * x
        for a, b, tall, long, wide, way in self.hills:
            u, v = (x - a) * math.cos(way) + (y - b) * math.sin(way), (y - b) * math.cos(way) - (x - a) * math.sin(way)
            total += tall * math.exp(-((u / long) ** 2) - (v / wide) ** 2)
        return total

    def room(self, a: Point, b: Point) -> float:
        """The least height of the line between two masts above the ground. Below zero it runs into a hill."""
        n = max(2, int(math.dist(a, b) / 25))
        start, end = self.height(*a) + TALL, self.height(*b) + TALL
        return min(
            start + (end - start) * k / n - self.height(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
            for k in range(n + 1)
        )


def hilly(rng: Random) -> Land:
    return Land([
        (rng.uniform(0, WIDE), rng.uniform(0, HIGH), rng.uniform(90, 240), rng.uniform(500, 1300), rng.uniform(220, 480), rng.uniform(0, math.pi))
        for _ in range(15)
    ])  # fmt: skip


def thin(line: list[Point], off: float = 3) -> list[Point]:
    """Without the points that lie on a straight line between others, give or take `off` metres."""
    a, b = line[0], line[-1]
    long = math.dist(a, b)
    away = [
        abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / long if long else math.dist(a, p)
        for p in line[1:-1]
    ]
    if not away or max(away) <= off:
        return [a, b]
    k = away.index(max(away)) + 1
    return thin(line[: k + 1], off)[:-1] + thin(line[k:], off)


def contours(land: Land) -> list[tuple[int, list[Point]]]:
    """Lines of equal height, found square by square and joined up."""
    nx, ny, step = WIDE // CELL, HIGH // CELL, CELL
    z = [row[: ny + 1] for row in land.grid[: nx + 1]]
    out: list[tuple[int, list[Point]]] = []
    for level in range(EVERY * (int(min(map(min, z))) // EVERY + 1), int(max(map(max, z))) + 1, EVERY):
        ends: dict[tuple[int, int, int], list[tuple[int, int, int]]] = {}
        at: dict[tuple[int, int, int], Point] = {}

        def cross(
            i: int, j: int, way: int, level: int = level, at: dict[tuple[int, int, int], Point] = at
        ) -> tuple[int, int, int] | None:
            a, b = z[i][j], z[i + 1][j] if way == 0 else z[i][j + 1]
            if (a > level) == (b > level):
                return None
            t = (level - a) / (b - a)
            at[i, j, way] = ((i + t) * step, j * step) if way == 0 else (i * step, (j + t) * step)
            return i, j, way

        for i in range(nx):
            for j in range(ny):
                # Going round the square, so that at a saddle the first two and the last two belong together.
                found = [c for c in (cross(i, j, 0), cross(i + 1, j, 1), cross(i, j + 1, 0), cross(i, j, 1)) if c]
                for a, b in zip(found[::2], found[1::2], strict=True):
                    ends.setdefault(a, []).append(b)
                    ends.setdefault(b, []).append(a)
        left = set(ends)
        for first in sorted(ends, key=lambda c: (len(ends[c]), c)):  # open lines from an end, then the rings
            if first not in left:
                continue
            line, here = [first], first
            left.discard(first)
            while more := [c for c in ends[here] if c in left]:
                here = more[0]
                left.discard(here)
                line.append(here)
            if len(ends[first]) == 2 and first in ends[here] and len(line) > 2:
                line.append(first)
            if len(line) > 3:
                out.append((level, thin([at[c] for c in line])))
    return out


def spread(rng: Random, n: int, apart: float, taken: list[Point]) -> list[Point]:
    out: list[Point] = []
    for _ in range(4000):
        p = (rng.uniform(250, WIDE - 250), rng.uniform(250, HIGH - 250))
        if all(math.dist(p, q) > apart for q in [*taken, *out]):
            out.append(p)
            if len(out) == n:
                break
    return out


def plan(rng: Random) -> tuple[Land, list[Point], list[Point], list[list[bool]], tuple[int, ...]]:
    """Land, sites and villages where one choice of sites reaches everybody, and none of the lines is a close call."""
    while True:
        land = hilly(rng)
        sites = spread(rng, SITES, 700, [])
        sees: list[list[bool]] = []
        villages: list[Point] = []
        for p in spread(rng, 100, 260, sites):
            seen: list[bool] = []
            for site in sites:
                room = land.room(site, p)
                if -BLOCKED < room < CLEAR:
                    break
                seen.append(room > 0)
            if len(seen) == SITES and 2 <= sum(seen) <= 5:
                villages.append(p)
                sees.append(seen)
        choices = list(combinations(range(SITES), BUILD))
        for best in rng.sample(choices[1:], len(choices) - 1):  # not A, B and C, which anyone would guess first
            reached = [v for v, seen in enumerate(sees) if any(seen[s] for s in best)]
            if len(reached) < VILLAGES:
                continue
            lost = {v: {c for c in choices if not any(sees[v][s] for s in c)} for v in reached}
            for _ in range(20):
                pick: list[int] = []
                out: list[tuple[int, ...]] = []  # each choice once for every village that it leaves out
                while len(pick) < VILLAGES:
                    some = rng.sample([v for v in reached if v not in pick], min(12, len(reached) - len(pick)))
                    pick.append(max(some, key=lambda v: len(lost[v] - set(out))))
                    out += lost[pick[-1]]
                # Many other choices leave out just one village, so every line of sight counts.
                if len(set(out)) == len(choices) - 1 and sum(out.count(c) == 1 for c in choices) >= 6:
                    pick.sort()
                    return land, sites, [villages[v] for v in pick], [sees[v] for v in pick], best


def show(layers: dict[str, list[dict[str, Any]]], marks: list[tuple[str, str, str]]) -> list[Step]:
    """Draws the contours, and points with a field written beside them, each in a colour."""
    start: list[Step] = []
    for name, made in layers.items():
        text = json.dumps({"type": "FeatureCollection", "features": made})
        start.append({"cmd": "layer.addDataText", "fileName": f"{name}.geojson", "name": name, "text": text})
    looks = [("Contours", "height", 7, "#8A5A2B"), *((name, field, 13, color) for name, field, color in marks)]
    for layer, field, size, color in looks:
        start += [
            {"cmd": "layer.lineStrokes", "layer": layer, "strokes": [{"color": "#C08A55", "width": 1}]}
            if layer == "Contours"
            else {"cmd": "layer.color", "layer": layer, "color": color + "FF"},
            {"cmd": "labels.enable", "layer": layer, "on": True},
            {"cmd": "labels.field", "layer": layer, "field": field},
            {"cmd": "labels.style", "layer": layer, "size": size, "color": color, "bold": layer != "Contours"},
        ]
    return start


def masts(rng: Random, i: int) -> Task:
    """Ability: picture the ground between two points from its contours, for many pairs, and combine what you see."""
    land, sites, villages, sees, best = plan(rng)
    letters = [chr(65 + k) for k in range(SITES)]
    values = [next(letters[s] for s in best if seen[s]) for seen in sees]
    layers: dict[str, list[dict[str, Any]]] = {
        "Contours": [feature("LineString", [place(*p) for p in line], height=level) for level, line in contours(land)],
        "Villages": [feature("Point", place(*p), village=k + 1, mast="") for k, p in enumerate(villages)],
        "Mast sites": [feature("Point", place(*p), site=n) for p, n in zip(sites, letters, strict=True)],
    }
    start = show(layers, [("Villages", "village", "#1A4FB0"), ("Mast sites", "site", "#B00000")])
    return Task(
        id=f"masts-{i}", template="masts", kind="long", app="qgis", mode="controls", max_steps=150,
        prompt=(
            f"The map shows hills by their contours, with a line for every {EVERY} m of height. {len(villages)} villages (blue numbers) "
            f"are to get radio internet, and there is money for {BUILD} of the {SITES} possible mast sites (red letters). A mast and a "
            f"village can only talk if nothing is in the way: the straight line from the top of the mast, {TALL} m above the "
            f"ground, to the top of the village's receiver, also {TALL} m above the ground, must not run into a hill. There are no "
            f"close calls. Only one choice of {BUILD} sites reaches every village. In the layer Villages, fill in the field mast "
            f"for every village with the letter of the chosen site that reaches it. If more than one of the {BUILD} does, take the "
            "first in the alphabet. Change nothing else."
        ),
        view="", start=start,
        steps=[{"cmd": "fill", "layer": "Villages", "field": "mast", "column": 1, "row": 0, "values": values}],
    )  # fmt: skip


PUBLIC = {"masts": masts}

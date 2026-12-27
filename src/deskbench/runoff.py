"""RustGIS template: find the lake that the rain on each farm runs down to."""

from __future__ import annotations

import heapq
import math
from itertools import groupby, islice
from random import Random

from .masts import CELL, EVERY, HIGH, WIDE, Land, Point, contours, show, spread
from .sheets import feature, place
from .task import Step, Task

FARMS = 14


def valleys(rng: Random) -> Land:
    """Hills and hollows of about the same size."""
    return Land([
        (rng.uniform(0, WIDE), rng.uniform(0, HIGH), rng.choice((-1, 1)) * rng.uniform(70, 190), rng.uniform(500, 1200), rng.uniform(250, 550), rng.uniform(0, math.pi))
        for _ in range(26)
    ], base=400, tilt=0)  # fmt: skip


def lows(land: Land) -> list[Point]:
    """The points of the grid that lie lower than all around them, away from the edge of the map."""
    g = land.grid
    return [
        (i * CELL, j * CELL)
        for i in range(1, WIDE // CELL)
        for j in range(1, HIGH // CELL)
        if all(g[i][j] < g[i + a][j + b] for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b)
    ]


def depth(land: Land, low: Point) -> float:
    """How far the water would have to rise here before it runs off the map or into a deeper hollow."""
    g = land.grid
    i, j = int(low[0] // CELL), int(low[1] // CELL)
    bottom = highest = g[i][j]
    seen, edge = {(i, j)}, [(bottom, i, j)]
    while edge:
        h, i, j = heapq.heappop(edge)
        highest = max(highest, h)
        if h < bottom or i in (0, WIDE // CELL) or j in (0, HIGH // CELL):
            break
        for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if (a, b) not in seen:
                seen.add((a, b))
                heapq.heappush(edge, (g[a][b], a, b))
    return highest - bottom


def down(land: Land, p: Point, step: float = 20) -> Point | None:
    """Where water from here comes to rest, or None if it leaves the map."""
    x, y = p
    for _ in range(1500):
        dx = land.exact(x + 5, y) - land.exact(x - 5, y)
        dy = land.exact(x, y + 5) - land.exact(x, y - 5)
        steep = math.hypot(dx, dy)
        if steep < 0.02:
            break
        x, y = x - step * dx / steep, y - step * dy / steep
        if not (0 < x < WIDE and 0 < y < HIGH):
            return None
        if land.exact(x, y) > land.exact(x + step * dx / steep, y + step * dy / steep):  # stepped over the lowest point
            break
    return x, y


def ends(land: Land, p: Point, lakes: list[Point]) -> int | None:
    rest = down(land, p)
    near = [k for k, lake in enumerate(lakes) if rest and math.dist(rest, lake) < 120]
    return near[0] if near else None


def readable(land: Land, p: Point, lake: Point, flat: float = 400) -> bool:
    """Whether the map shows the whole way down. Where the water runs further than `flat` without crossing a contour, it
    follows a nearly level floor, and nobody can see from the lines where to. The lake's own last contour is no doubt."""
    (x, y), step, levels = p, 20, list[int]()
    while math.dist((x, y), lake) >= 120:
        levels.append(int(land.exact(x, y) // EVERY))
        dx = land.exact(x + 5, y) - land.exact(x - 5, y)
        dy = land.exact(x, y + 5) - land.exact(x, y - 5)
        steep = math.hypot(dx, dy)
        if steep < 0.02 or len(levels) > 1500:
            return False
        x, y = x - step * dx / steep, y - step * dy / steep
    last = int(land.exact(x, y) // EVERY)
    stretches = [(level, step * (len(list(same)) - 1)) for level, same in groupby(levels)]
    return all(long <= flat for level, long in stretches if level != last)


def plan(rng: Random) -> tuple[Land, list[Point], list[Point], list[int]]:
    while True:
        land = valleys(rng)
        # Every lake has a contour all the way round it, so the map shows that the water stays. There may be smaller
        # hollows without a lake, but then no farm's water ends there.
        lakes = [p for p in lows(land) if depth(land, p) >= EVERY + 5]
        if not 5 <= len(lakes) <= 8 or any(math.dist(a, b) < 500 for a in lakes for b in lakes if a != b):
            continue
        farms: list[Point] = []
        goes: list[int] = []
        for p in spread(rng, 45, 350, lakes):
            around = [(p[0] + 130 * math.cos(a), p[1] + 130 * math.sin(a)) for a in (k * math.pi / 3 for k in range(6))]
            lake = ends(land, p, lakes)
            # Not near a divide: from anywhere around the farm the water ends up in the same lake.
            if lake is not None and all(ends(land, q, lakes) == lake for q in around):
                farms.append(p)
                goes.append(lake)
        far = [
            k for k, p in enumerate(farms) if goes[k] != min(range(len(lakes)), key=lambda n: math.dist(p, lakes[n]))
        ]
        rest = [k for k in range(len(farms)) if k not in far]
        if len(far) < 7 or len(farms) < FARMS:
            continue
        # Only as many as needed are looked at. A farm whose way cannot be read makes room for the next one.
        clear = (k for k in far if readable(land, farms[k], lakes[goes[k]]))
        pick = list(islice(clear, 9))
        pick += islice((k for k in rest if readable(land, farms[k], lakes[goes[k]])), FARMS - len(pick))
        pick.sort()
        if len({goes[k] for k in pick}) >= 4 and len(pick) == FARMS:
            return land, lakes, [farms[k] for k in pick], [goes[k] for k in pick]


def runoff(rng: Random, i: int) -> Task:
    """Ability: see which way the ground falls, all the way down, from contours alone."""
    land, lakes, farms, goes = plan(rng)
    letters = [chr(65 + k) for k in range(len(lakes))]
    layers = {
        "Contours": [feature("LineString", [place(*p) for p in line], height=level) for level, line in contours(land)],
        "Lakes": [feature("Point", place(*p), lake=n) for p, n in zip(lakes, letters, strict=True)],
        "Farms": [feature("Point", place(*p), farm=k + 1, lake="") for k, p in enumerate(farms)],
    }
    low, high = place(0, 0), place(WIDE, HIGH)
    start: list[Step] = [
        {"cmd": "map.basemap", "name": "blank"},
        *show(layers, [("Lakes", "lake", "#1A4FB0"), ("Farms", "farm", "#B00000")]),
        {"cmd": "map.goToXY", "lon": (low[0] + high[0]) / 2, "lat": (low[1] + high[1]) / 2},
        {"cmd": "map.setScale", "scale": 26000},
    ]
    return Task(
        id=f"runoff-{i}", template="runoff", kind="long", app="rustgis", mode="standard", max_steps=110,
        prompt=(
            f"The map shows hills and hollows by their contours, with a line for every {EVERY} m of height. The lakes (blue letters) "
            f"lie at the bottom of the hollows, and no water leaves them. {len(farms)} farms (red numbers) spread fertiliser. To know "
            "which lake each of them pollutes, follow the rain: from the farm it always runs straight down the steepest slope, "
            "until it reaches a lake. No farm lies close to the line where the answer changes. In the layer Farms, fill in the "
            "field lake for every farm with the letter of its lake. Change nothing else."
        ),
        view="", start=start,
        steps=[{"cmd": "fill", "layer": "Farms", "field": "lake", "column": 1, "row": 0, "values": [letters[k] for k in goes]}],
    )  # fmt: skip


PUBLIC = {"runoff": runoff}

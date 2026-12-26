"""RustGIS template: put the index of a set of map sheets back together from what crosses their borders."""

from __future__ import annotations

import json
import math
from itertools import product
from random import Random
from typing import Any

from .task import Step, Task

# What crosses a border at its three quarter points, seen from inside the sheet and going round it to the left:
# 0 nothing, 1 a road, 2 a stream.
Border = tuple[int, ...]
Sheet = tuple[Border, ...]  # right, top, left, bottom
PATTERNS = [p for p in product(range(3), repeat=3) if 0 < sum(map(bool, p)) < 3]
WIDE, HIGH = 5, 4
ENOUGH = 8_000  # sheets our own search has to try before it is sure
METRES, GAP, CELL = 1000, 160, 700


def turned(sheet: Sheet, times: int) -> Sheet:
    """Turned to the left: what was on the right is then at the top."""
    k = times % 4
    return sheet[-k:] + sheet[:-k] if k else sheet


def orders(
    sheets: list[Sheet], wide: int, high: int, limit: int = 2, most: int = 300_000
) -> tuple[list[list[int]], int]:
    """The orders, row by row, in which everything goes on across the borders, up to `limit`, and how many sheets were
    tried. The first sheet lies in the top left corner the right way up. Any other can be turned."""
    ways = [list({turned(s, q) for q in range(4)}) for s in sheets]
    laid: list[tuple[int, Sheet]] = []
    found: list[list[int]] = []
    tried = 0

    def go() -> None:
        nonlocal tried
        tried += 1
        if tried > most:
            raise OverflowError("too many ways to try")
        at = len(laid)
        if at == wide * high:
            found.append([k for k, _ in laid])
            return
        for k in [0] if at == 0 else range(1, len(sheets)):
            if any(k == other for other, _ in laid):
                continue
            for s in ways[k] if at else [sheets[0]]:
                if at % wide and s[2] != laid[-1][1][0][::-1]:
                    continue
                if at >= wide and s[1] != laid[at - wide][1][3][::-1]:
                    continue
                laid.append((k, s))
                go()
                laid.pop()
                if len(found) >= limit:
                    return

    go()
    return found, tried


def cut_up(rng: Random) -> tuple[list[Sheet], list[int]]:
    """Sheets in a random order and turn, and the only order that puts them together."""
    while True:
        few = rng.sample(PATTERNS, 6)  # with few patterns, many sheets fit beside each other
        beside = {(r, c): rng.choice(few) for r in range(HIGH) for c in range(WIDE + 1)}
        below = {(r, c): rng.choice(few) for r in range(HIGH + 1) for c in range(WIDE)}
        whole = [
            (beside[r, c + 1], below[r, c][::-1], beside[r, c][::-1], below[r + 1, c])
            for r in range(HIGH)
            for c in range(WIDE)
        ]
        if len({min(turned(s, q) for q in range(4)) for s in whole}) < len(whole):
            continue
        order = [0, *rng.sample(range(1, len(whole)), len(whole) - 1)]
        sheets = [turned(whole[k], rng.randrange(4) if k else 0) for k in order]
        try:
            found, tried = orders(sheets, WIDE, HIGH)
        except OverflowError:
            continue
        if len(found) == 1 and tried >= ENOUGH:
            return sheets, found[0]


def place(x: float, y: float) -> list[float]:
    """Metres on the web map as degrees, somewhere in open country."""
    k = math.pi * 6378137.0
    x, y = x - 11_300_000, y + 4_870_000
    return [round(x / k * 180, 8), round(math.degrees(2 * math.atan(math.exp(y / k * math.pi)) - math.pi / 2), 8)]


def feature(kind: str, points: list[list[float]], **values: Any) -> dict[str, Any]:
    shape: Any = [points] if kind == "Polygon" else points
    return {"type": "Feature", "properties": values, "geometry": {"type": kind, "coordinates": shape}}


def square(x: float, y: float, size: float) -> list[list[float]]:
    return [place(*p) for p in ((x, y), (x + size, y), (x + size, y + size), (x, y + size), (x, y))]


def lines(rng: Random, sheet: Sheet, what: int, x: float, y: float) -> list[dict[str, Any]]:
    """The roads or the streams of one sheet: from the border they bend towards a place near the middle, and meet."""
    hub, out = (rng.uniform(0.38, 0.62), rng.uniform(0.38, 0.62)), []
    # Where each border starts, going round to the left, and which way it goes. The top of the sheet is at 1.
    sides = [((1, 0), (0, 1)), ((1, 1), (-1, 0)), ((0, 1), (0, -1)), ((0, 0), (1, 0))]
    for ((ax, ay), (dx, dy)), border in zip(sides, sheet, strict=True):
        for k, there in enumerate(border):
            if there == what:
                a = (ax + dx * (k + 1) / 4, ay + dy * (k + 1) / 4)
                b = (a[0] - dy / 4, a[1] + dx / 4)  # straight in from the border
                bend = [[(1 - t) ** 2 * p + 2 * t * (1 - t) * q + t * t * h for p, q, h in zip(a, b, hub, strict=True)] for t in (i / 12 for i in range(13))]  # fmt: skip
                out.append(feature("LineString", [place(x + METRES * u, y + METRES * w) for u, w in bend]))
    return out


def index(rng: Random, i: int) -> Task:
    """Ability: find how pictures go together by what runs across their edges, when any of them may be turned."""
    sheets, order = cut_up(rng)
    letters = [chr(65 + k) for k in range(len(sheets))]
    step = METRES + GAP
    at = [((k % WIDE) * step, -(k // WIDE) * step) for k in range(len(sheets))]
    x0, y0 = WIDE * step + 300, -(HIGH * step - GAP - HIGH * CELL) / 2 + METRES - CELL
    cells = [
        feature("Polygon", square(x0 + c * CELL, y0 - r * CELL, CELL), row=r + 1, column=c + 1, sheet="A" if r == c == 0 else "")
        for r in range(HIGH)
        for c in range(WIDE)
    ]  # fmt: skip
    layers = {
        "Sheet index": cells,
        "Sheets": [feature("Polygon", square(*p, METRES), sheet=n) for p, n in zip(at, letters, strict=True)],
        "Streams": [f for p, s in zip(at, sheets, strict=True) for f in lines(rng, s, 2, *p)],
        "Roads": [f for p, s in zip(at, sheets, strict=True) for f in lines(rng, s, 1, *p)],
    }
    start: list[Step] = [{"cmd": "map.basemap", "name": "blank"}]
    for name, made in layers.items():
        text = json.dumps({"type": "FeatureCollection", "features": made})
        start.append({"cmd": "layer.addDataText", "fileName": f"{name}.geojson", "name": name, "text": text})
    low, high = place(x0 + WIDE * CELL, -HIGH * step), place(0, METRES)
    start += [
        {"cmd": "layer.color", "layer": "Sheets", "color": "#FBF8EEFF"},
        {"cmd": "layer.outline", "layer": "Sheets", "color": "#888888", "width": 1},
        {"cmd": "layer.color", "layer": "Sheet index", "color": "#FFFFFFFF"},
        {"cmd": "layer.outline", "layer": "Sheet index", "color": "#000000", "width": 1.5},
        {"cmd": "layer.lineStrokes", "layer": "Streams", "strokes": [{"color": "#2A7DE1", "width": 4}]},
        {"cmd": "layer.lineStrokes", "layer": "Roads", "strokes": [{"color": "#222222", "width": 2.5}]},
        {"cmd": "labels.enable", "layer": "Sheets", "on": True},
        {"cmd": "labels.field", "layer": "Sheets", "field": "sheet"},
        {"cmd": "labels.style", "layer": "Sheets", "size": 15, "color": "#B00000", "bold": True},
        {"cmd": "labels.enable", "layer": "Sheet index", "on": True},
        {"cmd": "labels.field", "layer": "Sheet index", "field": "sheet"},
        {"cmd": "labels.style", "layer": "Sheet index", "size": 15, "color": "#B00000", "bold": True},
        {"cmd": "map.goToXY", "lon": (low[0] + high[0]) / 2, "lat": (low[1] + high[1]) / 2},
        {"cmd": "map.setScale", "scale": 34000},
    ]
    values = [letters[k] for k in order[1:]]
    return Task(
        id=f"index-{i}", template="index", kind="long", app="rustgis", mode="standard", max_steps=110,
        prompt=(
            f"On the left are {len(sheets)} scanned map sheets, A to {letters[-1]}. Together they make one map of {HIGH} rows "
            f"with {WIDE} sheets each, but nobody kept the index, and many sheets went through the scanner turned by 90, 180 "
            "or 270 degrees. Roads are black and streams are blue. In the finished map every road and stream that reaches "
            "the edge of a sheet goes on in the next sheet at the same point, and at the outside of the map they just stop. "
            "Sheet A is the right way up and belongs in the top left corner. Only one arrangement works. Fill in the layer "
            "Sheet index, which is drawn on the right: give each cell the letter of the sheet that belongs there, in the "
            "field called sheet. Change nothing else."
        ),
        view="", start=start,
        steps=[{"cmd": "fill", "layer": "Sheet index", "field": "sheet", "column": 2, "row": 1, "values": values}],
    )  # fmt: skip


PUBLIC = {"index": index}

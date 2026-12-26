"""QGIS template: split an estate into lots that all have the same shape, which nobody tells you."""

from __future__ import annotations

import json
from random import Random

from .sheets import feature, place, square
from .task import Step, Task

Cell = tuple[int, int]
Shape = tuple[Cell, ...]
BESIDE = ((1, 0), (-1, 0), (0, 1), (0, -1))


def beside(cell: Cell) -> list[Cell]:
    return [(cell[0] + a, cell[1] + b) for a, b in BESIDE]


def corner(cells: set[Cell]) -> Shape:
    a, b = min(x for x, _ in cells), min(y for _, y in cells)
    return tuple(sorted((x - a, y - b) for x, y in cells))


def forms(shape: Shape) -> list[Shape]:
    """The shape turned and flipped, each way once."""
    out, c = set(), set(shape)
    for _ in range(4):
        c = {(y, -x) for x, y in c}
        out |= {corner(c), corner({(-x, y) for x, y in c})}
    return sorted(out)


def blob(rng: Random, n: int) -> Shape:
    cells = [(0, 0)]
    while len(cells) < n:
        (x, y), (a, b) = rng.choice(cells), rng.choice(BESIDE)
        if (x + a, y + b) not in cells:
            cells.append((x + a, y + b))
    return corner(set(cells))


def grow(rng: Random, n: int, k: int) -> list[set[Cell]]:
    """Lots of one shape laid against each other, close together."""
    shapes = forms(blob(rng, n))
    lots = [set(shapes[0])]
    full = set(shapes[0])
    while len(lots) < k:
        ways = []
        for px, py in sorted({(x + a, y + b) for x, y in full for a, b in BESIDE} - full):
            for s in shapes:
                for qx, qy in s:
                    lot = {(x - qx + px, y - qy + py) for x, y in s}
                    if not lot & full:
                        touch = sum((x + a, y + b) in full for x, y in lot for a, b in BESIDE)
                        ways.append((-touch, rng.random(), lot))
        lot = rng.choice(sorted(ways, key=lambda w: w[:2])[:4])[2]
        lots.append(lot)
        full |= lot
    a, b = min(x for x, _ in full), min(y for _, y in full)
    return [{(x - a, y - b) for x, y in lot} for lot in lots]


class Land:
    """The fields as bits of one number, which makes the search fast."""

    def __init__(self, full: set[Cell], houses: list[Cell]) -> None:
        self.cells = sorted(full)
        self.order = {c: i for i, c in enumerate(self.cells)}
        self.near = [sum(1 << self.order[c] for c in beside(cell) if c in full) for cell in self.cells]
        self.house = sum(1 << self.order[h] for h in houses)

    def shapes(self, first: int, n: int) -> set[Shape]:
        """Every shape that a lot with this field could have: n connected fields with one house. Each set is made once."""
        out: set[Shape] = set()

        def extend(lot: int, size: int, edge: int, gone: int) -> None:
            if size == n:
                if lot & self.house:
                    out.add(forms(corner({c for i, c in enumerate(self.cells) if lot >> i & 1}))[0])
                return
            while edge:
                bit = edge & -edge
                edge ^= bit
                gone |= bit
                if not (bit & self.house and lot & self.house):
                    extend(lot | bit, size + 1, edge | (self.near[bit.bit_length() - 1] & ~lot & ~gone), gone)

        extend(1 << first, 1, self.near[first], 1 << first)
        return out

    def giveaway(self, n: int) -> int:
        """How many shapes are possible at the field that says most about them. Few means that it is a good place to start."""
        outer = [i for i, near in enumerate(self.near) if near.bit_count() <= 2]
        return min(len(self.shapes(i, n)) for i in outer)


def splits(
    full: set[Cell], houses: list[Cell], n: int, limit: int = 2, most: int = 200_000
) -> tuple[set[frozenset[int]], int]:
    """Every way to split it into lots of n fields and one house that all have one shape, whatever that shape is, up to
    `limit`, and how many lots were tried."""
    land = Land(full, houses)
    cells, order, house = land.cells, land.order, land.house
    everything = (1 << len(cells)) - 1
    wide, high = max(x for x, _ in full) + 1, max(y for _, y in full) + 1
    shapes = land.shapes(0, n)
    found: set[frozenset[int]] = set()
    tried = 0

    for shape in sorted(shapes):
        starting: list[list[int]] = [[] for _ in cells]  # lots by their first field
        for form in forms(shape):
            for dx in range(wide):
                for dy in range(high):
                    lot = 0
                    for x, y in form:
                        i = order.get((x + dx, y + dy))
                        if i is None:
                            break
                        lot |= 1 << i
                    else:
                        if (lot & house).bit_count() == 1:
                            starting[(lot & -lot).bit_length() - 1].append(lot)

        def cover(left: int, lots: tuple[int, ...], starting: list[list[int]] = starting) -> None:
            nonlocal tried
            if not left:
                found.add(frozenset(lots))
                return
            for lot in starting[(left & -left).bit_length() - 1]:
                if lot & ~left == 0:
                    tried += 1
                    if tried > most:
                        raise OverflowError("too many ways to try")
                    cover(left ^ lot, (*lots, lot))
                    if len(found) >= limit:
                        return

        cover(everything, ())
        if len(found) >= limit:
            break
    return found, tried


def solid(full: set[Cell], filled: float) -> bool:
    """No holes, and no long arms that give the shape of a lot away."""
    wide, high = max(x for x, _ in full) + 1, max(y for _, y in full) + 1
    if len(full) < filled * wide * high or max(wide, high) > 10:
        return False
    out, todo = {(-1, -1)}, [(-1, -1)]
    while todo:
        x, y = todo.pop()
        for a, b in BESIDE:
            c = (x + a, y + b)
            if -1 <= c[0] <= wide and -1 <= c[1] <= high and c not in full and c not in out:
                out.add(c)
                todo.append(c)
    return len(out) + len(full) == (wide + 2) * (high + 2)


def plan(
    rng: Random, n: int, k: int, filled: float, enough: int, least: int = 0
) -> tuple[list[set[Cell]], list[Cell], int]:
    """Lots and the house on each, where only one split works and finding it takes some trying."""
    while True:
        lots = grow(rng, n, k)
        full = set().union(*lots)
        if not solid(full, filled):
            continue
        for _ in range(3):
            houses = [rng.choice(sorted(lot)) for lot in lots]
            try:
                found, tried = splits(full, houses, n)
            except OverflowError:
                continue
            if len(found) == 1 and tried >= enough and Land(full, houses).giveaway(n) >= least:
                k_order = rng.sample(range(k), k)
                return [lots[i] for i in k_order], [houses[i] for i in k_order], tried


FIELDS, HEIRS, FILLED, ENOUGH = 8, 8, 0.8, 2000
LEAST = (
    250  # shapes possible at every outer field. Where one corner allowed only 142, Sonnet found the split each time.
)
SIDE = 100  # metres


def estate(rng: Random, i: int) -> Task:
    """Ability: discover the one shape that divides a region evenly, when nobody shows it."""
    lots, houses, _ = plan(rng, FIELDS, HEIRS, FILLED, ENOUGH, LEAST)
    letters = [chr(65 + k) for k in range(HEIRS)]
    high = max(y for lot in lots for _, y in lot)
    cells = sorted((c for lot in lots for c in lot), key=lambda c: (c[1], c[0]))  # numbered like the lines of a page
    owner = [next(n for n, lot in zip(letters, lots, strict=True) if c in lot) for c in cells]
    fields = [
        feature("Polygon", square(x * SIDE, (high - y) * SIDE, SIDE), field=k + 1, heir="")
        for k, (x, y) in enumerate(cells)
    ]
    homes = [
        feature("Point", place((x + 0.5) * SIDE, (high - y + 0.28) * SIDE), heir=n)
        for (x, y), n in zip(houses, letters, strict=True)
    ]
    start: list[Step] = []
    for name, made in (("Fields", fields), ("Houses", homes)):
        text = json.dumps({"type": "FeatureCollection", "features": made})
        start.append({"cmd": "layer.addDataText", "fileName": f"{name}.geojson", "name": name, "text": text})
    start += [
        {"cmd": "layer.color", "layer": "Fields", "color": "#E6EFD8FF"},
        {"cmd": "layer.outline", "layer": "Fields", "color": "#7A8A60", "width": 1.5},
        {"cmd": "layer.color", "layer": "Houses", "color": "#B00000FF"},
    ]
    for layer, field, size, color in (("Fields", "field", 10, "#6A7A50"), ("Houses", "heir", 15, "#B00000")):
        start += [
            {"cmd": "labels.enable", "layer": layer, "on": True},
            {"cmd": "labels.field", "layer": layer, "field": field},
            {"cmd": "labels.style", "layer": layer, "size": size, "color": color, "bold": layer == "Houses"},
        ]
    return Task(
        id=f"estate-{i}", template="estate", kind="long", app="qgis", mode="controls", max_steps=100,
        prompt=(
            f"The map shows an estate of {len(cells)} square fields, with their numbers. It is to be split among {HEIRS} heirs, "
            f"{letters[0]} to {letters[-1]}, whose houses are marked in red. The will says that each heir gets the land around their own "
            f"house: {FIELDS} fields that hang together by their sides, with no other heir's house on them. To be fair, all {HEIRS} "
            "lots must have exactly the same shape. A lot may lie turned or flipped over. Only one split works. In the layer "
            "Fields, fill in the field heir for every field with the letter of the heir who gets it. Change nothing else."
        ),
        view="", start=start,
        steps=[{"cmd": "fill", "layer": "Fields", "field": "heir", "column": 1, "row": 0, "values": owner}],
    )  # fmt: skip


PUBLIC = {"estate": estate}

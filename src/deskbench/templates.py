"""The public task templates. Each takes a random generator and returns a task with no goal filled in yet.

Rules for a template: everything graded is in the prompt or visible in the start file, sizes that must be told
apart differ by at least a quarter, and the numbers never repeat a default the app would offer.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from random import Random
from typing import Any

from . import (
    cutting,
    estates,
    layouts,
    machining,
    masts,
    nesting,
    packing,
    placing,
    relinking,
    resizing,
    runoff,
    scans,
    sheets,
    stacking,
)
from .task import Stage, Step, Task

Template = Callable[[Random, int], Task]


def n(v: float) -> str:
    return f"{round(v, 4):g}"


def a_mm(v: float) -> str:
    """ "a 7 mm", but "an 18 mm"."""
    return ("an " if n(v).startswith("8") or n(v) in ("11", "18") else "a ") + n(v) + " mm"


def around(x0: float, y0: float, x1: float, y1: float) -> list[list[float]]:
    """A view with the whole part clear of the view cube (top right) and the command line (bottom)."""
    w, h = x1 - x0, y1 - y0
    tall = max(h / 0.54, w / 0.9 * 612 / 756)
    side = max(0.05 * w, 1)
    return [[x0 - side, y0 - 0.13 * tall], [x1 + side, y0 + 0.87 * tall]]


def plate(rng: Random, i: int) -> Task:
    w, h = rng.choice([90, 110, 120, 130]), rng.choice([50, 70, 80])
    inset, r, big = rng.choice([9, 11, 12]), rng.choice([2.5, 3.5, 4]), rng.choice([9, 11, 13])
    down = rng.choice([6, 8, 9])
    corners = [(inset, inset), (w - inset, inset), (w - inset, h - inset), (inset, h - inset)]
    holes = [(x, y, r) for x, y in corners] + [(w / 2, h / 2, big)]
    steps: list[Step] = [{"cmd": "rectang", "p1": [0, 0], "p2": [w, h]}]
    steps += [{"cmd": "circle", "center": [x, y], "radius": q} for x, y, q in holes]
    steps[-1]["id"] = "centre"
    return Task(
        id=f"plate-{i}",
        template="plate",
        kind="long",
        prompt=f"Draw a {w} x {h} mm plate with its lower-left corner at 0,0. Add {a_mm(2 * r)} diameter hole near "
        f"each corner, {inset} mm in from both edges, and {a_mm(2 * big)} diameter hole in the middle of the plate.",
        view=around(0, 0, w, h),
        steps=steps,
        stages=[
            Stage(
                prompt=f"The middle hole needs to be {down} mm lower. Leave everything else where it is.",
                steps=[{"cmd": "move", "handles": ["@centre"], "delta": [0, -down]}],
            )
        ],
    )


def slot(rng: Random, i: int) -> Task:
    w, h = rng.choice([120, 140, 150]), rng.choice([60, 70])
    length, width = rng.choice([50, 55, 65]), rng.choice([12, 14, 18])
    left = rng.choice([25, 30])
    r, x0, x1 = width / 2, left + width / 2, left + length - width / 2
    low, high = h / 2 - r, h / 2 + r
    return Task(
        id=f"slot-{i}",
        template="slot",
        kind="short",
        prompt=f"Draw a {w} x {h} mm plate with its lower-left corner at 0,0. Cut one horizontal slot with fully rounded "
        f"ends in it: {length} mm long overall, {width} mm wide, halfway up the plate, with its left tip {left} mm "
        "from the plate's left edge. Draw only the outlines.",
        view=around(0, 0, w, h),
        steps=[
            {"cmd": "rectang", "p1": [0, 0], "p2": [w, h]},
            {
                "cmd": "pline",
                "closed": True,
                "vertices": [[x0, low], {"p": [x1, low], "bulge": 1}, [x1, high], {"p": [x0, high], "bulge": 1}],
            },
        ],
    )


def flange(rng: Random, i: int) -> Task:
    outer, bore = rng.choice([110, 120, 130]), rng.choice([36, 42, 44])
    count, d = rng.choice([5, 6, 8]), rng.choice([7, 9, 11])
    ring = round((outer + bore) / 2) + rng.choice([-3, 1, 4])
    bigger = bore + rng.choice([4, 6])
    spots = [(ring / 2 * math.cos(2 * math.pi * k / count), ring / 2 * math.sin(2 * math.pi * k / count)) for k in range(count)]  # fmt: skip
    return Task(
        id=f"flange-{i}",
        template="flange",
        kind="long",
        prompt=f"Draw a round flange seen from the front, centred on 0,0: {a_mm(outer)} diameter outside edge, {a_mm(bore)} "
        f"diameter bore, and {count} evenly spaced {d} mm diameter bolt holes on {a_mm(ring)} diameter bolt circle, with "
        "one bolt hole directly to the right of the centre. The bolt circle itself must not appear in the drawing.",
        view=around(-outer / 2, -outer / 2, outer / 2, outer / 2),
        steps=[
            {"cmd": "circle", "center": [0, 0], "radius": outer / 2},
            {"id": "bore", "cmd": "circle", "center": [0, 0], "radius": bore / 2},
            *({"cmd": "circle", "center": [x, y], "radius": d / 2} for x, y in spots),
        ],
        stages=[
            Stage(
                prompt=f"The bore has to be {bigger} mm in diameter, not {bore}. Nothing else changes.",
                steps=[{"cmd": "scale", "handles": ["@bore"], "base": [0, 0], "factor": bigger / bore}],
            )
        ],
    )


def trim(rng: Random, i: int) -> Task:
    cut = rng.choice([70, 75, 85])
    rows = [12.0 * k + rng.choice([0, 1, 2]) for k in range(1, 7)]
    short = set(rng.sample(range(6), 2))  # these stop before the cutting line and must be left alone
    lines = [(rng.randint(0, 12), y, cut - rng.randint(9, 20) if k in short else cut + rng.randint(12, 30)) for k, y in enumerate(rows)]  # fmt: skip
    start: list[Step] = [{"id": "cut", "cmd": "line", "points": [[cut, 0], [cut, 90]]}]
    start += [{"id": f"l{k}", "cmd": "line", "points": [[a, y], [b, y]]} for k, (a, y, b) in enumerate(lines)]
    past = [k for k in range(6) if k not in short]
    return Task(
        id=f"trim-{i}",
        template="trim",
        kind="short",
        prompt="Some of the horizontal lines run past the vertical line on its right side. Trim those so they end exactly at "
        "the vertical line. Leave the vertical line and all the other lines as they are.",
        view=around(0, 0, 115, 90),
        start=start,
        steps=[{"cmd": "trim", "handle": f"@l{k}", "pick": [lines[k][2] - 1, lines[k][1]]} for k in past],
    )


def adjust(rng: Random, i: int) -> Task:
    sizes = [rng.choice([3, 4]), rng.choice([6, 6.5]), 8.5, 11, rng.choice([14, 15])]
    cells = [(35, 28), (80, 25), (125, 30), (35, 80), (80, 82), (125, 78)]
    rng.shuffle(cells)
    spots = [(x + rng.randint(-4, 4), y + rng.randint(-4, 4)) for x, y in cells[:5]]
    up, factor = rng.choice([7, 8, 9]), rng.choice([1.5, 2])
    start: list[Step] = [{"cmd": "rectang", "p1": [0, 0], "p2": [160, 110]}]
    start += [{"id": f"c{k}", "cmd": "circle", "center": [*spots[k]], "radius": sizes[k]} for k in range(5)]
    word = {1.5: "one and a half times", 2: "twice"}[factor]
    return Task(
        id=f"adjust-{i}",
        template="adjust",
        kind="short",
        prompt=f"Move the largest hole {up} mm to the left, and make the smallest hole {word} its current diameter without "
        "moving its centre. Leave everything else as it is.",
        view=around(0, 0, 160, 110),
        start=start,
        steps=[
            {"cmd": "move", "handles": ["@c4"], "delta": [-up, 0]},
            {"cmd": "scale", "handles": ["@c0"], "base": [*spots[0]], "factor": factor},
        ],
    )


def grid(rng: Random, i: int) -> Task:
    rows, cols = rng.choice([(3, 4), (4, 3), (3, 5)])
    dx, dy = rng.choice([26, 28, 31]), rng.choice([22, 23, 27])
    side, r = rng.choice([14, 16]), rng.choice([3, 4])
    return Task(
        id=f"grid-{i}",
        template="grid",
        kind="short",
        prompt=f"Repeat the square with its hole in a grid of {rows} rows and {cols} columns. The one already drawn is the "
        f"lower-left of the grid. From one to the next is {dx} mm across and {dy} mm up.",
        view=around(0, 0, dx * (cols - 1) + side, dy * (rows - 1) + side),
        start=[
            {"id": "sq", "cmd": "rectang", "p1": [0, 0], "p2": [side, side]},
            {"id": "hole", "cmd": "circle", "center": [side / 2, side / 2], "radius": r},
        ],
        steps=[
            {
                "cmd": "arrayrect",
                "handles": ["@sq", "@hole"],
                "rows": rows,
                "cols": cols,
                "rowSpacing": dy,
                "colSpacing": dx,
                "associative": False,
            }
        ],
    )


def straggler(rng: Random, i: int) -> Task:
    rows, cols = rng.choice([(5, 7), (6, 7), (5, 8)])
    dx, dy, r = rng.choice([17.5, 18.5]), rng.choice([15.5, 16.5]), rng.choice([4, 4.5])
    x0, y0 = rng.choice([11.5, 13]), rng.choice([10.5, 12])
    inner = [(q, c) for q in range(1, rows - 1) for c in range(1, cols - 1)]
    moved, small = rng.sample(inner, 2)
    off = (rng.choice([-1, 1]) * rng.choice([0.9, 1.1, 1.2]), rng.choice([-1, 1]) * rng.choice([0.8, 1.0, 1.3]))
    less = rng.choice([0.6, 0.7])
    start: list[Step] = [{"cmd": "rectang", "p1": [0, 0], "p2": [2 * x0 + dx * (cols - 1), 2 * y0 + dy * (rows - 1)]}]
    for q in range(rows):
        for c in range(cols):
            x, y = x0 + dx * c, y0 + dy * q
            at = [x + off[0], y + off[1]] if (q, c) == moved else [x, y]
            size = r - less if (q, c) == small else r
            start.append({"id": f"h{q}_{c}", "cmd": "circle", "center": at, "radius": size})
    centre = [x0 + dx * small[1], y0 + dy * small[0]]
    return Task(
        id=f"straggler-{i}",
        template="straggler",
        kind="short",
        prompt="The holes in this plate were meant to be identical and to sit on an even grid, but two of them have a small "
        "mistake. One is slightly off its place in the grid, and a different one is slightly too small. Find them and fix "
        "them, so that every hole matches the others exactly. Leave everything else as it is.",
        view=around(0, 0, start[0]["p2"][0], start[0]["p2"][1]),
        start=start,
        steps=[
            {"cmd": "move", "handles": [f"@h{moved[0]}_{moved[1]}"], "delta": [-off[0], -off[1]]},
            {"cmd": "scale", "handles": [f"@h{small[0]}_{small[1]}"], "base": centre, "factor": r / (r - less)},
        ],
    )


def scatter(rng: Random, count: int, w: float, h: float, gap: float, taken: list[tuple[float, float]]) -> list[tuple[float, float]]:  # fmt: skip
    """Places on a half-millimetre grid, all at least `gap` apart."""
    out: list[tuple[float, float]] = []
    while len(out) < count:
        p = (rng.randint(20, int(2 * w) - 20) / 2, rng.randint(20, int(2 * h) - 20) / 2)
        if all(math.dist(p, q) >= gap for q in [*taken, *out]):
            out.append(p)
    return out


def match(rng: Random, i: int) -> Task:
    w, h = rng.choice([92, 96]), rng.choice([76, 82])
    dx, dy = w + rng.choice([17.5, 21.5]), rng.choice([-6.5, 7.5, 9.5])
    right = scatter(rng, 9, w, h, 15, [])
    wrong = scatter(rng, 2, w, h, 13, right)
    sizes = [rng.choice([2.5, 3.5, 4.5]) for _ in right]
    missing, resized = right[:3], right[3]
    grown = sizes[3] + 1.5
    start: list[Step] = [
        {"cmd": "rectang", "p1": [0, 0], "p2": [w, h]},
        {"cmd": "rectang", "p1": [dx, dy], "p2": [dx + w, dy + h]},
        *({"id": f"l{k}", "cmd": "circle", "center": [*p], "radius": r} for k, (p, r) in enumerate(zip(right, sizes, strict=True))),
    ]  # fmt: skip
    for k, (p, r) in enumerate(zip(right, sizes, strict=True)):
        if p not in missing:
            size = grown if p == resized else r
            start.append({"id": f"r{k}", "cmd": "circle", "center": [p[0] + dx, p[1] + dy], "radius": size})
    start += [{"id": f"x{k}", "cmd": "circle", "center": [x + dx, y + dy], "radius": 3.5} for k, (x, y) in enumerate(wrong)]  # fmt: skip
    return Task(
        id=f"match-{i}",
        template="match",
        kind="long",
        prompt="The right-hand plate should have exactly the same holes as the left-hand plate: the same sizes, in the same "
        "places measured from each plate's own lower-left corner. Add the holes that are missing, remove the ones that do "
        "not belong, and correct any that are the wrong size. Do not change the left-hand plate or either outline.",
        view=around(0, min(0, dy), dx + w, h + max(0, dy)),
        start=start,
        steps=[
            {"cmd": "copy", "handles": ["@l0", "@l1", "@l2"], "delta": [dx, dy]},
            {
                "cmd": "scale",
                "handles": ["@r3"],
                "base": [resized[0] + dx, resized[1] + dy],
                "factor": sizes[3] / grown,
            },
            {"cmd": "erase", "handles": ["@x0", "@x1"]},
        ],
    )


def belt(rng: Random, i: int) -> Task:
    big, small = rng.choice([46, 52, 58]), rng.choice([22, 26, 28])
    span, rise = rng.choice([95, 105, 115]), rng.choice([18, 24, 31])
    shaft = rng.choice([9, 11, 12])
    r1, r2 = big / 2, small / 2
    far, lean = math.hypot(span, rise), math.atan2(rise, span)
    tilt = math.acos((r1 - r2) / far)  # from the centre line to the points where the belt leaves the pulleys
    up, down = lean + tilt, lean - tilt

    def on(cx: float, cy: float, r: float, a: float) -> list[float]:
        return [cx + r * math.cos(a), cy + r * math.sin(a)]

    around_big, around_small = 2 * math.pi - 2 * tilt, 2 * tilt
    return Task(
        id=f"belt-{i}",
        template="belt",
        kind="long",
        prompt=f"Draw the outline of a tight belt running around two pulleys. The larger pulley is {big} mm in diameter and "
        f"centred on 0,0. The smaller one is {small} mm in diameter, with its centre {span} mm to the right and {rise} mm up. "
        "The belt does not cross itself: it is two straight runs, each just touching both pulleys, and the arc around the "
        "outer side of each pulley. Do not show the parts of the pulleys that are inside the belt. Also draw "
        f"{a_mm(shaft)} diameter shaft hole at the centre of each pulley.",
        view=around(-r1, -r1, span + r2, max(r1, rise + r2)),
        steps=[
            {
                "cmd": "pline",
                "closed": True,
                "vertices": [
                    {"p": on(0, 0, r1, up), "bulge": math.tan(around_big / 4)},
                    on(0, 0, r1, down),
                    {"p": on(span, rise, r2, down), "bulge": math.tan(around_small / 4)},
                    on(span, rise, r2, up),
                ],
            },
            {"cmd": "circle", "center": [0, 0], "radius": shaft / 2},
            {"cmd": "circle", "center": [span, rise], "radius": shaft / 2},
        ],
    )


def revisions(rng: Random, i: int) -> Task:
    count, gap, edge = rng.choice([5, 6]), rng.choice([27.5, 32.5]), rng.choice([16, 18])
    w, h, d = 2 * edge + gap * (count - 1), rng.choice([54, 58, 62]), rng.choice([9, 11])
    wide, up, lower = d + rng.choice([4, 5]), rng.choice([8, 9]), rng.choice([6, 7])
    xs = [edge + gap * k for k in range(count)]
    holes: list[Step] = [{"id": f"h{k}", "cmd": "circle", "center": [x, h / 2], "radius": d / 2} for k, x in enumerate(xs)]  # fmt: skip
    return Task(
        id=f"revisions-{i}",
        template="revisions",
        kind="long",
        prompt=f"Draw a {n(w)} x {h} mm plate with its lower-left corner at 0,0, and a row of {count} evenly spaced holes, each "
        f"{d} mm in diameter, along the middle of its height. The first hole's centre is {edge} mm from the left edge and the "
        f"last one's is {edge} mm from the right edge.",
        view=around(0, 0, w, h),
        steps=[{"cmd": "rectang", "p1": [0, 0], "p2": [w, h]}, *holes],
        stages=[
            Stage(
                prompt=f"Make the second hole from the left {wide} mm in diameter instead. The others stay as they are.",
                steps=[{"cmd": "scale", "handles": ["@h1"], "base": [xs[1], h / 2], "factor": wide / d}],
            ),
            Stage(
                prompt=f"Now move the last hole on the right {up} mm up.",
                steps=[{"cmd": "move", "handles": [f"@h{count - 1}"], "delta": [0, up]}],
            ),
            Stage(
                prompt="Forget the bigger second hole: it goes back to the same size as the others. Keep the other change, "
                f"and also move the first hole on the left {lower} mm down.",
                steps=[
                    {"cmd": "scale", "handles": ["@h1"], "base": [xs[1], h / 2], "factor": d / wide},
                    {"cmd": "move", "handles": ["@h0"], "delta": [0, -lower]},
                ],
            ),
        ],
    )


def winding(rng: Random, cols: int, rows: int, count: int) -> set[tuple[int, int]]:
    """Grid cells that form one shape, a single cell wide everywhere, with branches and no hole.

    A new cell may touch only the cell it grows from and that cell's two side neighbours, corners included.
    So the shape never closes a loop, and its outline never meets itself at a corner.
    """
    order = [(rng.randrange(cols), rng.randrange(rows))]
    cells = set(order)
    for _ in range(60000):
        if len(cells) == count:
            break
        px, py = order[-1] if rng.random() < 0.65 else rng.choice(order)  # mostly lengthen the newest arm
        dx, dy = rng.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        x, y = px + dx, py + dy
        near = {(x + a, y + b) for a in (-1, 0, 1) for b in (-1, 0, 1)} & cells
        if 0 <= x < cols and 0 <= y < rows and near <= {(px, py), (px + dy, py + dx), (px - dy, py - dx)}:
            cells.add((x, y))
            order.append((x, y))
    return cells


def outline(cells: set[tuple[int, int]]) -> list[tuple[int, int]]:
    """The corners of the shape's edge in order, counter-clockwise, or nothing if the edge is not one loop."""
    after: dict[tuple[int, int], tuple[int, int]] = {}
    for x, y in cells:
        sides = [((x, y - 1), (x, y), (x + 1, y)), ((x + 1, y), (x + 1, y), (x + 1, y + 1)),
                 ((x, y + 1), (x + 1, y + 1), (x, y + 1)), ((x - 1, y), (x, y + 1), (x, y))]  # fmt: skip
        for beyond, a, b in sides:
            if beyond not in cells:
                if a in after:
                    return []
                after[a] = b
    first = min(after)
    loop, at = [first], after[first]
    while at != first:
        loop.append(at)
        at = after[at]
    if len(loop) != len(after):
        return []
    turns = []
    for k, (x, y) in enumerate(loop):
        (ax, ay), (bx, by) = loop[k - 1], loop[(k + 1) % len(loop)]
        if (x - ax) * (by - y) != (y - ay) * (bx - x):
            turns.append((x, y))
    return turns


def inside(rng: Random, i: int) -> Task:
    cols, rows, cell, r = 24, 16, 7.0, 1.9
    x0, y0 = rng.choice([40, 45, 55]), rng.choice([60, 65, 70])  # clear of the axes, which are drawn as lines too
    keep, drop, size = rng.choice([10, 11]), rng.choice([10, 11, 12]), 160
    while True:
        cells = winding(rng, cols, rows, size)
        corners = outline(cells)
        # How many cells one must cross to get out into the open: the deepest are the ones that look enclosed.
        depth = {
            (x, y): 0 for x in range(-1, cols + 1) for y in range(-1, rows + 1) if not (0 <= x < cols and 0 <= y < rows)
        }
        edge = list(depth)
        while edge:
            x, y = edge.pop(0)
            for c in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if c not in depth and c not in cells and 0 <= c[0] < cols and 0 <= c[1] < rows:
                    depth[c] = depth[x, y] + 1
                    edge.append(c)
        bays = sorted((c for c in depth if depth[c] >= 3), key=lambda c: (-depth[c], c))[: 2 * drop]
        if len(cells) == size and corners and len(bays) >= 2 * drop:
            break
    out, within = rng.sample(bays, drop), rng.sample(sorted(cells), keep)
    holes = [(c, c in cells) for c in sorted(out + within)]
    start: list[Step] = [
        {"cmd": "pline", "closed": True, "vertices": [[x0 + x * cell, y0 + y * cell] for x, y in corners]}
    ]
    start += [
        {"id": f"{'in' if stays else 'out'}{k}", "cmd": "circle", "center": [x0 + (x + 0.5) * cell, y0 + (y + 0.5) * cell], "radius": r}
        for k, ((x, y), stays) in enumerate(holes)
    ]  # fmt: skip
    return Task(
        id=f"inside-{i}",
        template="inside",
        kind="short",
        prompt="The single closed outline in this drawing is the edge of a part, and everything it encloses is the part. "
        "Some of the holes lie outside the part. Erase those holes. Leave the holes that are inside the part, and the "
        "outline, exactly as they are.",
        view=around(x0, y0, x0 + cols * cell, y0 + rows * cell),
        start=start,
        steps=[{"cmd": "erase", "handles": [f"@out{k}" for k, (_, stays) in enumerate(holes) if not stays]}],
    )


def resting(a: tuple[float, float, float], b: tuple[float, float, float], r: float) -> tuple[float, float, float]:
    """The circle of radius r that touches circles a and b from outside, on the left of the way from a to b."""
    far, p, q = math.dist(a[:2], b[:2]), a[2] + r, b[2] + r
    along = (far * far + p * p - q * q) / (2 * far)
    up = math.sqrt(p * p - along * along)
    ux, uy = (b[0] - a[0]) / far, (b[1] - a[1]) / far
    return (a[0] + along * ux - up * uy, a[1] + along * uy + up * ux, r)


def pile(sizes: list[float]) -> list[tuple[float, float, float]] | None:
    """Six pipes by diameter: three on the floor from the wall outwards, two in the gaps above, one on top.

    Nothing if a pipe would not sit between the two it rests on, or if pipes that should be apart come within 2 mm.
    """
    r = [d / 2 for d in sizes]
    c: list[tuple[float, float, float]] = [(r[0], r[0], r[0])]
    for k in (1, 2):
        c.append((c[-1][0] + 2 * math.sqrt(r[k - 1] * r[k]), r[k], r[k]))
    rests = {3: (0, 1), 4: (1, 2), 5: (3, 4)}
    for k, (a, b) in rests.items():
        if math.dist(c[a][:2], c[b][:2]) >= c[a][2] + c[b][2] + 2 * r[k]:
            return None
        c.append(resting(c[a], c[b], r[k]))
        if not c[a][0] < c[k][0] < c[b][0]:
            return None
    touching = {(0, 1), (1, 2), *((s, k) for k, pair in rests.items() for s in pair)}
    apart = [(a, b) for a in range(6) for b in range(a + 1, 6) if (a, b) not in touching]
    if any(math.dist(c[a][:2], c[b][:2]) < c[a][2] + c[b][2] + 2 for a, b in apart) or any(
        k[1] < k[2] + 2 for k in c[3:]
    ):
        return None
    return c


def pipes(rng: Random, i: int) -> Task:
    while True:
        sizes: list[float] = [
            rng.choice([38, 42, 46, 52, 54]),
            rng.choice([34, 38, 44, 46]),
            rng.choice([36, 42, 48, 52]),
        ]
        sizes += [rng.choice([26, 28, 32, 34]), rng.choice([26, 28, 32, 34]), rng.choice([22, 24, 27, 29])]
        other = sizes[1] + rng.choice([-9, -7, 7, 9])
        first, second = pile(sizes), pile([sizes[0], other, *sizes[2:]])
        if first and second and len(set(sizes)) == 6:
            break
    wide = math.ceil(max(c[0] + c[2] for c in first + second) / 10) * 10 + 10
    high = math.ceil(max(c[1] + c[2] for c in first + second) / 10) * 10 + 10
    d = [n(s) for s in sizes]

    def draw(c: list[tuple[float, float, float]], which: list[int], tag: str) -> list[Step]:
        return [{"id": f"{tag}{k}", "cmd": "circle", "center": [c[k][0], c[k][1]], "radius": c[k][2]} for k in which]

    return Task(
        id=f"pipes-{i}",
        template="pipes",
        kind="long",
        prompt="The two lines are a floor and a wall, which meet at 0,0. Draw six pipes stacked in the corner, each as a circle. Bottom row, "
        f"starting at the wall: pipes of {d[0]}, {d[1]} and {d[2]} mm diameter, all standing on the floor, the first "
        "touching the wall and each of the others touching the one before it. Second row: "
        f"{a_mm(sizes[3])} pipe resting on the first and second pipes of the bottom row, and {a_mm(sizes[4])} pipe "
        f"resting on the second and third. On top: {a_mm(sizes[5])} pipe resting on the two pipes of the second row. "
        "A pipe that rests on two others touches both and lies above them. Draw only the six circles.",
        view=around(0, 0, wide, high),
        start=[
            {"cmd": "line", "points": [[0, 0], [wide, 0]]},
            {"cmd": "line", "points": [[0, 0], [0, high]]},
        ],
        steps=draw(first, [0, 1, 2, 3, 4, 5], "a"),
        stages=[
            Stage(
                prompt=f"Change of plan: the middle pipe of the bottom row is {n(other)} mm in diameter, not {d[1]}. "
                "It still stands on the floor and touches the first pipe, and every other pipe must again touch the "
                "same pipes, the floor or the wall as before. The pipe sizes are otherwise unchanged.",
                steps=[
                    {"cmd": "erase", "handles": [f"@a{k}" for k in range(1, 6)]},
                    *draw(second, [1, 2, 3, 4, 5], "b"),
                ],
            )
        ],
    )


Circle = tuple[float, float, float]


def cut_edge(box: tuple[float, float, float, float], bites: list[Circle]) -> tuple[list[list[Any]], float]:
    """The edge of a rectangle with round bites taken out, as closed outlines, and the length of its shortest piece.

    Works by cutting every side and every circle where they cross, and keeping the pieces that lie on the edge of what is
    left. The shortest piece counts the ones thrown away too, so nothing is too small to see or to click.
    """
    x0, y0, x1, y1 = box
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    kept: list[tuple[tuple[float, float], tuple[float, float], float]] = []  # from, to, bulge
    shortest = math.inf

    def outside(x: float, y: float, but: int = -1) -> bool:
        return all(math.dist((x, y), c[:2]) > c[2] for k, c in enumerate(bites) if k != but)

    crossings: list[list[float]] = [[] for _ in bites]  # for each circle, the angles where something crosses it
    for a, b in zip(corners, corners[1:] + corners[:1], strict=True):
        size, ts = math.dist(a, b), [0.0, 1.0]
        ux, uy = (b[0] - a[0]) / size, (b[1] - a[1]) / size
        for j, (cx, cy, r) in enumerate(bites):
            along = (cx - a[0]) * ux + (cy - a[1]) * uy
            off2 = r * r - ((cx - a[0]) ** 2 + (cy - a[1]) ** 2 - along * along)
            for t in ((along - math.sqrt(off2)) / size, (along + math.sqrt(off2)) / size) if off2 > 0 else ():
                if 0 < t < 1:
                    ts.append(t)
                    crossings[j].append(math.atan2(a[1] + t * size * uy - cy, a[0] + t * size * ux - cx))
        ts.sort()
        for t, u in zip(ts, ts[1:], strict=False):
            shortest = min(shortest, (u - t) * size)
            here, there = (a[0] + t * size * ux, a[1] + t * size * uy), (a[0] + u * size * ux, a[1] + u * size * uy)
            if outside((here[0] + there[0]) / 2, (here[1] + there[1]) / 2):
                kept.append((here, there, 0.0))
    for j, (cx, cy, r) in enumerate(bites):
        for k, (ox, oy, q) in enumerate(bites):
            far = math.dist((cx, cy), (ox, oy))
            if k != j and abs(r - q) < far < r + q:
                lean = math.acos((far * far + r * r - q * q) / (2 * far * r))
                crossings[j] += [math.atan2(oy - cy, ox - cx) + lean, math.atan2(oy - cy, ox - cx) - lean]
        turns = sorted(turn % (2 * math.pi) for turn in crossings[j])
        for lo, hi in zip(turns, turns[1:] + [turns[0] + 2 * math.pi], strict=False) if turns else ():
            shortest = min(shortest, (hi - lo) * r)
            mx, my = cx + r * math.cos((lo + hi) / 2), cy + r * math.sin((lo + hi) / 2)
            if x0 < mx < x1 and y0 < my < y1 and outside(mx, my, j):
                # Going round the plate with the plate on the left, a bite is passed clockwise.
                kept.append(((cx + r * math.cos(hi), cy + r * math.sin(hi)), (cx + r * math.cos(lo), cy + r * math.sin(lo)), -math.tan((hi - lo) / 4)))  # fmt: skip
    loops: list[list[Any]] = []
    while kept:
        loop = [kept.pop(next((k for k, e in enumerate(kept) if e[2] == 0), 0))]  # start with a straight piece
        while math.dist(loop[-1][1], loop[0][0]) > 1e-6:
            nxt = [e for e in kept if math.dist(e[0], loop[-1][1]) < 1e-6]
            if len(nxt) != 1:
                return [], 0.0
            kept.remove(nxt[0])
            loop.append(nxt[0])
        loop = loop[1:] + loop[:1]  # the straight piece comes last, and closes the outline
        loops.append([{"p": [e[0][0], e[0][1]], "bulge": e[2]} if e[2] else [e[0][0], e[0][1]] for e in loop])
    return loops, shortest


def bites(rng: Random, i: int) -> Task:
    while True:
        w, h, t = rng.choice([130, 140, 150]), rng.choice([85, 90, 95]), rng.choice([4, 5, 6])
        ra, rb, rc = rng.choice([17, 19, 21]), rng.choice([13, 14, 16]), rng.choice([18, 21, 23])
        ax, ay = rng.randint(35, 55), h + rng.randint(-4, 6)  # on the top edge
        lean = math.radians(rng.randint(-70, -20))  # the second bite overlaps the first, further into the plate
        reach = rng.randint(ra + 2, ra + rb - 8)
        bx, by = round(ax + reach * math.cos(lean)), round(ay + reach * math.sin(lean))
        cx, cy = w - rng.randint(3, 9), rng.randint(3, 9)  # takes the lower-right corner off
        cuts: list[Circle] = [(ax, ay, ra), (bx, by, rb), (cx, cy, rc)]
        edge, small = cut_edge((0, 0, w, h), cuts)
        seal, small2 = cut_edge((t, t, w - t, h - t), [(x, y, r + t) for x, y, r in cuts])
        if len(edge) == len(seal) == 1 and len(edge[0]) == len(seal[0]) == 9 and min(small, small2) >= 7:
            break
    said = [f"{a_mm(2 * r)} diameter bite centred on {n(x)},{n(y)}" for x, y, r in cuts]
    return Task(
        id=f"bites-{i}",
        template="bites",
        kind="long",
        prompt=f"A {w} x {h} mm plate has its lower-left corner at 0,0. Three round bites are cut out of it: {said[0]}, "
        f"{said[1]} and {said[2]}. Bites that overlap make one cut-out. Draw the edge of the plate that is left. Then add "
        f"a seal line inside the plate that follows the whole edge at a distance of {t} mm, so that every point of the "
        f"seal line is exactly {t} mm from the nearest point of the edge. The finished drawing has these two closed "
        "outlines and nothing else: nothing of what was cut away, and no helper lines.",
        view=around(0, 0, w, h),
        steps=[{"cmd": "pline", "closed": True, "vertices": loop} for loop in (edge[0], seal[0])],
    )


def sideview(rng: Random, i: int) -> Task:
    """Front and top views of a base plate with six features side by side. The view from the right is missing.

    Each feature has its own stretch of the width, so the two given views pair up in one way only. In the missing view
    no two edges fall on the same line, so "every edge once" leaves nothing to choose.
    """
    x0, y0, slot = 20.0, 20.0, 30.0
    kinds = ["block", "boss", "ramp", "hole", "groove", "pocket"]
    while True:
        rng.shuffle(kinds)
        wide, deep, base = slot * len(kinds) + 6, rng.choice([72, 78, 84]), rng.choice([18, 20, 22])
        high = dict(zip(("block", "boss", "ramp"), rng.sample([9, 13, 17, 22, 26, 31], 3), strict=True))
        sunk = dict(zip(("groove", "pocket"), rng.sample([5, 8, 11, 14], 2), strict=True))
        across: dict[str, tuple[float, float]] = {}  # where each feature starts and ends, front to back
        for kind in kinds:
            if kind in ("boss", "hole"):
                r, c = rng.choice([7, 8, 9, 11]), rng.randint(16, deep - 16)
                across[kind] = (c - r, c + r)
            elif kind != "groove":
                lo = rng.randint(5, deep - 30)
                across[kind] = (lo, lo + rng.randint(18, deep - lo - 5))
        marks = sorted(v for pair in across.values() for v in pair)
        if all(nxt - one >= 3 for one, nxt in zip(marks, marks[1:], strict=False)):
            break
    top_at, side_at = y0 + base + max(high.values()) + 22, x0 + wide + 28
    start: list[Step] = [{"cmd": "rectang", "p1": [x0, top_at], "p2": [x0 + wide, top_at + deep]}]
    steps: list[Step] = [{"cmd": "rectang", "p1": [side_at, y0], "p2": [side_at + deep, y0 + base]}]
    plate = [[x0, y0], [x0 + wide, y0], [x0 + wide, y0 + base], [x0, y0 + base]]
    for k, kind in enumerate(kinds):
        a, b = x0 + 3 + slot * k + 4, x0 + 3 + slot * (k + 1) - 4  # left and right in the front and top views
        near, far = across.get(kind, (0.0, float(deep)))
        if kind in ("boss", "hole"):
            a, b = (a + b) / 2 - (far - near) / 2, (a + b) / 2 + (far - near) / 2
            start.append(
                {"cmd": "circle", "center": [(a + b) / 2, top_at + (near + far) / 2], "radius": (far - near) / 2}
            )
        elif kind == "groove":
            start += [{"cmd": "line", "points": [[x, top_at], [x, top_at + deep]]} for x in (a, b)]
        else:
            start.append({"cmd": "rectang", "p1": [a, top_at + near], "p2": [b, top_at + far]})
        low, up = (y0 + base, y0 + base + high[kind]) if kind in high else (y0 + base, y0 + base - sunk.get(kind, base))
        left, right = side_at + near, side_at + far
        if kind == "hole":
            start += [{"cmd": "line", "points": [[x, low], [x, up]]} for x in (a, b)]
            steps += [{"cmd": "line", "points": [[x, low], [x, up]]} for x in (left, right)]
        elif kind == "groove":
            plate[3:3] = [[b, low], [b, up], [a, up], [a, low]]
            steps.append({"cmd": "line", "points": [[left, up], [right, up]]})
        else:
            front = [[a, low], [a, up], [b, up], [b, low]]
            if kind == "ramp":
                front.pop(rng.choice([1, 2]))
            start.append({"cmd": "pline", "vertices": front})
            steps.append({"cmd": "pline", "vertices": [[left, low], [left, up], [right, up], [right, low]]})
    start.append({"cmd": "pline", "closed": True, "vertices": plate})
    return Task(
        id=f"sideview-{i}",
        template="sideview",
        kind="long",
        prompt="The drawing shows two views of one part: its front view at the bottom, and its top view directly above, "
        "lined up with it, with the front of the part at the bottom of the top view. The part is a flat base plate. Blocks, "
        "a round boss and a ramp stand on it, and a hole, a groove and a pocket are cut into it from above. Every face is "
        "flat and either horizontal or vertical, except that the ramp's top slopes from left to right, and the boss and "
        "the hole are upright cylinders. Both views show every edge once, hidden edges included, as ordinary lines. Draw "
        "the missing view from the right in the same way: every edge once, hidden edges included, as ordinary lines, with "
        f"no centre lines and nothing drawn twice. Put it level with the front view, its lower-left corner at "
        f"{n(side_at)},{n(y0)}, with the front of the part on its left.",
        view=around(x0 - 6, y0 - 6, side_at + deep, top_at + deep),
        start=start,
        steps=steps,
    )


FANS = {"F56": 56.0, "F72": 72.0, "F92": 92.0}
PLAIN = ("lamp", "switch", "meter")  # few shapes each
BUSY = ("grille", "socket", "keypad")


def device(kind: str, x: float, y: float, tag: str = "") -> tuple[float, float, list[Step]]:
    """One device on a panel door, with its lower-left corner at x,y: how wide, how high, and its shapes."""

    def box(x0: float, y0: float, w: float, h: float) -> Step:
        return {"cmd": "rectang", "p1": [x + x0, y + y0], "p2": [x + x0 + w, y + y0 + h]}

    def hole(x0: float, y0: float, r: float) -> Step:
        return {"cmd": "circle", "center": [x + x0, y + y0], "radius": r}

    if kind in FANS:
        w = h = FANS[kind]
        inner = [hole(w / 2, w / 2, w / 2 - 12), *(hole(a, b, 2.25) for a in (5.5, w - 5.5) for b in (5.5, w - 5.5))]
    elif kind == "lamp":
        w, h, inner = 40, 40, [hole(20, 20, 10)]
    elif kind == "switch":
        w, h, inner = 50, 76, [hole(25, 24, 7), hole(25, 52, 7)]
    elif kind == "meter":
        w, h, inner = 72, 72, [box(11, 11, 50, 50)]
    elif kind == "grille":
        w, h, inner = 66, 64, [box(10, 9.5 + 7 * k, 46, 3) for k in range(7)]
    elif kind == "socket":
        w, h = 84, 40
        inner = [hole(8, 20, 2.5), hole(76, 20, 2.5), *(hole(18 + 8 * k, b, 1.5) for k in range(7) for b in (14, 26))]
    else:  # keypad
        w, h, inner = 64, 76, [box(8 + 18 * c, 6 + 17 * q, 12, 12) for c in range(3) for q in range(4)]
    shapes = [box(0, 0, w, h), *inner]
    for k, shape in enumerate(shapes if tag else []):
        shape["id"] = f"{tag}{k}"
    return w, h, shapes


def panel(rng: Random, i: int) -> Task:
    """A control-panel door with rows of devices. One fan is swapped for another size, and what depends on it follows."""
    x0, y0, edge, pitch, tall = 40.0, 40.0, 30.0, 98.0, 76.0
    gap, rows, old = rng.choice([14, 16, 18]), 3, "F72"
    new = rng.choice(["F56", "F92"])
    grow = FANS[new] - FANS[old]
    fan_row = rng.randrange(rows)
    before = [rng.choice(PLAIN + BUSY) for _ in range(rng.choice([1, 2]))]
    after = [rng.choice(PLAIN) for _ in range(2)]
    start: list[Step] = []
    ends: dict[int, float] = {}  # where each row stops
    fan_at, moved = 0.0, []
    for row in [fan_row, *(k for k in range(rows) if k != fan_row)]:
        middle = y0 + edge + tall / 2 + pitch * (rows - 1 - row)  # row A is at the top
        start.append({"cmd": "text", "at": [x0 - 24, middle - 5], "text": "ABC"[row], "height": 10})
        x = x0 + edge
        if row == fan_row:
            for k, kind in enumerate([*before, old, *after]):
                tag = "f" if kind == old else f"n{k}_" if k > len(before) else ""
                w, h, shapes = device(kind, x, middle - device(kind, 0, 0)[1] / 2, tag)
                fan_at = x if kind == old else fan_at
                moved += [f"@{s['id']}" for s in shapes] if tag.startswith("n") else []
                start += shapes
                x += w + gap
        else:
            while True:
                kind = rng.choice(PLAIN + BUSY + BUSY + ("F56",))
                w, h, shapes = device(kind, x, middle - device(kind, 0, 0)[1] / 2)
                if x + w > ends[fan_row] + min(grow, 0):
                    break
                start += shapes
                x += w + gap
        ends[row] = x - gap
    # The fan's row is the longest, and sets how wide the door is.
    right, top = ends[fan_row] + edge, y0 + 2 * edge + tall + pitch * (rows - 1)
    start.append({"id": "door", "cmd": "rectang", "p1": [x0, y0], "p2": [right, top]})
    for k, (hx, hy) in enumerate(
        [(x0 + 11, y0 + 11), (x0 + 11, top - 11), (right - 11, y0 + 11), (right - 11, top - 11)]
    ):
        start.append({"id": f"h{k}", "cmd": "circle", "center": [hx, hy], "radius": 3})
    # Spare parts, drawn beside the door with their type names.
    spare_x, y = right + max(grow, 0) + 45, top
    spot: dict[str, tuple[float, float]] = {}
    for kind in rng.sample(["F56", "F92", "meter"], 3):
        w, h, shapes = device(kind, spare_x, y - 16 - device(kind, 0, 0)[1], "c" if kind == new else "")
        spot[kind] = (spare_x, y - 16 - h)
        start += [
            {"cmd": "text", "at": [spare_x, y - 10], "text": kind if kind in FANS else "M72", "height": 8},
            *shapes,
        ]
        y -= 16 + h + 14
    size, middle = FANS[new], y0 + edge + tall / 2 + pitch * (rows - 1 - fan_row)
    place = (fan_at, middle - size / 2)
    look = around(fan_at - 12, y0 - 45, right + max(grow, 0), top)  # clear of the view cube and the command line
    fresh = device(new, *place)[2]
    return Task(
        id=f"panel-{i}",
        template="panel",
        kind="long",
        prompt="This is the cut-out drawing of a control-panel door. Its devices stand in rows A to C, and three spare "
        f"parts are drawn to the right of the door with their type names. The fan in row {'ABC'[fan_row]} (the square "
        f"device with a round opening and four corner holes) is to be replaced by a fan of type {new}. Update the door. "
        "The new fan's left side goes where the old fan's left side is, and it is centred on the height of its row like "
        "its neighbours. The gaps between neighbouring devices in that row, and the gap between the last device of "
        "that row and the door's right edge, stay as they are now. The door's four fixing holes stay the same distance "
        "from its corners. Everything else stays as it is, including the spare parts and the lettering.",
        view=around(x0 - 26, y0 - 4, spare_x + 92, top),
        start=start,
        needs_view=True,
        steps=[
            dict(
                zip(("cmd", "p1", "p2"), ("view", *around(fan_at, middle - 36, fan_at + 72, middle + 36)), strict=True)
            ),
            {"cmd": "erase", "handles": [f"@f{k}" for k in range(6)]},
            {"cmd": "view", "p1": look[0], "p2": look[1]},
            {"cmd": "move", "handles": moved, "delta": [grow, 0]},
            {"cmd": "move", "handles": ["@h2", "@h3"], "delta": [grow, 0]},
            {"cmd": "erase", "handles": ["@door"]},
            {"cmd": "rectang", "p1": [x0, y0], "p2": [right + grow, top]},
            dict(
                zip(
                    ("cmd", "p1", "p2"),
                    ("view", *around(*spot[new], spot[new][0] + size, spot[new][1] + size)),
                    strict=True,
                )
            ),
            {
                "cmd": "copy",
                "handles": [f"@c{k}" for k in range(6)],
                "delta": [place[0] - spot[new][0], place[1] - spot[new][1]],
            },
        ],
        other_ways=[
            [
                {"cmd": "erase", "handles": [f"@f{k}" for k in range(6)]},
                *fresh,
                {"cmd": "move", "handles": ["@h2", "@h3"], "delta": [grow, 0]},
                {"cmd": "erase", "handles": ["@door"]},
                {"cmd": "rectang", "p1": [x0, y0], "p2": [right + grow, top]},
                {"cmd": "move", "handles": moved, "delta": [grow, 0]},
            ]
        ],
    )


Crate = tuple[int, int, int, bool]  # column, row, length in squares, lying across
ROOM = 6


def crate_moves(crates: list[Crate], at: tuple[int, ...]) -> tuple[bool, list[tuple[int, ...]]]:
    """Whether the way to the door is clear, and every position one move away. A move slides one crate any distance."""
    taken = {}
    for k, (c, v) in enumerate(zip(crates, at, strict=True)):
        for j in range(c[2]):
            taken[(v + j, c[1]) if c[3] else (c[0], v + j)] = k
    clear = all((x, crates[0][1]) not in taken for x in range(at[0] + crates[0][2], ROOM))
    out = []
    for k, (c, v) in enumerate(zip(crates, at, strict=True)):
        for way in (-1, 1):
            to = v
            while True:
                to += way
                end = to if way < 0 else to + c[2] - 1
                if not 0 <= end < ROOM or ((end, c[1]) if c[3] else (c[0], end)) in taken:
                    break
                out.append(at[:k] + (to,) + at[k + 1 :])
    return clear, out


def plan(crates: list[Crate]) -> tuple[int, set[tuple[int, ...]]]:
    """The fewest moves that get the first crate out, and every way the others can stand at the end of such a plan.

    Every position the crates can reach is searched, so both are proven. No moves means it cannot leave.
    """
    first = tuple(c[0] if c[3] else c[1] for c in crates)
    after: dict[tuple[int, ...], list[tuple[int, ...]]] = {}
    done, todo = [], [first]
    while todo:
        at = todo.pop()
        if at not in after:
            clear, after[at] = crate_moves(crates, at)
            done += [at] if clear else []
            todo += [t for t in after[at] if t not in after]
    left = dict.fromkeys(done, 1)  # moves still needed from each position
    ring = done
    while ring:
        fresh = list(dict.fromkeys(t for at in ring for t in after[at] if t not in left))
        left.update(dict.fromkeys(fresh, left[ring[0]] + 1))
        ring = fresh
    if first not in left:
        return 0, set()
    ends, ring = set(), [first]
    while ring:
        ends |= {at[1:] for at in ring if left[at] == 1}
        ring = list({t for at in ring for t in after[at] if left[t] == left[at] - 1})
    return left[first], ends


# Rooms with a long shortest plan and only one end to it are rare: about one in a thousand random rooms. These were found
# by trying random rooms and keeping those that `plan` proves. Each row: the moves, the crates at the start (column, row,
# length, lying across), and where each stands at the end, along its rails. The first crate is the one that leaves.
ROOMS: tuple[tuple[int, tuple[Crate, ...], tuple[int, ...]], ...] = (
    (
        31,
        (
            (0, 3, 2, True),
            (0, 0, 3, True),
            (3, 0, 2, False),
            (1, 5, 2, True),
            (3, 2, 2, True),
            (2, 2, 2, False),
            (3, 5, 3, True),
            (5, 2, 3, False),
            (4, 3, 2, False),
            (4, 0, 2, True),
            (0, 4, 2, False),
            (1, 1, 2, True),
            (2, 4, 2, True),
        ),
        (6, 0, 1, 0, 1, 4, 3, 0, 1, 3, 1, 1, 0),
    ),
    (
        26,
        (
            (0, 3, 2, True),
            (2, 1, 2, False),
            (5, 2, 2, False),
            (0, 0, 2, False),
            (0, 2, 2, True),
            (4, 0, 3, False),
            (5, 0, 2, False),
            (3, 5, 2, True),
            (3, 0, 2, False),
            (2, 3, 2, False),
            (1, 0, 2, True),
            (3, 3, 2, False),
            (1, 4, 2, False),
        ),
        (6, 1, 4, 0, 0, 0, 1, 0, 1, 4, 2, 4, 0),
    ),
    (
        23,
        (
            (1, 1, 2, True),
            (1, 0, 3, True),
            (4, 0, 2, True),
            (4, 1, 2, False),
            (5, 4, 2, False),
            (2, 5, 3, True),
            (2, 2, 2, False),
            (4, 3, 2, True),
            (0, 0, 2, False),
            (5, 1, 2, False),
            (2, 4, 3, True),
            (0, 3, 2, True),
        ),
        (6, 0, 3, 4, 4, 1, 2, 3, 4, 2, 1, 0),
    ),
    (
        22,
        (
            (2, 4, 2, True),
            (3, 1, 2, False),
            (4, 2, 2, True),
            (3, 0, 2, True),
            (1, 1, 2, True),
            (0, 0, 3, True),
            (4, 3, 2, False),
            (5, 0, 2, False),
            (3, 5, 2, True),
            (0, 4, 2, False),
            (2, 3, 2, True),
            (1, 3, 3, False),
        ),
        (6, 0, 2, 4, 4, 0, 2, 2, 1, 4, 2, 1),
    ),
    (
        22,
        (
            (1, 1, 2, True),
            (5, 3, 2, False),
            (3, 1, 2, False),
            (2, 3, 3, True),
            (0, 1, 3, False),
            (0, 5, 2, True),
            (1, 2, 2, False),
            (5, 1, 2, False),
            (0, 4, 2, True),
            (2, 4, 2, False),
            (1, 0, 3, True),
            (4, 4, 2, False),
        ),
        (6, 4, 2, 0, 0, 3, 4, 2, 3, 4, 1, 2),
    ),
    (
        22,
        (
            (2, 4, 2, True),
            (0, 3, 2, True),
            (0, 4, 2, False),
            (2, 2, 2, False),
            (3, 1, 2, True),
            (0, 0, 3, True),
            (4, 2, 2, True),
            (4, 3, 2, False),
            (3, 5, 2, True),
            (3, 2, 2, False),
            (1, 4, 2, False),
            (1, 1, 2, True),
        ),
        (6, 4, 2, 2, 2, 0, 4, 0, 0, 2, 2, 0),
    ),
    (
        22,
        (
            (0, 1, 2, True),
            (2, 5, 3, True),
            (2, 3, 2, True),
            (1, 2, 3, False),
            (4, 4, 2, True),
            (2, 0, 2, False),
            (0, 5, 2, True),
            (3, 0, 2, True),
            (0, 3, 2, False),
            (5, 0, 2, False),
            (0, 0, 2, True),
            (4, 1, 3, False),
            (2, 4, 2, True),
        ),
        (6, 3, 0, 0, 2, 2, 0, 4, 1, 2, 2, 2, 0),
    ),
    (
        22,
        (
            (3, 4, 2, True),
            (3, 2, 2, False),
            (1, 5, 2, True),
            (1, 1, 2, False),
            (4, 0, 2, False),
            (2, 3, 2, False),
            (5, 3, 3, False),
            (1, 0, 2, True),
            (0, 2, 2, False),
            (1, 3, 2, False),
            (3, 5, 2, True),
            (2, 1, 2, True),
            (4, 2, 2, True),
        ),
        (6, 2, 1, 0, 2, 0, 1, 4, 2, 3, 3, 3, 1),
    ),
    (
        22,
        (
            (0, 4, 2, True),
            (4, 5, 2, True),
            (3, 0, 2, False),
            (2, 4, 2, False),
            (2, 2, 2, False),
            (5, 1, 2, False),
            (0, 1, 3, True),
            (1, 2, 2, False),
            (0, 2, 2, False),
            (1, 0, 2, True),
            (3, 2, 2, True),
            (5, 3, 2, False),
        ),
        (6, 3, 2, 4, 2, 0, 2, 0, 0, 3, 0, 2),
    ),
)


def crates(rng: Random, i: int) -> Task:
    cell, gap = rng.choice([400, 500, 600]), 0.1
    x0, y0 = rng.choice([500, 1000]), rng.choice([500, 1000])
    moves, found, end = ROOMS[(i - 1) % len(ROOMS)]
    flip = rng.random() < 0.5  # top to bottom: the door stays in the right-hand wall
    boxes = [
        (x, ROOM - y - (1 if across else size), size, across) if flip else (x, y, size, across)
        for x, y, size, across in found
    ]
    start = tuple(c[0] if c[3] else c[1] for c in boxes)
    end = tuple(v if c[3] or not flip else ROOM - v - c[2] for c, v in zip(boxes, end, strict=True))
    side = ROOM * cell

    def box(k: int, at: int) -> Step:
        x, y, size, across = boxes[k]
        x, y = (at, y) if across else (x, at)
        w, h = (size, 1) if across else (1, size)
        return {"cmd": "rectang", "p1": [x0 + (x + gap) * cell, y0 + (y + gap) * cell], "p2": [x0 + (x + w - gap) * cell, y0 + (y + h - gap) * cell], "id": f"c{k}"}  # fmt: skip

    door = y0 + boxes[0][1] * cell
    walls = [[0, 0, side, 0], [0, 0, 0, side], [0, side, side, side]]
    room: list[Step] = [{"cmd": "line", "points": [[x0 + a, y0 + b], [x0 + c, y0 + d]]} for a, b, c, d in walls]
    room += [{"cmd": "line", "points": [[x0 + side, y0], [x0 + side, door]]}] if door > y0 else []
    room += [{"cmd": "line", "points": [[x0 + side, door + cell], [x0 + side, y0 + side]]}]
    steps: list[Step] = []
    for k, (a, b) in enumerate(zip(start, end, strict=True)):
        if a != b:
            by = (b - a) * cell
            steps.append({"cmd": "move", "handles": [f"@c{k}"], "delta": [by, 0] if boxes[k][3] else [0, by]})
    steps = steps[1:] + steps[:1]  # the crate that leaves moves last
    return Task(
        id=f"crates-{i}",
        template="crates",
        kind="long",
        prompt=f"This is the plan of a store room seen from above: a room of {ROOM} by {ROOM} floor squares of {cell} mm, with one "
        "door, the gap in its right-hand wall, and long crates that each lie over 2 or 3 squares in a row. A crate can only "
        "slide along its own length, by whole squares. It cannot be lifted or turned, and it cannot pass through a wall or "
        "another crate. One move is one crate slid any distance. The crate that lies in line with the door has to leave "
        f"through it. That takes {moves} moves and cannot be done in fewer, counting its last slide through the door as one "
        "move. Every plan of that length leaves the other crates in the same places. Update the drawing to show the room "
        "after such a plan: every crate where it then stands, and the crate that left just outside the door, on the "
        "first two squares beyond the wall, still in line.",
        view=around(x0, y0, x0 + side + 2 * cell, y0 + side),
        start=room + [box(k, at) for k, at in enumerate(start)],
        steps=steps,
        mode="controls",
    )


PUBLIC: dict[str, Template] = {
    f.__name__: f
    for f in (
        plate,
        slot,
        flange,
        trim,
        adjust,
        grid,
        straggler,
        match,
        belt,
        revisions,
        inside,
        pipes,
        bites,
        sideview,
        panel,
        crates,
    )
}
PUBLIC |= (
    scans.PUBLIC
    | nesting.PUBLIC
    | stacking.PUBLIC
    | machining.PUBLIC
    | resizing.PUBLIC
    | relinking.PUBLIC
    | packing.PUBLIC
    | layouts.PUBLIC
    | cutting.PUBLIC
    | sheets.PUBLIC
    | masts.PUBLIC
    | estates.PUBLIC
    | runoff.PUBLIC
    | placing.PUBLIC
)


def make(template: Template, seed: int, i: int) -> Task:
    # The template's name is part of the seed, so adding a template never changes another one's tasks.
    name = template.__name__
    return template(Random(f"{seed}:{placing.SEEDS.get(name, name)}:{i}"), i)

"""The public task templates. Each takes a random generator and returns a task with no goal filled in yet.

Rules for a template: everything graded is in the prompt or visible in the start file, sizes that must be told
apart differ by at least a quarter, and the numbers never repeat a default the app would offer.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from random import Random

from . import nesting, scans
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


def _rot(p: tuple[float, float], deg: float) -> tuple[float, float]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def _unit(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    d = math.dist(a, b)
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


def _line_inter(
    p1: tuple[float, float], d1: tuple[float, float], p2: tuple[float, float], d2: tuple[float, float]
) -> tuple[float, float]:
    den = d1[0] * d2[1] - d1[1] * d2[0]
    t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
    return (p1[0] + t * d1[0], p1[1] + t * d1[1])


def _offset_seg(
    a: tuple[float, float], b: tuple[float, float], dist: float
) -> tuple[tuple[float, float], tuple[float, float]]:
    ux, uy = _unit(a, b)
    nx, ny = -uy, ux
    return ((a[0] + dist * nx, a[1] + dist * ny), (b[0] + dist * nx, b[1] + dist * ny))


def _fillet_corner(
    p_prev: tuple[float, float], corner: tuple[float, float], p_next: tuple[float, float], r: float
) -> tuple[tuple[float, float], tuple[float, float], float]:
    u_in, u_out = _unit(corner, p_prev), _unit(corner, p_next)
    dot = max(-1.0, min(1.0, u_in[0] * u_out[0] + u_in[1] * u_out[1]))
    alpha = math.acos(dot)
    d = r / math.tan(alpha / 2)
    t1 = (corner[0] + d * u_in[0], corner[1] + d * u_in[1])
    t2 = (corner[0] + d * u_out[0], corner[1] + d * u_out[1])
    cross = (-u_in[0]) * u_out[1] - (-u_in[1]) * u_out[0]
    bulge = math.tan((math.pi - alpha) / 4) * (1.0 if cross > 0 else -1.0)
    return t1, t2, bulge


def keyfit(rng: Random, i: int) -> Task:
    r_pin = rng.choice([2.5, 3.0])
    r_hole = r_pin + 1.25
    # Two distinct tilted base plates on the left, each with 3 same-diameter pins in a scalene triangle.
    base_centers = [(48.0, 128.0), (50.0, 42.0)]
    base_angles = [float(rng.choice([14, 19, -16, -21])), float(rng.choice([-18, -13, 16, 22]))]
    bw, bh = 74.0, 56.0
    # Two clearly different scalene pin triangles (side lengths ~32/42/51 and ~27/37/47).
    tri_a = [
        (-22.0 + rng.choice([-1.5, 0.0, 1.5]), -12.0 + rng.choice([-1.5, 0.0, 1.5])),
        (19.0 + rng.choice([-1.5, 0.0, 1.5]), -9.0 + rng.choice([-1.5, 0.0, 1.5])),
        (-5.0 + rng.choice([-1.5, 0.0, 1.5]), 15.0 + rng.choice([-1.5, 0.0, 1.5])),
    ]
    tri_b = [
        (-19.0 + rng.choice([-1.5, 0.0, 1.5]), -10.0 + rng.choice([-1.5, 0.0, 1.5])),
        (17.0 + rng.choice([-1.5, 0.0, 1.5]), -12.0 + rng.choice([-1.5, 0.0, 1.5])),
        (6.0 + rng.choice([-1.5, 0.0, 1.5]), 14.0 + rng.choice([-1.5, 0.0, 1.5])),
    ]
    outline_a = [(-31.0, -21.0), (29.0, -19.0), (31.0, 0.0), (8.0, 24.0), (-21.0, 24.0)]
    outline_b = [(-29.0, -20.0), (28.0, -21.0), (27.0, 14.0), (13.0, 23.0), (-24.0, 17.0)]

    def world(pt: tuple[float, float], center: tuple[float, float], deg: float) -> tuple[float, float]:
        q = _rot(pt, deg)
        return (center[0] + q[0], center[1] + q[1])

    start: list[Step] = []
    all_pts: list[tuple[float, float]] = []
    for k, (bc, ba, tri) in enumerate(zip(base_centers, base_angles, (tri_a, tri_b), strict=True)):
        corners = [
            world((-bw / 2, -bh / 2), bc, ba),
            world((bw / 2, -bh / 2), bc, ba),
            world((bw / 2, bh / 2), bc, ba),
            world((-bw / 2, bh / 2), bc, ba),
        ]
        all_pts += corners
        start.append({"id": f"base{k}", "cmd": "pline", "closed": True, "vertices": [[*p] for p in corners]})
        for j, p in enumerate(tri):
            wp = world(p, bc, ba)
            start.append({"id": f"pin{k}_{j}", "cmd": "circle", "center": [*wp], "radius": r_pin})

    # Build 6 candidate brackets in a 2x3 tray on the right: 2 true matches, 2 mirror decoys, 2 shifted-hole decoys.
    slots = [
        (136.0, 138.0),
        (216.0, 138.0),
        (136.0, 74.0),
        (216.0, 74.0),
        (136.0, 10.0),
        (216.0, 10.0),
    ]
    rng.shuffle(slots)
    shift_a = rng.choice([(3.5, -1.5), (-3.5, 2.0)])
    shift_b = rng.choice([(-3.5, -1.5), (3.5, 2.0)])
    candidates = [
        ("match_a", outline_a, tri_a, False, 0),
        ("mirror_a", [(-x, y) for x, y in outline_a], [(-x, y) for x, y in tri_a], True, -1),
        ("near_a", outline_a, [tri_a[0], tri_a[1], (tri_a[2][0] + shift_a[0], tri_a[2][1] + shift_a[1])], True, -1),
        ("match_b", outline_b, tri_b, False, 1),
        ("mirror_b", [(-x, y) for x, y in outline_b], [(-x, y) for x, y in tri_b], True, -1),
        ("near_b", outline_b, [tri_b[0], (tri_b[1][0] + shift_b[0], tri_b[1][1] + shift_b[1]), tri_b[2]], True, -1),
    ]
    steps: list[Step] = []
    for (tag, poly, holes, _decoy, target_idx), sc in zip(candidates, slots, strict=True):
        ang = float(rng.choice([43, 76, 118, 152, -52, -108, -144]))
        w_poly = [world(p, sc, ang) for p in poly]
        w_holes = [world(p, sc, ang) for p in holes]
        all_pts += w_poly
        start.append({"id": f"{tag}_o", "cmd": "pline", "closed": True, "vertices": [[*p] for p in w_poly]})
        for j, hp in enumerate(w_holes):
            start.append({"id": f"{tag}_h{j}", "cmd": "circle", "center": [*hp], "radius": r_hole})
        if target_idx >= 0:
            bc, ba = base_centers[target_idx], base_angles[target_idx]
            handles = [f"@{tag}_o", f"@{tag}_h0", f"@{tag}_h1", f"@{tag}_h2"]
            rot_deg = ba - ang
            # Keep rotated intermediate inside view as well.
            all_pts += [world(p, sc, ba) for p in poly]
            steps.append({"cmd": "rotate", "handles": handles, "base": [*sc], "angle": rot_deg})
            steps.append({"cmd": "move", "handles": handles, "delta": [bc[0] - sc[0], bc[1] - sc[1]]})

    xs, ys = [p[0] for p in all_pts], [p[1] for p in all_pts]
    return Task(
        id=f"keyfit-{i}",
        template="keyfit",
        kind="long",
        prompt="On the left are two tilted base plates, each carrying three circular mounting pins. On the right "
        "are six brackets, all lying face-up, each with three circular holes. Exactly two of the six brackets fit "
        "the two base plates as rigid face-up parts—without flipping (mirroring) or resizing any bracket—so that "
        "all three holes of each matching bracket are centred on the three pins of its base plate. Move and rotate "
        "those two matching brackets into place onto their base plates (each bracket's outline and three holes "
        "together as one rigid piece), leaving no copy behind. Leave the four brackets that do not fit, and both "
        "base plates and their pins, untouched.",
        view=around(min(xs) - 4, min(ys) - 4, max(xs) + 4, max(ys) + 4),
        start=start,
        steps=steps,
    )


def manifold(rng: Random, i: int) -> Task:
    width = rng.choice([12, 14])
    hw = width / 2
    rad = rng.choice([4.5, 5.0, 5.5])
    p0 = (float(rng.choice([12, 16, 20])), float(rng.choice([56, 62, 68])))
    ang1 = math.radians(rng.choice([9, 13, -11, -15]))
    len1 = float(rng.choice([124, 130, 136]))
    p1 = (p0[0] + len1 * math.cos(ang1), p0[1] + len1 * math.sin(ang1))
    ang2 = ang1 + math.radians(rng.choice([44, 51, 57]))
    len2 = float(rng.choice([58, 64, 70]))
    p2 = (p1[0] + len2 * math.cos(ang2), p1[1] + len2 * math.sin(ang2))

    d1 = float(rng.choice([40, 44, 48]))
    j1 = (p0[0] + d1 * math.cos(ang1), p0[1] + d1 * math.sin(ang1))
    ang_b1 = ang1 - math.radians(rng.choice([58, 66, 74]))
    b1_len = float(rng.choice([50, 56]))
    b1 = (j1[0] + b1_len * math.cos(ang_b1), j1[1] + b1_len * math.sin(ang_b1))

    d2 = d1 + float(rng.choice([40, 44]))
    j2 = (p0[0] + d2 * math.cos(ang1), p0[1] + d2 * math.sin(ang1))
    ang_b2 = ang1 + math.radians(rng.choice([104, 112, 120]))
    b2_len = float(rng.choice([48, 54]))
    b2 = (j2[0] + b2_len * math.cos(ang_b2), j2[1] + b2_len * math.sin(ang_b2))

    s1_top, s1_bot = _offset_seg(p0, p1, +hw), _offset_seg(p0, p1, -hw)
    s2_top, s2_bot = _offset_seg(p1, p2, +hw), _offset_seg(p1, p2, -hw)
    b1_r, b1_l = _offset_seg(j1, b1, -hw), _offset_seg(j1, b1, +hw)
    b2_l, b2_r = _offset_seg(j2, b2, +hw), _offset_seg(j2, b2, -hw)

    c_f1 = _line_inter(s1_bot[0], _unit(*s1_bot), b1_r[0], _unit(*b1_r))
    c_f2 = _line_inter(b1_l[0], _unit(*b1_l), s1_bot[0], _unit(*s1_bot))
    c_bend_out = _line_inter(s1_bot[0], _unit(*s1_bot), s2_bot[0], _unit(*s2_bot))
    c_bend_in = _line_inter(s2_top[0], _unit(*s2_top), s1_top[0], _unit(*s1_top))
    c_f4 = _line_inter(s1_top[0], _unit(*s1_top), b2_r[0], _unit(*b2_r))
    c_f3 = _line_inter(b2_l[0], _unit(*b2_l), s1_top[0], _unit(*s1_top))

    f1_a, f1_b, f1_bulge = _fillet_corner(s1_bot[0], c_f1, b1_r[1], rad)
    f2_a, f2_b, f2_bulge = _fillet_corner(b1_l[1], c_f2, c_bend_out, rad)
    f5_a, f5_b, f5_bulge = _fillet_corner(s2_top[1], c_bend_in, c_f4, rad)
    f4_a, f4_b, f4_bulge = _fillet_corner(c_bend_in, c_f4, b2_r[1], rad)
    f3_a, f3_b, f3_bulge = _fillet_corner(b2_l[1], c_f3, s1_top[0], rad)

    verts: list[object] = [
        [*s1_bot[0]],
        {"p": [*f1_a], "bulge": f1_bulge},
        [*f1_b],
        [*b1_r[1]],
        [*b1_l[1]],
        {"p": [*f2_a], "bulge": f2_bulge},
        [*f2_b],
        [*c_bend_out],
        [*s2_bot[1]],
        [*s2_top[1]],
        {"p": [*f5_a], "bulge": f5_bulge},
        [*f5_b],
        {"p": [*f4_a], "bulge": f4_bulge},
        [*f4_b],
        [*b2_r[1]],
        [*b2_l[1]],
        {"p": [*f3_a], "bulge": f3_bulge},
        [*f3_b],
        [*s1_top[0]],
    ]
    start: list[Step] = [
        {"id": "s1", "cmd": "line", "points": [[*p0], [*p1]]},
        {"id": "s2", "cmd": "line", "points": [[*p1], [*p2]]},
        {"id": "b1", "cmd": "line", "points": [[*j1], [*b1]]},
        {"id": "b2", "cmd": "line", "points": [[*j2], [*b2]]},
    ]
    pts = [s1_bot[0], s1_top[0], b1_r[1], b1_l[1], c_bend_out, s2_bot[1], s2_top[1], b2_r[1], b2_l[1]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return Task(
        id=f"manifold-{i}",
        template="manifold",
        kind="long",
        prompt=f"The four lines are the centrelines of a channel network of uniform width {width} mm. Replace them "
        f"with the finished outer boundary of the channel: every straight run has walls {n(hw)} mm on each side "
        "of its centreline, every open end is closed straight across perpendicular to its centreline, the interior "
        "is open through every bend and junction with no crossing lines inside, and every concave (inside) corner "
        f"where two channel walls meet at a bend or junction is rounded with {a_mm(rad)} radius fillet. Leave the "
        "outside (convex) bend corner and all eight end-cap corners sharp. Remove all four original centrelines "
        "when finished.",
        view=around(min(xs) - 4, min(ys) - 4, max(xs) + 4, max(ys) + 4),
        start=start,
        steps=[
            {"cmd": "pline", "closed": True, "vertices": verts},
            {"cmd": "erase", "handles": ["@s1", "@s2", "@b1", "@b2"]},
        ],
    )


def _door_steps(
    hinge: tuple[float, float],
    width: float,
    wall_t: float,
    wall_axis: str,
    jamb_dir: int,
    swing_dir: int,
    prefix: str = "",
) -> list[Step]:
    """Architectural doorway: two jamb end-caps, open door leaf, and 90-degree quarter-circle swing arc.

    wall_axis: 'v' (vertical wall, doorway along Y, swings along X) or 'h' (horizontal wall, along X, swings along Y).
    jamb_dir: +1 or -1 from hinge to latch along the wall.
    swing_dir: +1 or -1 from the hinge face into the room.
    """
    hx, hy = hinge
    if wall_axis == "v":
        # Hinge is on the room-side face of a vertical wall; wall extends opposite swing_dir by wall_t.
        back_x = hx - swing_dir * wall_t
        ly = hy + jamb_dir * width
        leaf_end = (hx + swing_dir * width, hy)
        latch_pt = (hx, ly)
        ang_m = math.atan2(jamb_dir, swing_dir)  # 45 deg between leaf and latch
        mid = (hx + width * math.cos(ang_m), hy + width * math.sin(ang_m))
        j1: Step = {"cmd": "line", "points": [[back_x, hy], [hx, hy]]}
        j2: Step = {"cmd": "line", "points": [[back_x, ly], [hx, ly]]}
    else:
        back_y = hy - swing_dir * wall_t
        lx = hx + jamb_dir * width
        leaf_end = (hx, hy + swing_dir * width)
        latch_pt = (lx, hy)
        ang_m = math.atan2(swing_dir, jamb_dir)
        mid = (hx + width * math.cos(ang_m), hy + width * math.sin(ang_m))
        j1 = {"cmd": "line", "points": [[hx, back_y], [hx, hy]]}
        j2 = {"cmd": "line", "points": [[lx, back_y], [lx, hy]]}
    leaf: Step = {"cmd": "line", "points": [[hx, hy], [*leaf_end]]}
    arc_step: Step = {"cmd": "arc", "p1": [*latch_pt], "p2": [*mid], "p3": [*leaf_end]}
    if prefix:
        j1["id"] = f"{prefix}_hjamb"
        j2["id"] = f"{prefix}_ljamb"
        leaf["id"] = f"{prefix}_leaf"
        arc_step["id"] = f"{prefix}_arc"
    return [j1, j2, leaf, arc_step]


def _window_steps(p1: tuple[float, float], p2: tuple[float, float], wall_t: float, inward: tuple[float, float]) -> list[Step]:  # fmt: skip
    """Window opening in a double-line wall: two end-caps and three parallel sill/glass lines."""
    nx, ny = inward
    out: list[Step] = [
        {"cmd": "line", "points": [[p1[0], p1[1]], [p1[0] + nx * wall_t, p1[1] + ny * wall_t]]},
        {"cmd": "line", "points": [[p2[0], p2[1]], [p2[0] + nx * wall_t, p2[1] + ny * wall_t]]},
    ]
    for f in (0.25, 0.5, 0.75):
        out.append(
            {
                "cmd": "line",
                "points": [
                    [p1[0] + nx * wall_t * f, p1[1] + ny * wall_t * f],
                    [p2[0] + nx * wall_t * f, p2[1] + ny * wall_t * f],
                ],
            }
        )
    return out


def _poly_rotations(
    cells: list[tuple[int, int]],
) -> list[tuple[int, int, tuple[tuple[int, int], ...], int]]:
    """All distinct 90-degree CCW rotations of a polyomino (no flips), normalized to min_x=0, min_y=0."""
    seen: set[tuple[tuple[int, int], ...]] = set()
    out: list[tuple[int, int, tuple[tuple[int, int], ...], int]] = []
    cur = list(cells)
    for rot_deg in (0, 90, 180, 270):
        mx, my = min(x for x, _ in cur), min(y for _, y in cur)
        norm = tuple(sorted((x - mx, y - my) for x, y in cur))
        if norm not in seen:
            seen.add(norm)
            out.append((max(x for x, _ in norm) + 1, max(y for _, y in norm) + 1, norm, rot_deg))
        cur = [(-y, x) for x, y in cur]
    return out


def _inset_poly(cells: tuple[tuple[int, int], ...], cell: float, inset: float) -> list[tuple[float, float]]:
    """CCW closed outline polygon of a 4-connected polyomino, inset by `inset` mm from every bay edge."""
    pts = nesting.outline(cells)
    m = len(pts)
    out: list[tuple[float, float]] = []
    for k in range(m):
        px, py = pts[k]
        ax, ay = pts[k - 1]
        bx, by = pts[(k + 1) % m]
        dx1, dy1 = px - ax, py - ay
        l1 = abs(dx1) + abs(dy1)
        nx1, ny1 = -dy1 / l1, dx1 / l1
        dx2, dy2 = bx - px, by - py
        l2 = abs(dx2) + abs(dy2)
        nx2, ny2 = -dy2 / l2, dx2 / l2
        out.append((px * cell + inset * (nx1 + nx2), py * cell + inset * (ny1 + ny2)))
    return out


def _make_varied_aisle(
    rng: Random, gw: int, gh: int, fixed: set[tuple[int, int]], origin: tuple[int, int], target_len: int
) -> set[tuple[int, int]] | None:
    """Build a varied connected aisle (T, L, or branched spine) of `target_len` empty bays from `origin`."""
    dx = origin[0]
    y_mid = rng.choice([2, 3])
    aisle: set[tuple[int, int]] = set()
    for y in range(1, y_mid + 1):
        if (dx, y) in fixed:
            return None
        aisle.add((dx, y))
    lx = rng.choice([1, 1, 2]) if dx >= 2 else 1
    rx = rng.choice([gw - 2, gw - 2, gw - 3]) if dx <= gw - 3 else gw - 2
    for x in range(lx, rx + 1):
        if (x, y_mid) in fixed:
            return None
        aisle.add((x, y_mid))
    if len(aisle) > target_len:
        return None
    cur = aisle | {origin}
    while len(aisle) < target_len:
        cands = [
            (x + ox, y + oy)
            for x, y in list(aisle)
            for ox, oy in nesting.SIDES
            if 1 <= x + ox <= gw - 2
            and 1 <= y + oy <= gh - 2
            and (x + ox, y + oy) not in cur
            and (x + ox, y + oy) not in fixed
            and sum((x + ox + ax, y + oy + ay) in cur for ax, ay in nesting.SIDES) == 1
        ]
        if not cands:
            return None
        nxt = rng.choice(cands)
        aisle.add(nxt)
        cur.add(nxt)
    return aisle


_LayoutOpt = tuple[int, int, int, int, tuple[tuple[int, int], ...], int, int, int]


def _solve_layout_csp(
    gw: int,
    gh: int,
    fixed_blocked: set[tuple[int, int]],
    origin: tuple[int, int],
    items: list[tuple[str, list[tuple[int, int, tuple[tuple[int, int], ...], int]]]],
    u_ok: Callable[[str, tuple[tuple[int, int], ...]], bool],
    pair_rules: list[tuple[str, str, Callable[[_LayoutOpt, _LayoutOpt], bool]]],
    max_nodes: int = 45000,
) -> tuple[list[dict[str, _LayoutOpt]], int, int]:
    """Exact MRV + cell-first bitmask solver proving uniqueness of a multi-rule polyomino layout with floating aisle."""
    n_cells = gw * gh

    def bit(x: int, y: int) -> int:
        return 1 << (y * gw + x)

    fixed_mask = 0
    for fx, fy in fixed_blocked:
        fixed_mask |= bit(fx, fy)
    nbr = [0] * n_cells
    for y in range(gh):
        for x in range(gw):
            m = 0
            for dx, dy in nesting.SIDES:
                nx, ny = x + dx, y + dy
                if 0 <= nx < gw and 0 <= ny < gh:
                    m |= bit(nx, ny)
            nbr[y * gw + x] = m

    total_piece_cells = sum(len(shapes[0][2]) for _, shapes in items)
    k_empty = n_cells - len(fixed_blocked) - total_piece_cells
    if k_empty < 0:
        return [], 0, 0
    n_items = len(items)
    name_to_id = {name: idx for idx, (name, _) in enumerate(items)}
    cands: list[list[_LayoutOpt]] = []
    by_cell: list[list[list[int]]] = [[[] for _ in range(n_items)] for _ in range(n_cells)]
    for pi, (name, shapes) in enumerate(items):
        opts: list[_LayoutOpt] = []
        for w, h, rel, rdeg in shapes:
            for x0 in range(gw - w + 1):
                for y0 in range(gh - h + 1):
                    cells = tuple((x0 + dx, y0 + dy) for dx, dy in rel)
                    mask = 0
                    adj = 0
                    for cx, cy in cells:
                        mask |= bit(cx, cy)
                        adj |= nbr[cy * gw + cx]
                    if mask & fixed_mask:
                        continue
                    if u_ok(name, cells):
                        idx = len(opts)
                        opts.append((x0, y0, w, h, cells, mask, adj & ~mask, rdeg))
                        for cx, cy in cells:
                            by_cell[cy * gw + cx][pi].append(idx)
        if not opts:
            return [], 0, 0
        cands.append(opts)
    min_c = min(len(o) for o in cands)

    pair_mats: dict[tuple[int, int], list[list[list[bool]]]] = {}
    for a, b, fn in pair_rules:
        pa, pb = name_to_id[a], name_to_id[b]
        oa, ob = cands[pa], cands[pb]
        mat_ab = [[fn(xa, xb) for xb in ob] for xa in oa]
        mat_ba = [[mat_ab[r][c] for r in range(len(oa))] for c in range(len(ob))]
        pair_mats.setdefault((pa, pb), []).append(mat_ab)
        pair_mats.setdefault((pb, pa), []).append(mat_ba)
    compat: list[list[tuple[int, list[list[bool]]]]] = [[] for _ in range(n_items)]
    for (pa, pb), mats in pair_mats.items():
        nr, nc = len(mats[0]), len(mats[0][0])
        merged = [[all(m[r][c] for m in mats) for c in range(nc)] for r in range(nr)]
        compat[pa].append((pb, merged))

    orig_bit = bit(*origin)
    all_mask = (1 << n_cells) - 1
    sols: list[dict[str, _LayoutOpt]] = []
    chosen = [-1] * n_items
    nodes = 0
    aborted = False

    def bt(occ: int, empty_mask: int, rem_pieces_mask: int, rem_empty: int) -> None:
        nonlocal nodes, aborted
        if len(sols) >= 2 or aborted:
            return
        nodes += 1
        if nodes > max_nodes:
            aborted = True
            return
        if rem_pieces_mask == 0:
            free = (all_mask ^ occ) | orig_bit
            vis = orig_bit
            fr = orig_bit
            while fr:
                nxt = 0
                f = fr
                while f:
                    lsb = f & -f
                    nxt |= nbr[lsb.bit_length() - 1]
                    f ^= lsb
                nxt = (nxt & free) & ~vis
                vis |= nxt
                fr = nxt
            for pi in range(n_items):
                if not (cands[pi][chosen[pi]][6] & vis):
                    return
            sols.append({items[pi][0]: cands[pi][chosen[pi]] for pi in range(n_items)})
            return

        decided = occ | empty_mask
        best_piece = -1
        best_p_opts: list[int] = []
        best_p_cnt = 10**9
        for pi in range(n_items):
            if not (rem_pieces_mask & (1 << pi)):
                continue
            valid: list[int] = []
            rules_pi = compat[pi]
            for idx, opt in enumerate(cands[pi]):
                if opt[5] & decided:
                    continue
                ok = True
                for other_pi, mat in rules_pi:
                    if chosen[other_pi] != -1 and not mat[idx][chosen[other_pi]]:
                        ok = False
                        break
                if ok:
                    valid.append(idx)
            cnt = len(valid)
            if cnt == 0:
                return
            if cnt < best_p_cnt:
                best_p_cnt = cnt
                best_piece = pi
                best_p_opts = valid
                if cnt == 1:
                    break

        if best_p_cnt > 1:
            best_cell = -1
            best_c_opts: list[tuple[int, int]] = []
            best_c_cnt = best_p_cnt
            u = all_mask ^ decided
            empty_extra = 1 if rem_empty > 0 else 0
            while u:
                lsb = u & -u
                ci = lsb.bit_length() - 1
                u ^= lsb
                c_opts: list[tuple[int, int]] = []
                for pi in range(n_items):
                    if not (rem_pieces_mask & (1 << pi)):
                        continue
                    rules_pi = compat[pi]
                    for idx in by_cell[ci][pi]:
                        opt = cands[pi][idx]
                        if opt[5] & decided:
                            continue
                        ok = True
                        for other_pi, mat in rules_pi:
                            if chosen[other_pi] != -1 and not mat[idx][chosen[other_pi]]:
                                ok = False
                                break
                        if ok:
                            c_opts.append((pi, idx))
                        if len(c_opts) + empty_extra >= best_c_cnt:
                            break
                    if len(c_opts) + empty_extra >= best_c_cnt:
                        break
                tot = len(c_opts) + empty_extra
                if tot == 0:
                    return
                if tot < best_c_cnt:
                    best_c_cnt = tot
                    best_cell = ci
                    best_c_opts = c_opts
                    if tot == 1:
                        break
            if best_cell != -1:
                for pi, idx in best_c_opts:
                    chosen[pi] = idx
                    bt(occ | cands[pi][idx][5], empty_mask, rem_pieces_mask ^ (1 << pi), rem_empty)
                    chosen[pi] = -1
                if rem_empty > 0:
                    bt(occ, empty_mask | (1 << best_cell), rem_pieces_mask, rem_empty - 1)
                return

        for idx in best_p_opts:
            chosen[best_piece] = idx
            bt(occ | cands[best_piece][idx][5], empty_mask, rem_pieces_mask ^ (1 << best_piece), rem_empty)
            chosen[best_piece] = -1

    bt(fixed_mask, 0, (1 << n_items) - 1, k_empty)
    return ([] if aborted else sols), nodes, min_c


def _no_touch_opt(a: _LayoutOpt, b: _LayoutOpt) -> bool:
    return all(max(abs(x1 - x2), abs(y1 - y2)) >= 2 for x1, y1 in a[4] for x2, y2 in b[4])


def _ortho_opt(a: _LayoutOpt, b: _LayoutOpt) -> bool:
    return any(abs(x1 - x2) + abs(y1 - y2) == 1 for x1, y1 in a[4] for x2, y2 in b[4])


def _not_above_opt(hot: _LayoutOpt, sens: _LayoutOpt) -> bool:
    return all(not (sx == hx and sy > hy) for hx, hy in hot[4] for sx, sy in sens[4])


def _not_right_of_opt(src: _LayoutOpt, dst: _LayoutOpt) -> bool:
    return all(not (dy == sy and dx > sx) for sx, sy in src[4] for dx, dy in dst[4])


def backplane(rng: Random, i: int) -> Task:
    """Multi-rule 7x6 control-panel backplane layout: 7 irregular polyominoes with thermal, EMI & wiring-channel rules."""
    gw, gh = 7, 6
    cell = 60.0
    inset = 6.0
    sizes = [5, 5, 5, 5, 4, 4, 4]
    names = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]
    roles = {
        "C1": "C1 VFD",
        "C2": "C2 XFMR",
        "C3": "C3 PLC",
        "C4": "C4 BRKR",
        "C5": "C5 PSU",
        "C6": "C6 CONT",
        "C7": "C7 RLY",
    }
    while True:
        gland = (rng.choice(range(1, gw - 1)), 0)
        stud1 = (rng.randint(1, gw - 2), rng.randint(1, gh - 2))
        stud2 = (rng.randint(1, gw - 2), rng.randint(1, gh - 2))
        bus = (rng.randint(1, gw - 2), rng.choice([gh - 2, gh - 1]))
        fixed = {gland, stud1, stud2}
        if len(fixed | {bus}) < 4 or abs(stud1[0] - stud2[0]) + abs(stud1[1] - stud2[1]) < 2:
            continue
        aisle = _make_varied_aisle(rng, gw, gh, fixed, gland, 7)
        if not aisle:
            continue
        occ = frozenset((x, y) for x in range(gw) for y in range(gh)) - fixed - aisle
        parts = nesting.split(rng, occ, sizes)
        if not parts:
            continue
        walkable = aisle | {gland}
        if not all(any((x + dx, y + dy) in walkable for x, y in p for dx, dy in nesting.SIDES) for p in parts):
            continue
        shapes = [nesting.home(list(p)) for p in parts]
        if len({nesting.kind(s) for s in shapes}) != len(shapes):
            continue
        if any((len({x for x, _ in s}) == 1 or len({y for _, y in s}) == 1) and len(s) >= 4 for s in shapes):
            continue
        if any(len({nesting.turned(s, q) for q in range(4)}) < 2 for s in shapes):
            continue
        pmap = dict(zip(names, parts, strict=True))
        bus_c = [m for m, p in pmap.items() if any(abs(x - bus[0]) + abs(y - bus[1]) <= 1 for x, y in p)]
        top_c = [m for m, p in pmap.items() if any(y == gh - 1 for _, y in p)]
        if not bus_c or not top_c:
            continue
        c_bus = rng.choice(bus_c)
        top_rem = [m for m in top_c if m != c_bus]
        if not top_rem:
            continue
        c_top = rng.choice(top_rem)
        th_p = [
            (ma, mb)
            for ma in names
            for mb in names
            if ma != mb
            and ({x for x, _ in pmap[ma]} & {x for x, _ in pmap[mb]})
            and all(not (sx == hx and sy > hy) for hx, hy in pmap[ma] for sx, sy in pmap[mb])
        ]
        emi_p: list[tuple[str, str]] = []
        adj_p: list[tuple[str, str]] = []
        for a_i in range(len(names)):
            for b_i in range(a_i + 1, len(names)):
                ma, mb = names[a_i], names[b_i]
                pa, pb = pmap[ma], pmap[mb]
                if all(max(abs(x1 - x2), abs(y1 - y2)) >= 2 for x1, y1 in pa for x2, y2 in pb):
                    emi_p.append((ma, mb))
                elif any(abs(x1 - x2) + abs(y1 - y2) == 1 for x1, y1 in pa for x2, y2 in pb):
                    adj_p.append((ma, mb))
        if len(th_p) < 2 or len(emi_p) < 2 or len(adj_p) < 2:
            continue
        chosen_th = rng.sample(th_p, 2)
        chosen_emi = rng.sample(emi_p, 2)
        chosen_adj = rng.sample(adj_p, 2)

        def u_ok(name: str, cells: tuple[tuple[int, int], ...], cb: str = c_bus, ct: str = c_top, bpt: tuple[int, int] = bus) -> bool:
            if name == cb:
                return any(abs(x - bpt[0]) + abs(y - bpt[1]) <= 1 for x, y in cells)
            if name == ct:
                return any(y == gh - 1 for _, y in cells)
            return True

        rules: list[tuple[str, str, Callable[[_LayoutOpt, _LayoutOpt], bool]]] = [
            *((a, b, _not_above_opt) for a, b in chosen_th),
            *((a, b, _no_touch_opt) for a, b in chosen_emi),
            *((a, b, _ortho_opt) for a, b in chosen_adj),
        ]
        items = [(names[k], _poly_rotations(list(shapes[k]))) for k in range(len(parts))]
        sols, nodes, min_c = _solve_layout_csp(gw, gh, fixed, gland, items, u_ok, rules, max_nodes=45000)
        if len(sols) == 1 and min_c >= 10 and nodes >= 2000:
            break

    start: list[Step] = []
    bp_w, bp_h = gw * cell, gh * cell
    start += [
        {"cmd": "rectang", "p1": [-18.0, -18.0], "p2": [bp_w + 18.0, bp_h + 18.0]},
        {"cmd": "rectang", "p1": [0.0, 0.0], "p2": [bp_w, bp_h]},
        {"cmd": "rectang", "p1": [-28.0, 70.0], "p2": [-18.0, 110.0]},
        {"cmd": "rectang", "p1": [-28.0, 250.0], "p2": [-18.0, 290.0]},
        {"cmd": "rectang", "p1": [bp_w + 18.0, 160.0], "p2": [bp_w + 30.0, 200.0]},
    ]
    for k in range(1, gw):
        start.append({"cmd": "line", "points": [[k * cell, 0.0], [k * cell, bp_h]]})
    for k in range(1, gh):
        start.append({"cmd": "line", "points": [[0.0, k * cell], [bp_w, k * cell]]})
    for k in range(gw):
        start.append({"cmd": "text", "at": [k * cell + 25.0, -34.0], "height": 11.0, "text": str(k)})
    for k in range(gh):
        start.append({"cmd": "text", "at": [-44.0, k * cell + 24.0], "height": 11.0, "text": str(k)})
    start.append({"cmd": "text", "at": [68.0, bp_h + 28.0], "height": 13.0, "text": "BACKPLANE (60 MM BAYS)"})

    gx, gy = gland[0] * cell, gland[1] * cell
    start += [
        {"cmd": "rectang", "p1": [gx + 8.0, gy + 8.0], "p2": [gx + cell - 8.0, gy + cell - 8.0]},
        {"cmd": "circle", "center": [gx + 20.0, gy + 20.0], "radius": 5.0},
        {"cmd": "circle", "center": [gx + 40.0, gy + 20.0], "radius": 5.0},
        {"cmd": "text", "at": [gx + 10.0, gy + 34.0], "height": 8.5, "text": "ENTRY"},
    ]
    for stx, sty in (stud1, stud2):
        sx, sy = stx * cell, sty * cell
        start += [
            {"cmd": "rectang", "p1": [sx + 10.0, sy + 10.0], "p2": [sx + cell - 10.0, sy + cell - 10.0]},
            {"cmd": "circle", "center": [sx + cell / 2, sy + 20.0], "radius": 5.0},
            {"cmd": "text", "at": [sx + 13.0, sy + 34.0], "height": 8.5, "text": "STUD"},
        ]
    bx, by = bus[0] * cell, bus[1] * cell
    start += [
        {"cmd": "circle", "center": [bx + cell / 2, by + cell / 2], "radius": 18.0},
        {"cmd": "circle", "center": [bx + cell / 2, by + cell / 2], "radius": 11.0},
        {"cmd": "text", "at": [bx + 17.0, by + 26.0], "height": 8.5, "text": "BUS"},
    ]

    # Spacious 3x3 staging tray (pitch 280 mm >= 4.6*cell so any 4- or 5-bay polyomino rotates in place with zero overlap)
    tray_x0 = bp_w + 90.0
    pitch_x, pitch_y = 285.0, 290.0
    slot_coords = [
        (tray_x0 + (idx % 3) * pitch_x, bp_h - 230.0 - (idx // 3) * pitch_y) for idx in range(len(names))
    ]
    start.append({"cmd": "text", "at": [tray_x0, bp_h + 70.0], "height": 13.0, "text": "STAGING TRAY (ROTATE 90 DEG, NO FLIP)"})

    lies_right = set(rng.sample(names, 3))  # 3 aligned + 4 rotated = 55 oracle actions (<= 60 of max_steps=100)
    steps: list[Step] = []
    other_way: list[Step] = []
    erase_ids: list[str] = []
    all_pts: list[tuple[float, float]] = [(-50.0, -45.0), (bp_w + 35.0, bp_h + 95.0)]

    for idx, name in enumerate(names):
        sx, sy = slot_coords[idx]
        target_cells = pmap[name]
        target_home = nesting.home(list(target_cells))
        tx = min(x for x, _ in target_cells)
        ty = min(y for _, y in target_cells)
        if name in lies_right:
            quarters = 0
        else:
            quarters = rng.choice([q for q in (1, 2, 3) if nesting.turned(target_home, q) != target_home])
        lying = nesting.turned(target_home, quarters)
        back_deg = ((4 - quarters) % 4) * 90.0
        poly = _inset_poly(lying, cell, inset)
        w0 = max(x for x, _ in lying) + 1
        h0 = max(y for _, y in lying) + 1
        piv_loc = (w0 * cell / 2, h0 * cell / 2)
        piv_w = (sx + piv_loc[0], sy + piv_loc[1])
        w_poly = [(sx + x, sy + y) for x, y in poly]
        all_pts += w_poly
        start.append({"id": name, "cmd": "pline", "closed": True, "vertices": [[*p] for p in w_poly]})
        start.append({"cmd": "text", "at": [sx + 4.0, sy + h0 * cell + 8.0], "height": 10.0, "text": roles[name]})

        rot_corners = []
        for cx, cy in lying:
            for ox_c in (cx * cell, (cx + 1) * cell):
                for oy_c in (cy * cell, (cy + 1) * cell):
                    q = _rot((ox_c - piv_loc[0], oy_c - piv_loc[1]), back_deg)
                    rot_corners.append((piv_w[0] + q[0], piv_w[1] + q[1]))
        dx = tx * cell - min(p[0] for p in rot_corners)
        dy = ty * cell - min(p[1] for p in rot_corners)
        if back_deg != 0.0:
            rot_poly_w = [
                (
                    piv_w[0] + _rot((x - piv_loc[0], y - piv_loc[1]), back_deg)[0],
                    piv_w[1] + _rot((x - piv_loc[0], y - piv_loc[1]), back_deg)[1],
                )
                for x, y in poly
            ]
            all_pts += rot_poly_w
            steps.append({"cmd": "rotate", "handles": [f"@{name}"], "base": [*piv_w], "angle": back_deg})
        steps.append({"cmd": "move", "handles": [f"@{name}"], "delta": [dx, dy]})

        goal_poly = [[*p] for p in _inset_poly(target_cells, cell, inset)]
        other_way.append({"cmd": "pline", "closed": True, "vertices": goal_poly})
        erase_ids.append(f"@{name}")
    other_way.append({"cmd": "erase", "handles": erase_ids})

    xs, ys = [p[0] for p in all_pts], [p[1] for p in all_pts]
    rules_text = (
        "(1) No assembly may overlap another assembly, ENTRY, or either STUD (assemblies may occupy or touch BUS). "
        f"(2) {c_bus} must either occupy BUS or share a bay edge with BUS. "
        f"(3) {c_top} must touch the top edge (at least one bay in row {gh - 1}). "
        f"(4) Thermal convection: no bay of {chosen_th[0][1]} may sit directly above any bay of {chosen_th[0][0]}, "
        f"and no bay of {chosen_th[1][1]} may sit directly above any bay of {chosen_th[1][0]} (same column with a higher row number). "
        f"(5) EMI clearance: {chosen_emi[0][0]} and {chosen_emi[0][1]} must not touch (not even at a corner), "
        f"and {chosen_emi[1][0]} and {chosen_emi[1][1]} must not touch (not even at a corner). "
        f"(6) Wiring adjacency: {chosen_adj[0][0]} must share a bay edge with {chosen_adj[0][1]}, "
        f"and {chosen_adj[1][0]} must share a bay edge with {chosen_adj[1][1]}. "
        "(7) Wiring channel: starting from ENTRY and stepping horizontally or vertically through empty bays "
        "(not occupied by any assembly or STUD), the reachable channel (ENTRY together with all empty bays "
        "connected to it) must touch every assembly C1 through C7 along at least one bay edge."
    )
    return Task(
        id=f"backplane-{i}",
        template="backplane",
        kind="long",
        prompt="Place all seven electrical assemblies (C1 through C7) from the staging tray on the right onto "
        f"the {gw}x{gh} backplane grid on the left (each bay is 60x60 mm, columns 0 to {gw - 1} left-to-right and "
        f"rows 0 to {gh - 1} bottom-to-top). Any assembly may be rotated in 90-degree steps in the plane, but must "
        "NOT be mirror-flipped or resized. Align each assembly onto its grid bays so every outer edge stays inset "
        "6 mm from the bay lines (every assembly is already drawn with that 6 mm inset). Leave no copies in the "
        "staging tray, and leave the enclosure, grid, fixed features, and all labels untouched. There is exactly "
        "one layout satisfying all of the following engineering rules at once: " + rules_text,
        view=around(min(xs) - 18.0, min(ys) - 18.0, max(xs) + 20.0, max(ys) + 20.0),
        start=start,
        steps=steps,
        other_ways=[other_way],
        max_steps=100,
        mode="controls",
    )


def workshop(rng: Random, i: int) -> Task:
    """Multi-rule 7x6 CNC workshop floor layout: 7 irregular polyomino machines with isolation, workflow & aisle rules."""
    gw, gh = 7, 6
    cell = 1000.0
    inset = 100.0
    sizes = [5, 5, 5, 5, 4, 4, 4]
    names = ["M1", "M2", "M3", "M4", "M5", "M6", "M7"]
    roles = {
        "M1": "M1 MILL",
        "M2": "M2 LATHE",
        "M3": "M3 CMM",
        "M4": "M4 PRESS",
        "M5": "M5 WELD",
        "M6": "M6 SAW",
        "M7": "M7 WASH",
    }
    while True:
        door = (rng.choice(range(1, gw - 1)), 0)
        col = (rng.randint(1, gw - 2), rng.randint(1, gh - 2))
        elec = (gw - 1, rng.randint(1, gh - 2))
        power = (rng.randint(1, gw - 2), rng.choice([gh - 2, gh - 1]))
        fixed = {door, col, elec}
        if len(fixed | {power}) < 4:
            continue
        aisle = _make_varied_aisle(rng, gw, gh, fixed, door, 7)
        if not aisle:
            continue
        occ = frozenset((x, y) for x in range(gw) for y in range(gh)) - fixed - aisle
        parts = nesting.split(rng, occ, sizes)
        if not parts:
            continue
        walkable = aisle | {door}
        if not all(any((x + dx, y + dy) in walkable for x, y in p for dx, dy in nesting.SIDES) for p in parts):
            continue
        shapes = [nesting.home(list(p)) for p in parts]
        if len({nesting.kind(s) for s in shapes}) != len(shapes):
            continue
        if any((len({x for x, _ in s}) == 1 or len({y for _, y in s}) == 1) and len(s) >= 4 for s in shapes):
            continue
        if any(len({nesting.turned(s, q) for q in range(4)}) < 2 for s in shapes):
            continue
        pmap = dict(zip(names, parts, strict=True))
        top_c = [m for m, p in pmap.items() if any(y == gh - 1 for _, y in p)]
        pwr_c = [m for m, p in pmap.items() if any(abs(x - power[0]) + abs(y - power[1]) <= 1 for x, y in p)]
        if not top_c or not pwr_c:
            continue
        m_top = rng.choice(top_c)
        pwr_rem = [m for m in pwr_c if m != m_top]
        if not pwr_rem:
            continue
        m_pwr = rng.choice(pwr_rem)
        hz_p = [
            (ma, mb)
            for ma in names
            for mb in names
            if ma != mb
            and ({y for _, y in pmap[ma]} & {y for _, y in pmap[mb]})
            and all(not (dy == sy and dx > sx) for sx, sy in pmap[ma] for dx, dy in pmap[mb])
        ]
        nt_p: list[tuple[str, str]] = []
        ot_p: list[tuple[str, str]] = []
        for a_i in range(len(names)):
            for b_i in range(a_i + 1, len(names)):
                ma, mb = names[a_i], names[b_i]
                pa, pb = pmap[ma], pmap[mb]
                if all(max(abs(x1 - x2), abs(y1 - y2)) >= 2 for x1, y1 in pa for x2, y2 in pb):
                    nt_p.append((ma, mb))
                elif {ma, mb} != {m_top, m_pwr} and any(
                    abs(x1 - x2) + abs(y1 - y2) == 1 for x1, y1 in pa for x2, y2 in pb
                ):
                    ot_p.append((ma, mb))
        if len(hz_p) < 2 or len(nt_p) < 2 or len(ot_p) < 2:
            continue
        chosen_hz = rng.sample(hz_p, 2)
        chosen_nt = rng.sample(nt_p, 2)
        chosen_ot = rng.sample(ot_p, 2)

        def u_ok(name: str, cells: tuple[tuple[int, int], ...], mt: str = m_top, mp: str = m_pwr, ppt: tuple[int, int] = power) -> bool:
            if name == mt:
                return any(y == gh - 1 for _, y in cells)
            if name == mp:
                return any(abs(x - ppt[0]) + abs(y - ppt[1]) <= 1 for x, y in cells)
            return True

        rules: list[tuple[str, str, Callable[[_LayoutOpt, _LayoutOpt], bool]]] = [
            *((a, b, _not_right_of_opt) for a, b in chosen_hz),
            *((a, b, _no_touch_opt) for a, b in chosen_nt),
            *((a, b, _ortho_opt) for a, b in chosen_ot),
        ]
        items = [(names[k], _poly_rotations(list(shapes[k]))) for k in range(len(parts))]
        sols, nodes, min_c = _solve_layout_csp(gw, gh, fixed, door, items, u_ok, rules, max_nodes=45000)
        if len(sols) == 1 and min_c >= 10 and nodes >= 6000:
            break

    start: list[Step] = []
    fw, fh = gw * cell, gh * cell
    start += [
        {"cmd": "rectang", "p1": [-220.0, -220.0], "p2": [fw + 220.0, fh + 220.0]},
        {"cmd": "rectang", "p1": [0.0, 0.0], "p2": [fw, fh]},
    ]
    for k in range(1, gw):
        start.append({"cmd": "line", "points": [[k * cell, 0.0], [k * cell, fh]]})
    for k in range(1, gh):
        start.append({"cmd": "line", "points": [[0.0, k * cell], [fw, k * cell]]})
    for k in range(gw):
        start.append({"cmd": "text", "at": [k * cell + 420.0, -480.0], "height": 180.0, "text": str(k)})
    for k in range(gh):
        start.append({"cmd": "text", "at": [-640.0, k * cell + 400.0], "height": 180.0, "text": str(k)})
    start.append({"cmd": "text", "at": [1100.0, fh + 380.0], "height": 220.0, "text": "WORKSHOP FLOOR (1000 MM BAYS)"})

    dx_d, dy_d = door[0] * cell, door[1] * cell
    mid_arc = (dx_d + 850.0 * math.cos(math.pi / 4), dy_d + 850.0 * math.sin(math.pi / 4))
    start += [
        {"cmd": "line", "points": [[dx_d + 60.0, dy_d], [dx_d + 60.0, dy_d + 850.0]]},
        {"cmd": "arc", "p1": [dx_d + 910.0, dy_d], "p2": [mid_arc[0] + 60.0, mid_arc[1]], "p3": [dx_d + 60.0, dy_d + 850.0]},
        {"cmd": "text", "at": [dx_d + 180.0, dy_d + 360.0], "height": 150.0, "text": "DOOR"},
    ]
    cx_c, cy_c = col[0] * cell, col[1] * cell
    start += [
        {"cmd": "rectang", "p1": [cx_c + 120.0, cy_c + 120.0], "p2": [cx_c + cell - 120.0, cy_c + cell - 120.0]},
        {"cmd": "line", "points": [[cx_c + 120.0, cy_c + 120.0], [cx_c + cell - 120.0, cy_c + cell - 120.0]]},
        {"cmd": "text", "at": [cx_c + 240.0, cy_c + 440.0], "height": 150.0, "text": "COL"},
    ]
    ex_e, ey_e = elec[0] * cell, elec[1] * cell
    start += [
        {"cmd": "rectang", "p1": [ex_e + 120.0, ey_e + 120.0], "p2": [ex_e + cell - 120.0, ey_e + cell - 120.0]},
        {"cmd": "text", "at": [ex_e + 200.0, ey_e + 420.0], "height": 150.0, "text": "ELEC"},
    ]
    px_p, py_p = power[0] * cell, power[1] * cell
    start += [
        {"cmd": "circle", "center": [px_p + cell / 2, py_p + cell / 2], "radius": 280.0},
        {"cmd": "circle", "center": [px_p + cell / 2, py_p + cell / 2], "radius": 180.0},
        {"cmd": "text", "at": [px_p + 250.0, py_p + 430.0], "height": 150.0, "text": "PWR"},
    ]

    tray_x0 = fw + 1500.0
    pitch_x, pitch_y = 4750.0, 4800.0
    slot_coords = [
        (tray_x0 + (idx % 3) * pitch_x, fh - 3800.0 - (idx // 3) * pitch_y) for idx in range(len(names))
    ]
    start.append({"cmd": "text", "at": [tray_x0, fh + 1150.0], "height": 220.0, "text": "STAGING AREA (ROTATE 90 DEG, NO FLIP)"})

    lies_right = set(rng.sample(names, 3))
    steps: list[Step] = []
    other_way: list[Step] = []
    erase_ids: list[str] = []
    all_pts: list[tuple[float, float]] = [(-680.0, -560.0), (fw + 260.0, fh + 1500.0)]

    for idx, name in enumerate(names):
        sx, sy = slot_coords[idx]
        target_cells = pmap[name]
        target_home = nesting.home(list(target_cells))
        tx = min(x for x, _ in target_cells)
        ty = min(y for _, y in target_cells)
        if name in lies_right:
            quarters = 0
        else:
            quarters = rng.choice([q for q in (1, 2, 3) if nesting.turned(target_home, q) != target_home])
        lying = nesting.turned(target_home, quarters)
        back_deg = ((4 - quarters) % 4) * 90.0
        poly = _inset_poly(lying, cell, inset)
        w0 = max(x for x, _ in lying) + 1
        h0 = max(y for _, y in lying) + 1
        piv_loc = (w0 * cell / 2, h0 * cell / 2)
        piv_w = (sx + piv_loc[0], sy + piv_loc[1])
        w_poly = [(sx + x, sy + y) for x, y in poly]
        all_pts += w_poly
        start.append({"id": name, "cmd": "pline", "closed": True, "vertices": [[*p] for p in w_poly]})
        start.append({"cmd": "text", "at": [sx + 80.0, sy + h0 * cell + 140.0], "height": 165.0, "text": roles[name]})

        rot_corners = []
        for cx, cy in lying:
            for ox_c in (cx * cell, (cx + 1) * cell):
                for oy_c in (cy * cell, (cy + 1) * cell):
                    q = _rot((ox_c - piv_loc[0], oy_c - piv_loc[1]), back_deg)
                    rot_corners.append((piv_w[0] + q[0], piv_w[1] + q[1]))
        dx = tx * cell - min(p[0] for p in rot_corners)
        dy = ty * cell - min(p[1] for p in rot_corners)
        if back_deg != 0.0:
            rot_poly_w = [
                (
                    piv_w[0] + _rot((x - piv_loc[0], y - piv_loc[1]), back_deg)[0],
                    piv_w[1] + _rot((x - piv_loc[0], y - piv_loc[1]), back_deg)[1],
                )
                for x, y in poly
            ]
            all_pts += rot_poly_w
            steps.append({"cmd": "rotate", "handles": [f"@{name}"], "base": [*piv_w], "angle": back_deg})
        steps.append({"cmd": "move", "handles": [f"@{name}"], "delta": [dx, dy]})

        goal_poly = [[*p] for p in _inset_poly(target_cells, cell, inset)]
        other_way.append({"cmd": "pline", "closed": True, "vertices": goal_poly})
        erase_ids.append(f"@{name}")
    other_way.append({"cmd": "erase", "handles": erase_ids})

    xs, ys = [p[0] for p in all_pts], [p[1] for p in all_pts]
    rules_text = (
        "(1) No machine may overlap another machine, DOOR, COL, or ELEC (machines may occupy or touch PWR). "
        f"(2) {m_top} must touch the top wall (at least one bay in row {gh - 1}). "
        f"(3) {m_pwr} must either occupy PWR or share a bay edge with PWR. "
        f"(4) Horizontal discharge clearance: no bay of {chosen_hz[0][1]} may sit directly to the right of any bay of {chosen_hz[0][0]}, "
        f"and no bay of {chosen_hz[1][1]} may sit directly to the right of any bay of {chosen_hz[1][0]} (same row with a higher column number). "
        f"(5) Isolation: {chosen_nt[0][0]} and {chosen_nt[0][1]} must not touch (not even at a corner), "
        f"and {chosen_nt[1][0]} and {chosen_nt[1][1]} must not touch (not even at a corner). "
        f"(6) Workflow adjacency: {chosen_ot[0][0]} must share a bay edge with {chosen_ot[0][1]}, "
        f"and {chosen_ot[1][0]} must share a bay edge with {chosen_ot[1][1]}. "
        "(7) Walkable aisle: starting from DOOR and stepping horizontally or vertically through empty bays "
        "(not occupied by any machine, COL, or ELEC), the reachable walkable region (DOOR together with all empty "
        "bays connected to it) must touch every machine M1 through M7 along at least one bay edge."
    )
    return Task(
        id=f"workshop-{i}",
        template="workshop",
        kind="long",
        prompt="Place all seven machines (M1 through M7) from the staging area on the right onto the "
        f"{gw}x{gh} workshop floor grid on the left (each bay is 1000x1000 mm, columns 0 to {gw - 1} left-to-right "
        f"and rows 0 to {gh - 1} bottom-to-top). Any machine may be rotated in 90-degree steps in the plane, but "
        "must NOT be mirror-flipped or resized. Align each machine onto its grid bays so every outer edge stays "
        "inset 100 mm from the bay lines (every machine is already drawn with that 100 mm inset). Leave no copies "
        "in the staging area, and leave the walls, grid, fixed features, and all labels untouched. There is exactly "
        "one layout satisfying all of the following rules at once: " + rules_text,
        view=around(min(xs) - 250.0, min(ys) - 250.0, max(xs) + 350.0, max(ys) + 350.0),
        start=start,
        steps=steps,
        other_ways=[other_way],
        max_steps=100,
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
        keyfit,
        manifold,
        backplane,
        workshop,
    )
}
PUBLIC |= scans.PUBLIC | nesting.PUBLIC


def make(template: Template, seed: int, i: int) -> Task:
    # The template's name is part of the seed, so adding a template never changes another one's tasks.
    return template(Random(f"{seed}:{template.__name__}:{i}"), i)

"""The public task templates. Each takes a random generator and returns a task with no goal filled in yet.

Rules for a template: everything graded is in the prompt or visible in the start file, sizes that must be told
apart differ by at least a quarter, and the numbers never repeat a default the app would offer.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from random import Random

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


PUBLIC: dict[str, Template] = {
    f.__name__: f
    for f in (plate, slot, flange, trim, adjust, grid, straggler, match, belt, revisions, keyfit, manifold)
}


def make(template: Template, seed: int, i: int) -> Task:
    # The template's name is part of the seed, so adding a template never changes another one's tasks.
    return template(Random(f"{seed}:{template.__name__}:{i}"), i)

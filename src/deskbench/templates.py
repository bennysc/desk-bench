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


def doorway(rng: Random, i: int) -> Task:
    """Realistic ~180-shape architectural floor plan: widen a doorway and cascade clearances to affected furniture."""
    w_tot, h_tot = 5400.0, 3600.0
    t_ext, t_int = 220.0, 190.0
    # Vertical central hallway: x in [2190, 3010] (820 mm clear width), partitions at [2000..2190] and [3010..3200].
    hx0, hx1 = 2000.0, 2190.0  # left hallway wall
    hx2, hx3 = 3010.0, 3200.0  # right hallway wall
    ym0, ym1 = 1790.0, 1980.0  # horizontal wall dividing upper and lower rooms

    old_w = float(rng.choice([680, 700, 720]))
    new_w = float(rng.choice([880, 900, 920]))
    min_clear = float(rng.choice([110, 120, 130]))
    y_hinge = float(rng.choice([1560, 1590, 1620]))
    y_latch = y_hinge - old_w
    new_latch = y_hinge - new_w

    start: list[Step] = []

    def ln(x1: float, y1: float, x2: float, y2: float, sid: str = "") -> None:
        s: Step = {"cmd": "line", "points": [[x1, y1], [x2, y2]]}
        if sid:
            s["id"] = sid
        start.append(s)

    def box(x0: float, y0: float, x1: float, y1: float, sid: str = "") -> None:
        s: Step = {"cmd": "rectang", "p1": [x0, y0], "p2": [x1, y1]}
        if sid:
            s["id"] = sid
        start.append(s)

    def circ(cx: float, cy: float, r: float) -> None:
        start.append({"cmd": "circle", "center": [cx, cy], "radius": r})

    # --- Exterior double-line walls with 5 windows and 1 entry door (bottom of hallway) ---
    # Bottom wall (y=0 outer, y=220 inner): window left [650..1450], entry door [2260..2940], window right [3750..4550]
    for y in (0.0, t_ext):
        ln(0.0 if y == 0 else t_ext, y, 650.0, y)
        ln(1450.0, y, 2260.0 if y == 0 else hx0, y)
        if y == t_ext:
            ln(hx1, y, 2260.0, y)
            ln(2940.0, y, hx2, y)
            ln(hx3, y, 3750.0, y)
        else:
            ln(2940.0, y, 3750.0, y)
        ln(4550.0, y, w_tot if y == 0 else w_tot - t_ext, y)
    start += _window_steps((650, 0), (1450, 0), t_ext, (0, 1))
    start += _window_steps((3750, 0), (4550, 0), t_ext, (0, 1))
    start += _door_steps((2260, t_ext), 680.0, t_ext, "h", +1, +1)

    # Top wall (y=3600 outer, y=3380 inner): windows [650..1450] and [3750..4550]
    for y in (h_tot, h_tot - t_ext):
        ln(0.0 if y == h_tot else t_ext, y, 650.0, y)
        if y == h_tot:
            ln(1450.0, y, 3750.0, y)
        else:
            ln(1450.0, y, hx0, y)
            ln(hx1, y, hx2, y)
            ln(hx3, y, 3750.0, y)
        ln(4550.0, y, w_tot if y == h_tot else w_tot - t_ext, y)
    start += _window_steps((650, h_tot), (1450, h_tot), t_ext, (0, -1))
    start += _window_steps((3750, h_tot), (4550, h_tot), t_ext, (0, -1))

    # Left exterior wall (x=0 outer, x=220 inner): window in lower-left [650..1350], upper-left [2320..3020]
    for x in (0.0, t_ext):
        ln(x, 0.0 if x == 0 else t_ext, x, 650.0)
        if x == 0:
            ln(x, 1350.0, x, 2320.0)
        else:
            ln(x, 1350.0, x, ym0)
            ln(x, ym1, x, 2320.0)
        ln(x, 3020.0, x, h_tot if x == 0 else h_tot - t_ext)
    start += _window_steps((0, 650), (0, 1350), t_ext, (1, 0))
    start += _window_steps((0, 2320), (0, 3020), t_ext, (1, 0))

    # Right exterior wall (x=5400 outer, x=5180 inner): window upper-right [2320..3020], lower-right [650..1350]
    for x in (w_tot, w_tot - t_ext):
        ln(x, 0.0 if x == w_tot else t_ext, x, 650.0)
        if x == w_tot:
            ln(x, 1350.0, x, 2320.0)
        else:
            ln(x, 1350.0, x, ym0)
            ln(x, ym1, x, 2320.0)
        ln(x, 3020.0, x, h_tot if x == w_tot else h_tot - t_ext)
    start += _window_steps((w_tot, 650), (w_tot, 1350), t_ext, (-1, 0))
    start += _window_steps((w_tot, 2320), (w_tot, 3020), t_ext, (-1, 0))

    # --- Horizontal room dividers (left & right wings) ---
    for y in (ym0, ym1):
        ln(t_ext, y, hx0, y)
        ln(hx3, y, w_tot - t_ext, y)

    # --- Left hallway partition (x=2000, 2190) with 2 doors: lower-left [900..1580], upper-left [2200..2880] ---
    for x in (hx0, hx1):
        ln(x, t_ext, x, 900.0)
        if x == hx0:
            ln(x, 1580.0, x, ym0)
            ln(x, ym1, x, 2200.0)
        else:
            ln(x, 1580.0, x, 2200.0)
        ln(x, 2880.0, x, h_tot - t_ext)
    start += _door_steps((hx0, 1580.0), 680.0, t_int, "v", -1, -1)
    start += _door_steps((hx0, 2200.0), 680.0, t_int, "v", +1, -1)

    # --- Right hallway partition (x=3010, 3200) with upper-right door [2200..2880] and TARGET lower-right door ---
    # Target doorway spans y in [y_latch, y_hinge]; wall below target doorway is tagged for trimming!
    ln(hx2, t_ext, hx2, y_latch, sid="wall_l")
    ln(hx3, t_ext, hx3, y_latch, sid="wall_r")
    ln(hx2, y_hinge, hx2, 2200.0)
    ln(hx3, y_hinge, hx3, ym0)
    ln(hx3, ym1, hx3, 2200.0)
    ln(hx2, 2880.0, hx2, h_tot - t_ext)
    ln(hx3, 2880.0, hx3, h_tot - t_ext)
    start += _door_steps((hx3, 2200.0), 680.0, t_int, "v", +1, +1)
    start += _door_steps((hx3, y_hinge), old_w, t_int, "v", -1, +1, prefix="td")

    # --- Rich realistic furnishings in the 3 untouched rooms (~90 shapes) ---
    # 1. Upper-left Kitchen/Break room (x: 220..2000, y: 1980..3380)
    box(220, 2980, 1820, 3380)  # top counter
    box(220, 2240, 560, 2980)  # left counter
    box(660, 3040, 1080, 3320)  # sink outer
    box(700, 3080, 870, 3280)  # sink basin 1
    box(900, 3080, 1040, 3280)  # sink basin 2
    circ(785, 3180, 24)
    circ(970, 3180, 24)
    box(1220, 3030, 1640, 3330)  # stove
    for sx, sy, sr in ((1320, 3110, 55), (1530, 3110, 65), (1320, 3250, 65), (1530, 3250, 50)):
        circ(sx, sy, sr)
        circ(sx, sy, sr * 0.4)
    box(920, 2120, 1520, 2520)  # break table
    for cx in (1040, 1220, 1400):
        circ(cx, 2620, 75)
        circ(cx, 2040, 75)

    # 2. Lower-left Lounge/Waiting room (x: 220..2000, y: 220..1790)
    box(300, 300, 1340, 680)  # main sofa
    ln(300, 400, 1340, 400)
    ln(640, 400, 640, 680)
    ln(990, 400, 990, 680)
    box(300, 760, 660, 1340)  # side sofa
    ln(400, 760, 400, 1340)
    ln(400, 1050, 660, 1050)
    box(780, 840, 1320, 1240)  # coffee table
    box(840, 900, 1260, 1180)
    circ(1640, 460, 110)  # corner round table
    circ(1640, 460, 40)
    box(1500, 1420, 1880, 1720)  # sideboard

    # 3. Upper-right Conference room (x: 3200..5180, y: 1980..3380)
    box(3660, 2360, 4760, 3000)  # conference table
    box(3740, 2440, 4680, 2920)
    for cx in (3840, 4210, 4580):
        box(cx - 100, 3050, cx + 100, 3230)  # top chairs
        box(cx - 100, 2130, cx + 100, 2310)  # bottom chairs
    box(4830, 2580, 5020, 2780)  # end chair
    box(4920, 2020, 5140, 2420)  # credenza
    # Hallway mat & coat rack
    box(2360, 260, 2860, 520)
    circ(2340, 3220, 70)
    circ(2860, 3220, 70)

    # --- Lower-right Target Office (x: 3200..5180, y: 220..1790) ---
    # 1. Wall Cabinet A against left wall (x: 3200..3500): sits just clear of OLD latch jamb, crowded by NEW latch jamb!
    cab_h = 280.0
    cab_top = y_latch - float(rng.choice([135, 145, 155]))
    cab_bot = cab_top - cab_h
    box(hx3, cab_bot, hx3 + 300.0, cab_top, sid="cab_box")
    ln(hx3, (cab_bot + cab_top) / 2, hx3 + 300.0, (cab_bot + cab_top) / 2, sid="cab_div")
    dy_cab = (new_latch - min_clear) - cab_top  # negative (moves down)

    # 2. Desk directly across the door swing (spanning y_hinge): crowded by enlarged 90-degree swing arc!
    desk_w, desk_h = 380.0, 680.0
    desk_x0 = hx3 + old_w + float(rng.choice([135, 145, 155]))
    desk_y0 = y_hinge - 520.0
    box(desk_x0, desk_y0, desk_x0 + desk_w, desk_y0 + desk_h, sid="desk_box")
    ln(desk_x0 + desk_w / 2, desk_y0 + 100.0, desk_x0 + desk_w / 2, desk_y0 + desk_h - 100.0, sid="desk_div")
    dx_desk = (hx3 + new_w + min_clear) - desk_x0  # positive (moves right)

    # 3. Printer Stand to the right of the Desk: clear before, pushed in a domino cascade when Desk moves right!
    pr_w, pr_h = 260.0, 360.0
    pr_x0 = desk_x0 + desk_w + float(rng.choice([135, 145, 155]))
    pr_y0 = desk_y0 + 160.0
    box(pr_x0, pr_y0, pr_x0 + pr_w, pr_y0 + pr_h, sid="pr_box")
    ln(pr_x0, pr_y0 + pr_h / 2, pr_x0 + pr_w, pr_y0 + pr_h / 2, sid="pr_div")
    new_desk_x1 = desk_x0 + dx_desk + desk_w
    dx_pr = (new_desk_x1 + min_clear) - pr_x0  # positive (moves right)

    # 4. Untouched Bookshelf along bottom-right wall (clear of everything even after edits!)
    box(4160.0, t_ext, 5020.0, t_ext + 260.0)
    ln(4440.0, t_ext, 4440.0, t_ext + 260.0)
    ln(4740.0, t_ext, 4740.0, t_ext + 260.0)

    steps: list[Step] = [
        {"cmd": "move", "handles": ["@td_ljamb"], "delta": [0.0, new_latch - y_latch]},
        {"cmd": "trim", "handle": "@wall_l", "pick": [hx2, (y_latch + new_latch) / 2]},
        {"cmd": "trim", "handle": "@wall_r", "pick": [hx3, (y_latch + new_latch) / 2]},
        {"cmd": "scale", "handles": ["@td_leaf", "@td_arc"], "base": [hx3, y_hinge], "factor": new_w / old_w},
        {"cmd": "move", "handles": ["@cab_box", "@cab_div"], "delta": [0.0, dy_cab]},
        {"cmd": "move", "handles": ["@desk_box", "@desk_div"], "delta": [dx_desk, 0.0]},
        {"cmd": "move", "handles": ["@pr_box", "@pr_div"], "delta": [dx_pr, 0.0]},
    ]
    return Task(
        id=f"doorway-{i}",
        template="doorway",
        kind="long",
        prompt=f"Widen the doorway between the central hallway and the lower-right room to {n(new_w)} mm by moving "
        "its latch (non-hinge) jamb, leaving the hinge jamb where it is. Update the door leaf and its 90-degree "
        "swing arc to match the new width, and trim the wall cleanly to the new opening. Inside the lower-right "
        f"room, every piece of furniture must keep at least {n(min_clear)} mm of clear space from the doorway "
        "jambs, from the door's swing path (including the open door leaf), and from every other piece of furniture "
        "in that room. Move any piece that would be closer than that—straight along its wall or straight away from "
        "what crowds it—by the minimum distance needed, keeping its size and interior lines intact. Leave every "
        "other piece of furniture and every other room untouched.",
        view=around(0.0, 0.0, w_tot, h_tot),
        start=start,
        steps=steps,
    )


def motor_swap(rng: Random, i: int) -> Task:
    """Realistic ~165-shape mechanical drive baseplate: swap to a drawn replacement motor and cascade clearances."""
    bp_x0, bp_x1 = 38.0, 306.0
    bp_y0, bp_y1 = 28.0, 240.0
    y_shaft = float(rng.choice([130, 134, 138]))
    x_pump_tip = float(rng.choice([166, 170, 174]))
    gap_c = float(rng.choice([11, 13, 15]))  # coupling gap between motor shaft tip and pump shaft tip
    x_old_tip = x_pump_tip - gap_c

    # Old motor geometry (body + shaft pointing right, 4 bolt holes)
    l_old, w_old, s_old = 62.0, 52.0, 16.0
    old_x1 = x_old_tip - s_old
    old_x0 = old_x1 - l_old
    old_cx = (old_x0 + old_x1) / 2
    old_dx, old_dy, r_old = 20.0, 17.0, 3.5

    # Replacement motor geometry (wider and longer, larger holes)
    l_new = float(rng.choice([80, 84, 88]))
    w_new = float(rng.choice([72, 76]))
    s_new = float(rng.choice([18, 20]))
    new_dx = float(rng.choice([29, 31]))
    new_dy = float(rng.choice([25, 27]))
    r_new = 5.0

    # Target placement of replacement motor on baseplate (same shaft axis & exact same coupling gap!)
    new_x1 = x_old_tip - s_new
    new_x0 = new_x1 - l_new
    new_cx = (new_x0 + new_x1) / 2

    box_clear = float(rng.choice([14, 16]))
    edge_margin = float(rng.choice([24, 26]))

    start: list[Step] = []

    def ln(x1: float, y1: float, x2: float, y2: float, sid: str = "") -> None:
        s: Step = {"cmd": "line", "points": [[x1, y1], [x2, y2]]}
        if sid:
            s["id"] = sid
        start.append(s)

    def box(x0: float, y0: float, x1: float, y1: float, sid: str = "") -> None:
        s: Step = {"cmd": "rectang", "p1": [x0, y0], "p2": [x1, y1]}
        if sid:
            s["id"] = sid
        start.append(s)

    def circ(cx: float, cy: float, r: float, sid: str = "") -> None:
        s: Step = {"cmd": "circle", "center": [cx, cy], "radius": r}
        if sid:
            s["id"] = sid
        start.append(s)

    def motor_outline(cx: float, cy: float, length: float, width: float, shaft_len: float, shaft_r: float = 5.0) -> list[tuple[float, float]]:  # fmt: skip
        """Closed polyline for motor body with integral protruding shaft on the +X side."""
        x0, x1 = cx - length / 2, cx + length / 2
        y0, y1 = cy - width / 2, cy + width / 2
        return [
            (x0, y0),
            (x1, y0),
            (x1, cy - shaft_r),
            (x1 + shaft_len, cy - shaft_r),
            (x1 + shaft_len, cy + shaft_r),
            (x1, cy + shaft_r),
            (x1, y1),
            (x0, y1),
        ]

    # --- Baseplate outer boundary (4 separate lines so left edge moves & top/bottom extend cleanly) ---
    ln(bp_x0, bp_y0, bp_x0, bp_y1, sid="bp_l")
    ln(bp_x1, bp_y0, bp_x1, bp_y1)
    ln(bp_x0, bp_y1, bp_x1, bp_y1, sid="bp_t")
    ln(bp_x0, bp_y0, bp_x1, bp_y0, sid="bp_b")

    # 6 baseplate anchor bolts (2 left corners move with left edge; 4 right/mid stay fixed)
    anc_off = 15.0
    circ(bp_x0 + anc_off, bp_y1 - anc_off, 5.0, sid="anc_tl")
    circ(bp_x0 + anc_off, bp_y0 + anc_off, 5.0, sid="anc_bl")
    for ax in ((bp_x0 + bp_x1) / 2 + 12.0, bp_x1 - anc_off):
        circ(ax, bp_y1 - anc_off, 5.0)
        circ(ax, bp_y0 + anc_off, 5.0)

    # --- Detailed Driven Pump / Gearbox on the right half of baseplate (~80 shapes) ---
    # Coupling hub & pump shaft extending left to x_pump_tip
    box(x_pump_tip, y_shaft - 5.0, x_pump_tip + 22.0, y_shaft + 5.0)  # pump shaft
    box(x_pump_tip + 8.0, y_shaft - 12.0, x_pump_tip + 18.0, y_shaft + 12.0)  # coupling hub
    box(x_pump_tip + 22.0, y_shaft - 20.0, x_pump_tip + 40.0, y_shaft + 20.0)  # bearing block
    # Pump main housing + 9 cooling fins
    px0, px1 = x_pump_tip + 40.0, x_pump_tip + 106.0
    py0, py1 = y_shaft - 38.0, y_shaft + 38.0
    box(px0, py0, px1, py1)
    for k in range(1, 10):
        fy = py0 + k * (py1 - py0) / 10
        ln(px0 + 6.0, fy, px1 - 6.0, fy)
    # 4 pump mounting feet + bolt holes
    for fx in (px0 + 12.0, px1 - 12.0):
        for fy in (py0 - 10.0, py1 + 10.0):
            box(fx - 8.0, fy - 7.0, fx + 8.0, fy + 7.0)
            circ(fx, fy, 3.5)
    # Top discharge flange & 6 bolts
    box(px0 + 16.0, py1 + 18.0, px1 - 16.0, py1 + 30.0)
    for k in range(6):
        circ(px0 + 20.0 + k * 6.5, py1 + 24.0, 1.8)
    # Protective coupling guard outline & louvers
    box(x_pump_tip - 3.0, y_shaft - 26.0, x_pump_tip + 21.0, y_shaft + 26.0)
    for k in range(1, 5):
        ln(x_pump_tip, y_shaft - 26.0 + k * 10.4, x_pump_tip + 18.0, y_shaft - 26.0 + k * 10.4)
    # Stiffening rib pockets & nameplate on baseplate
    box(195.0, bp_y0 + 12.0, 275.0, bp_y0 + 26.0)
    box(200.0, bp_y0 + 15.0, 270.0, bp_y0 + 23.0)
    box(205.0, bp_y1 - 28.0, 275.0, bp_y1 - 12.0)  # nameplate
    for nx in (209.0, 271.0):
        for ny in (bp_y1 - 24.0, bp_y1 - 16.0):
            circ(nx, ny, 1.5)
    # Alignment dowel pins with crosshairs
    for dx_p, dy_p in ((180.0, bp_y0 + 20.0), (180.0, bp_y1 - 20.0)):
        circ(dx_p, dy_p, 3.0)
        ln(dx_p - 5.0, dy_p, dx_p + 5.0, dy_p)
        ln(dx_p, dy_p - 5.0, dx_p, dy_p + 5.0)

    # --- Current Motor mounted on left side of baseplate (5 entities: body+shaft polyline + 4 bolt holes) ---
    old_poly = motor_outline(old_cx, y_shaft, l_old, w_old, s_old)
    start.append({"id": "old_m", "cmd": "pline", "closed": True, "vertices": [[*p] for p in old_poly]})
    old_holes = [(old_cx + sx * old_dx, y_shaft + sy * old_dy) for sx in (-1, 1) for sy in (-1, 1)]
    for k, (hx, hy) in enumerate(old_holes):
        circ(hx, hy, r_old, sid=f"om{k}")

    # --- Two plate accessories: Junction Box above (CROWDED by wider motor!) & Sensor Bracket below (CLEAR!) ---
    jb_w, jb_h = 52.0, 26.0
    jb_x0 = old_cx - jb_w / 2
    jb_y0 = y_shaft + w_old / 2 + box_clear + 2.0  # clear of old motor, violated by wider new motor!
    box(jb_x0, jb_y0, jb_x0 + jb_w, jb_y0 + jb_h, sid="jb_box")
    circ(jb_x0 + 12.0, jb_y0 + jb_h / 2, 3.5, sid="jb_h0")
    circ(jb_x0 + jb_w - 12.0, jb_y0 + jb_h / 2, 3.5, sid="jb_h1")
    dy_jb = (y_shaft + w_new / 2 + box_clear) - jb_y0  # positive (moves up)

    # Sensor bracket below motor (remains >= box_clear even after wider replacement motor -> untouched!)
    sb_y1 = y_shaft - w_new / 2 - box_clear - 6.0
    box(old_cx - 22.0, sb_y1 - 20.0, old_cx + 22.0, sb_y1)
    circ(old_cx - 12.0, sb_y1 - 10.0, 3.0)
    circ(old_cx + 12.0, sb_y1 - 10.0, 3.0)

    # --- Reference Detail Box on the right (contains Replacement Motor rotated 180 deg, shaft pointing left!) ---
    ref_x0, ref_x1 = 336.0, 466.0
    ref_y0, ref_y1 = 38.0, 236.0
    box(ref_x0, ref_y0, ref_x1, ref_y1)
    box(ref_x0 + 4.0, ref_y0 + 4.0, ref_x1 - 4.0, ref_y1 - 4.0)
    # Title block cells inside bottom of reference box (~20 shapes)
    ln(ref_x0 + 4.0, ref_y0 + 34.0, ref_x1 - 4.0, ref_y0 + 34.0)
    ln(ref_x0 + 4.0, ref_y0 + 19.0, ref_x1 - 4.0, ref_y0 + 19.0)
    ln(ref_x0 + 52.0, ref_y0 + 4.0, ref_x0 + 52.0, ref_y0 + 34.0)
    ln(ref_x0 + 92.0, ref_y0 + 4.0, ref_x0 + 92.0, ref_y0 + 34.0)

    # Replacement motor in reference box: shaft points LEFT (180 deg rotated relative to mounted orientation)
    ref_cx, ref_cy = (ref_x0 + ref_x1) / 2 + 8.0, (ref_y0 + 34.0 + ref_y1) / 2
    new_poly_local = motor_outline(0.0, 0.0, l_new, w_new, s_new)
    ref_poly = [(ref_cx - p[0], ref_cy - p[1]) for p in new_poly_local]
    start.append({"id": "new_m", "cmd": "pline", "closed": True, "vertices": [[*p] for p in ref_poly]})
    ref_holes = [(ref_cx - sx * new_dx, ref_cy - sy * new_dy) for sx in (-1, 1) for sy in (-1, 1)]
    for k, (hx, hy) in enumerate(ref_holes):
        circ(hx, hy, r_new, sid=f"nm{k}")

    # Left baseplate edge extension needed so new motor's left bolt holes stay >= edge_margin from left edge
    new_left_hole_x = new_cx - new_dx
    new_bp_x0 = new_left_hole_x - edge_margin
    dx_edge = new_bp_x0 - bp_x0  # negative (extends left)

    steps: list[Step] = [
        {"cmd": "erase", "handles": ["@old_m", "@om0", "@om1", "@om2", "@om3"]},
        {"cmd": "move", "handles": ["@jb_box", "@jb_h0", "@jb_h1"], "delta": [0.0, dy_jb]},
        {
            "id": "cm",
            "cmd": "copy",
            "handles": ["@new_m", "@nm0", "@nm1", "@nm2", "@nm3"],
            "delta": [new_cx - ref_cx, y_shaft - ref_cy],
        },
        {"cmd": "rotate", "handles": ["@cm"], "base": [new_cx, y_shaft], "angle": 180.0},
        {"cmd": "move", "handles": ["@bp_l", "@anc_tl", "@anc_bl"], "delta": [dx_edge, 0.0]},
        {"cmd": "extend", "handle": "@bp_t", "pick": [bp_x0 + 15.0, bp_y1]},
        {"cmd": "extend", "handle": "@bp_b", "pick": [bp_x0 + 15.0, bp_y0]},
    ]
    return Task(
        id=f"motor_swap-{i}",
        template="motor_swap",
        kind="long",
        prompt="The drive baseplate on the left holds an existing motor coupled to the pump on its right. Replace "
        "that motor (its outline and four mounting holes) with the larger replacement motor shown in the framed "
        "reference box on the right—keeping the reference box drawing intact. Orient the replacement motor so its "
        "shaft points right, coaxially aligned with the pump shaft, with the exact same gap between the motor shaft "
        "tip and the pump shaft tip as the old motor had. Then fix every clearance affected on the baseplate: "
        f"(1) every mounted accessory (with its holes) must stay at least {n(box_clear)} mm clear of the new "
        "motor's outer body—shift any crowded accessory straight away from the shaft axis by the minimum distance "
        f"needed; (2) every motor mounting hole centre must stay at least {n(edge_margin)} mm inside the outer edge "
        "of the baseplate—if the left edge is too close, extend the baseplate's left edge outward by the minimum "
        "distance needed and move the two left corner anchor holes by the same distance so their offset from the "
        "left edge stays unchanged. Leave everything else untouched.",
        view=around(min(bp_x0, new_bp_x0) - 6.0, bp_y0 - 6.0, ref_x1 + 6.0, bp_y1 + 6.0),
        start=start,
        steps=steps,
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
        doorway,
        motor_swap,
    )
}


def make(template: Template, seed: int, i: int) -> Task:
    # The template's name is part of the seed, so adding a template never changes another one's tasks.
    return template(Random(f"{seed}:{template.__name__}:{i}"), i)

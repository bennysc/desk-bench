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
    """Realistic ~190-shape labelled architectural floor plan (needs_view=True): widen a doorway and cascade clearances."""
    w_tot, h_tot = 5400.0, 3600.0
    t_ext, t_int = 200.0, 120.0  # realistic 200 mm exterior and 120 mm interior partition walls
    # Vertical central hallway: x in [2120, 3080] (960 mm clear width), partitions at [2000..2120] and [3080..3200].
    hx0, hx1 = 2000.0, 2120.0  # left hallway wall
    hx2, hx3 = 3080.0, 3200.0  # right hallway wall
    ym0, ym1 = 1820.0, 1940.0  # horizontal wall dividing upper and lower rooms

    old_w = float(rng.choice([680, 700, 720]))
    new_w = float(rng.choice([880, 900, 920]))
    min_clear = float(rng.choice([110, 120, 130]))
    y_hinge = float(rng.choice([1580, 1610, 1640]))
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

    # --- Exterior double-line walls with 6 windows and 1 entry door (bottom of hallway) ---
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

    # --- Horizontal room dividers ---
    for y in (ym0, ym1):
        ln(t_ext, y, hx0, y)
        ln(hx3, y, w_tot - t_ext, y)

    # --- Left hallway partition (x=2000, 2120) with 2 doors ---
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

    # --- Right hallway partition (x=3080, 3200) with upper-right door and TARGET OFFICE 2 door ---
    ln(hx2, t_ext, hx2, y_latch, sid="wall_l")
    ln(hx3, t_ext, hx3, y_latch, sid="wall_r")
    ln(hx2, y_hinge, hx2, 2200.0)
    ln(hx3, y_hinge, hx3, ym0)
    ln(hx3, ym1, hx3, 2200.0)
    ln(hx2, 2880.0, hx2, h_tot - t_ext)
    ln(hx3, 2880.0, hx3, h_tot - t_ext)
    start += _door_steps((hx3, 2200.0), 680.0, t_int, "v", +1, +1)
    start += _door_steps((hx3, y_hinge), old_w, t_int, "v", -1, +1, prefix="td")

    # --- Furnishings in the 3 untouched rooms (~95 shapes) ---
    # Kitchen (upper-left)
    box(200, 3000, 1820, 3400)
    box(200, 2240, 560, 3000)
    box(660, 3060, 1080, 3340)
    box(700, 3100, 870, 3300)
    box(900, 3100, 1040, 3300)
    circ(785, 3200, 24)
    circ(970, 3200, 24)
    box(1220, 3050, 1640, 3350)
    for sx, sy, sr in ((1320, 3130, 55), (1530, 3130, 65), (1320, 3270, 65), (1530, 3270, 50)):
        circ(sx, sy, sr)
        circ(sx, sy, sr * 0.4)
    box(920, 2120, 1520, 2520)
    for cx in (1040, 1220, 1400):
        circ(cx, 2620, 75)
        circ(cx, 2040, 75)

    # Lounge (lower-left)
    box(300, 300, 1340, 680)
    ln(300, 400, 1340, 400)
    ln(640, 400, 640, 680)
    ln(990, 400, 990, 680)
    box(300, 760, 660, 1340)
    ln(400, 760, 400, 1340)
    ln(400, 1050, 660, 1050)
    box(780, 840, 1320, 1240)
    box(840, 900, 1260, 1180)
    circ(1640, 460, 110)
    circ(1640, 460, 40)
    box(1500, 1420, 1880, 1740)

    # Conference (upper-right)
    box(3660, 2360, 4760, 3000)
    box(3740, 2440, 4680, 2920)
    for cx in (3840, 4210, 4580):
        box(cx - 100, 3050, cx + 100, 3230)
        box(cx - 100, 2130, cx + 100, 2310)
    box(4830, 2580, 5020, 2780)
    box(4920, 2020, 5140, 2420)
    # Hallway mat & plants
    box(2360, 260, 2860, 520)
    circ(2340, 3220, 70)
    circ(2860, 3220, 70)

    # --- Room labels (stay unchanged) ---
    start += [
        {"cmd": "text", "at": [840, 2740], "height": 95, "text": "KITCHEN"},
        {"cmd": "text", "at": [860, 1520], "height": 95, "text": "LOUNGE"},
        {"cmd": "text", "at": [2300, 1780], "height": 95, "text": "HALLWAY"},
        {"cmd": "text", "at": [3780, 2630], "height": 95, "text": "CONFERENCE"},
        {"cmd": "text", "at": [3960, 600], "height": 95, "text": "OFFICE 2"},
    ]

    # --- OFFICE 2 (lower-right: x in [3200, 5200], y in [200, 1820]) ---
    # 1. Wall Cabinet against left wall: clear of OLD latch jamb, crowded by NEW latch jamb!
    cab_h = 280.0
    cab_top = y_latch - float(rng.choice([135, 145, 155]))
    cab_bot = cab_top - cab_h
    box(hx3, cab_bot, hx3 + 300.0, cab_top, sid="cab_box")
    ln(hx3, (cab_bot + cab_top) / 2, hx3 + 300.0, (cab_bot + cab_top) / 2, sid="cab_div")
    dy_cab = (new_latch - min_clear) - cab_top  # negative (moves down)

    # 2. Desk across the door swing: crowded by enlarged 90-degree swing arc!
    desk_w, desk_h = 380.0, 680.0
    desk_x0 = hx3 + old_w + float(rng.choice([135, 145, 155]))
    desk_y0 = y_hinge - 520.0
    box(desk_x0, desk_y0, desk_x0 + desk_w, desk_y0 + desk_h, sid="desk_box")
    ln(desk_x0 + desk_w / 2, desk_y0 + 100.0, desk_x0 + desk_w / 2, desk_y0 + desk_h - 100.0, sid="desk_div")
    dx_desk = (hx3 + new_w + min_clear) - desk_x0  # positive (moves right)

    # 3. Printer Stand to the right of the Desk: domino-pushed when Desk shifts right!
    pr_w, pr_h = 260.0, 360.0
    pr_x0 = desk_x0 + desk_w + float(rng.choice([135, 145, 155]))
    pr_y0 = desk_y0 + 160.0
    box(pr_x0, pr_y0, pr_x0 + pr_w, pr_y0 + pr_h, sid="pr_box")
    ln(pr_x0, pr_y0 + pr_h / 2, pr_x0 + pr_w, pr_y0 + pr_h / 2, sid="pr_div")
    new_desk_x1 = desk_x0 + dx_desk + desk_w
    dx_pr = (new_desk_x1 + min_clear) - pr_x0

    # 4. Untouched Bookshelf along bottom-right wall (clear of everything even after edits)
    box(4160.0, t_ext, 5040.0, t_ext + 260.0)
    ln(4450.0, t_ext, 4450.0, t_ext + 260.0)
    ln(4750.0, t_ext, 4750.0, t_ext + 260.0)

    zoom_box = around(hx2 - 120.0, t_ext - 40.0, w_tot - t_ext + 60.0, ym0 + 40.0)
    steps: list[Step] = [
        {"cmd": "view", "p1": zoom_box[0], "p2": zoom_box[1]},
        {"cmd": "move", "handles": ["@cab_box", "@cab_div"], "delta": [0.0, dy_cab]},
        {"cmd": "move", "handles": ["@td_ljamb"], "delta": [0.0, new_latch - y_latch]},
        {"cmd": "trim", "handle": "@wall_l", "pick": [hx2, (y_latch + new_latch) / 2]},
        {"cmd": "trim", "handle": "@wall_r", "pick": [hx3, (y_latch + new_latch) / 2]},
        {"cmd": "scale", "handles": ["@td_leaf", "@td_arc"], "base": [hx3, y_hinge], "factor": new_w / old_w},
        {"cmd": "move", "handles": ["@desk_box", "@desk_div"], "delta": [dx_desk, 0.0]},
        {"cmd": "move", "handles": ["@pr_box", "@pr_div"], "delta": [dx_pr, 0.0]},
    ]
    # Second independent route: erase and redraw the wall faces, latch jamb, door leaf and 3-point swing arc directly.
    ang_m = math.atan2(-1.0, 1.0)
    other_way: list[Step] = [
        {"cmd": "erase", "handles": ["@td_ljamb", "@wall_l", "@wall_r", "@td_leaf", "@td_arc"]},
        {"cmd": "line", "points": [[hx2, t_ext], [hx2, new_latch]]},
        {"cmd": "line", "points": [[hx3, t_ext], [hx3, new_latch]]},
        {"cmd": "line", "points": [[hx2, new_latch], [hx3, new_latch]]},
        {"cmd": "line", "points": [[hx3, y_hinge], [hx3 + new_w, y_hinge]]},
        {
            "cmd": "arc",
            "p1": [hx3, new_latch],
            "p2": [hx3 + new_w * math.cos(ang_m), y_hinge + new_w * math.sin(ang_m)],
            "p3": [hx3 + new_w, y_hinge],
        },
        {"cmd": "move", "handles": ["@cab_box", "@cab_div"], "delta": [0.0, dy_cab]},
        {"cmd": "move", "handles": ["@desk_box", "@desk_div"], "delta": [dx_desk, 0.0]},
        {"cmd": "move", "handles": ["@pr_box", "@pr_div"], "delta": [dx_pr, 0.0]},
    ]
    return Task(
        id=f"doorway-{i}",
        template="doorway",
        kind="long",
        prompt=f"Widen the doorway between HALLWAY and OFFICE 2 to {n(new_w)} mm by moving its latch (non-hinge) "
        "jamb, leaving the hinge jamb where it is. Update the door leaf and its 90-degree swing arc to match, "
        f"and trim the wall cleanly to the new opening. Inside OFFICE 2, every piece of furniture must keep at "
        f"least {n(min_clear)} mm of clear space from the doorway jambs, from the door's swing path (including the "
        "open door leaf), and from every other piece of furniture in that room. Move any piece that would be "
        "closer than that—straight along its wall or straight away from what crowds it—by the minimum distance "
        "needed, keeping its size and interior lines intact. Leave every other piece of furniture, every label, "
        "and every other room untouched.",
        view=around(0.0, 0.0, w_tot, h_tot),
        start=start,
        steps=steps,
        other_ways=[other_way],
        needs_view=True,
    )


def motor_swap(rng: Random, i: int) -> Task:
    """Realistic ~175-shape mechanical drive baseplate (needs_view=True): swap to a drawn replacement motor."""
    bp_x1 = 326.0
    bp_y0, bp_y1 = 36.0, 260.0
    y_shaft = float(rng.choice([144, 148, 152]))
    x_pump_tip = float(rng.choice([184, 188, 192]))
    gap_c = float(rng.choice([11, 13, 15]))
    x_old_tip = x_pump_tip - gap_c

    # Old motor geometry
    l_old, w_old, s_old = 62.0, 52.0, 16.0
    old_x1 = x_old_tip - s_old
    old_x0 = old_x1 - l_old
    old_cx = (old_x0 + old_x1) / 2
    old_dx, old_dy, r_old = 20.0, 17.0, 3.5

    # Replacement motor geometry (wider and longer, larger holes)
    l_new = float(rng.choice([84, 88, 92]))
    w_new = float(rng.choice([72, 76]))
    s_new = float(rng.choice([18, 20]))
    new_dx = float(rng.choice([30, 32]))
    new_dy = float(rng.choice([25, 27]))
    r_new = 5.0

    new_x1 = x_old_tip - s_new
    new_x0 = new_x1 - l_new
    new_cx = (new_x0 + new_x1) / 2

    box_clear = float(rng.choice([14, 16]))
    edge_margin = float(rng.choice([24, 26]))

    # Position initial left baseplate edge so old motor satisfies edge_margin, while new motor violates it by 15..23 mm.
    old_left_hole_x = old_cx - old_dx
    bp_x0 = old_left_hole_x - edge_margin - float(rng.choice([4.0, 6.0]))
    new_left_hole_x = new_cx - new_dx
    new_bp_x0 = new_left_hole_x - edge_margin
    dx_edge = new_bp_x0 - bp_x0  # strictly negative (extends left)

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

    # --- Drawing sheet border & title block (520 x 320 mm sheet) ---
    sh_x0, sh_y0, sh_x1, sh_y1 = 0.0, 0.0, 520.0, 320.0
    box(sh_x0, sh_y0, sh_x1, sh_y1)
    box(sh_x0 + 8.0, sh_y0 + 8.0, sh_x1 - 8.0, sh_y1 - 8.0)

    # --- Baseplate outer boundary (4 separate lines) ---
    ln(bp_x0, bp_y0, bp_x0, bp_y1, sid="bp_l")
    ln(bp_x1, bp_y0, bp_x1, bp_y1)
    ln(bp_x0, bp_y1, bp_x1, bp_y1, sid="bp_t")
    ln(bp_x0, bp_y0, bp_x1, bp_y0, sid="bp_b")

    # 6 anchor bolts (2 left corners move with bp_l)
    anc_off = 15.0
    circ(bp_x0 + anc_off, bp_y1 - anc_off, 5.0, sid="anc_tl")
    circ(bp_x0 + anc_off, bp_y0 + anc_off, 5.0, sid="anc_bl")
    for ax in ((bp_x0 + bp_x1) / 2 + 16.0, bp_x1 - anc_off):
        circ(ax, bp_y1 - anc_off, 5.0)
        circ(ax, bp_y0 + anc_off, 5.0)

    # --- Detailed Driven Pump / Gearbox on the right half of baseplate ---
    box(x_pump_tip, y_shaft - 5.0, x_pump_tip + 22.0, y_shaft + 5.0)
    box(x_pump_tip + 8.0, y_shaft - 12.0, x_pump_tip + 18.0, y_shaft + 12.0)
    box(x_pump_tip + 22.0, y_shaft - 20.0, x_pump_tip + 40.0, y_shaft + 20.0)
    px0, px1 = x_pump_tip + 40.0, x_pump_tip + 106.0
    py0, py1 = y_shaft - 38.0, y_shaft + 38.0
    box(px0, py0, px1, py1)
    for k in range(1, 10):
        fy = py0 + k * (py1 - py0) / 10
        ln(px0 + 6.0, fy, px1 - 6.0, fy)
    for fx in (px0 + 12.0, px1 - 12.0):
        for fy in (py0 - 10.0, py1 + 10.0):
            box(fx - 8.0, fy - 7.0, fx + 8.0, fy + 7.0)
            circ(fx, fy, 3.5)
    box(px0 + 16.0, py1 + 18.0, px1 - 16.0, py1 + 30.0)
    for k in range(6):
        circ(px0 + 20.0 + k * 6.5, py1 + 24.0, 1.8)
    box(x_pump_tip - 3.0, y_shaft - 26.0, x_pump_tip + 21.0, y_shaft + 26.0)
    for k in range(1, 5):
        ln(x_pump_tip, y_shaft - 26.0 + k * 10.4, x_pump_tip + 18.0, y_shaft - 26.0 + k * 10.4)
    box(212.0, bp_y0 + 12.0, 292.0, bp_y0 + 26.0)
    box(217.0, bp_y0 + 15.0, 287.0, bp_y0 + 23.0)
    box(222.0, bp_y1 - 28.0, 292.0, bp_y1 - 12.0)
    for nx in (226.0, 288.0):
        for ny in (bp_y1 - 24.0, bp_y1 - 16.0):
            circ(nx, ny, 1.5)
    for dx_p, dy_p in ((198.0, bp_y0 + 20.0), (198.0, bp_y1 - 20.0)):
        circ(dx_p, dy_p, 3.0)
        ln(dx_p - 5.0, dy_p, dx_p + 5.0, dy_p)
        ln(dx_p, dy_p - 5.0, dx_p, dy_p + 5.0)

    # --- Current Motor mounted on baseplate ---
    old_poly = motor_outline(old_cx, y_shaft, l_old, w_old, s_old)
    start.append({"id": "old_m", "cmd": "pline", "closed": True, "vertices": [[*p] for p in old_poly]})
    old_holes = [(old_cx + sx * old_dx, y_shaft + sy * old_dy) for sx in (-1, 1) for sy in (-1, 1)]
    for k, (hx, hy) in enumerate(old_holes):
        circ(hx, hy, r_old, sid=f"om{k}")

    # --- Junction Box above (CROWDED by wider motor! Slim box with small glands requires zooming to select) ---
    jb_w, jb_h = 52.0, 14.0
    jb_x0 = old_cx - jb_w / 2
    jb_y0 = y_shaft + w_old / 2 + box_clear + 2.0
    box(jb_x0, jb_y0, jb_x0 + jb_w, jb_y0 + jb_h, sid="jb_box")
    circ(jb_x0 + 8.0, jb_y0 + jb_h / 2, 1.8, sid="jb_h0")
    circ(jb_x0 + jb_w - 8.0, jb_y0 + jb_h / 2, 1.8, sid="jb_h1")
    dy_jb = (y_shaft + w_new / 2 + box_clear) - jb_y0

    # --- Sensor bracket below (stays clear even with larger motor -> untouched) ---
    sb_y1 = y_shaft - w_new / 2 - box_clear - 6.0
    box(old_cx - 22.0, sb_y1 - 20.0, old_cx + 22.0, sb_y1)
    circ(old_cx - 12.0, sb_y1 - 10.0, 3.0)
    circ(old_cx + 12.0, sb_y1 - 10.0, 3.0)

    # --- Reference Detail Box on right (Replacement Motor rotated 180 deg, shaft pointing left) ---
    ref_x0, ref_x1 = 358.0, 502.0
    ref_y0, ref_y1 = 44.0, 276.0
    box(ref_x0, ref_y0, ref_x1, ref_y1)
    box(ref_x0 + 4.0, ref_y0 + 4.0, ref_x1 - 4.0, ref_y1 - 4.0)
    ln(ref_x0 + 4.0, ref_y0 + 38.0, ref_x1 - 4.0, ref_y0 + 38.0)
    ln(ref_x0 + 4.0, ref_y0 + 20.0, ref_x1 - 4.0, ref_y0 + 20.0)
    ln(ref_x0 + 56.0, ref_y0 + 4.0, ref_x0 + 56.0, ref_y0 + 38.0)
    ln(ref_x0 + 100.0, ref_y0 + 4.0, ref_x0 + 100.0, ref_y0 + 38.0)

    ref_cx, ref_cy = (ref_x0 + ref_x1) / 2 + 8.0, (ref_y0 + 38.0 + ref_y1) / 2
    new_poly_local = motor_outline(0.0, 0.0, l_new, w_new, s_new)
    ref_poly = [(ref_cx - p[0], ref_cy - p[1]) for p in new_poly_local]
    start.append({"id": "new_m", "cmd": "pline", "closed": True, "vertices": [[*p] for p in ref_poly]})
    ref_holes = [(ref_cx - sx * new_dx, ref_cy - sy * new_dy) for sx in (-1, 1) for sy in (-1, 1)]
    for k, (hx, hy) in enumerate(ref_holes):
        circ(hx, hy, r_new, sid=f"nm{k}")

    # Labels on untouched areas
    start += [
        {"cmd": "text", "at": [46, 282], "height": 9, "text": "DRIVE BASEPLATE ASSY"},
        {"cmd": "text", "at": [232, 200], "height": 7, "text": "PUMP"},
        {"cmd": "text", "at": [368, 256], "height": 7, "text": "NEW MOTOR (REF)"},
        {"cmd": "text", "at": [366, 52], "height": 6, "text": "SCALE 1:1  MM"},
    ]

    zoom_left = around(new_bp_x0 - 14.0, bp_y0 - 42.0, old_x1 + 28.0, bp_y1 + 12.0)
    full_view = around(sh_x0, sh_y0, sh_x1, sh_y1)
    steps: list[Step] = [
        {"cmd": "view", "p1": zoom_left[0], "p2": zoom_left[1]},
        {"cmd": "erase", "handles": ["@old_m", "@om0", "@om1", "@om2", "@om3"]},
        {"cmd": "move", "handles": ["@jb_box", "@jb_h0", "@jb_h1"], "delta": [0.0, dy_jb]},
        {"cmd": "move", "handles": ["@bp_l", "@anc_tl", "@anc_bl"], "delta": [dx_edge, 0.0]},
        {"cmd": "extend", "handle": "@bp_t", "pick": [bp_x0 + 15.0, bp_y1]},
        {"cmd": "extend", "handle": "@bp_b", "pick": [bp_x0 + 15.0, bp_y0]},
        {"cmd": "view", "p1": full_view[0], "p2": full_view[1]},
        {
            "id": "cm",
            "cmd": "copy",
            "handles": ["@new_m", "@nm0", "@nm1", "@nm2", "@nm3"],
            "delta": [new_cx - ref_cx, y_shaft - ref_cy],
        },
        {"cmd": "rotate", "handles": ["@cm"], "base": [new_cx, y_shaft], "angle": 180.0},
    ]
    # Second independent route: draw new motor & extended plate edges directly instead of copy/rotate/extend.
    final_poly = motor_outline(new_cx, y_shaft, l_new, w_new, s_new)
    final_holes = [(new_cx + sx * new_dx, y_shaft + sy * new_dy) for sx in (-1, 1) for sy in (-1, 1)]
    other_way: list[Step] = [
        {"cmd": "erase", "handles": ["@old_m", "@om0", "@om1", "@om2", "@om3", "@bp_l", "@bp_t", "@bp_b"]},
        {"cmd": "pline", "closed": True, "vertices": [[*p] for p in final_poly]},
        *({"cmd": "circle", "center": [*p], "radius": r_new} for p in final_holes),
        {"cmd": "move", "handles": ["@jb_box", "@jb_h0", "@jb_h1"], "delta": [0.0, dy_jb]},
        {"cmd": "move", "handles": ["@anc_tl", "@anc_bl"], "delta": [dx_edge, 0.0]},
        {"cmd": "line", "points": [[new_bp_x0, bp_y0], [new_bp_x0, bp_y1]]},
        {"cmd": "line", "points": [[new_bp_x0, bp_y1], [bp_x1, bp_y1]]},
        {"cmd": "line", "points": [[new_bp_x0, bp_y0], [bp_x1, bp_y0]]},
    ]
    return Task(
        id=f"motor_swap-{i}",
        template="motor_swap",
        kind="long",
        prompt="The drive baseplate on the left holds an existing motor coupled to the pump on its right. Replace "
        "that motor (its outline and four mounting holes) with the larger replacement motor shown in the framed "
        "NEW MOTOR (REF) box on the right—leaving the reference box intact. Orient the replacement motor so its "
        "shaft points right, coaxially aligned with the pump shaft, with the exact same gap between the motor shaft "
        "tip and the pump shaft tip as the old motor had. Then fix every clearance affected on the baseplate: "
        f"(1) every mounted accessory (with its holes) must stay at least {n(box_clear)} mm clear of the new "
        "motor's outer body—shift any crowded accessory straight away from the shaft axis by the minimum distance "
        f"needed; (2) every motor mounting hole centre must stay at least {n(edge_margin)} mm inside the outer edge "
        "of the baseplate—if the left edge is too close, extend the baseplate's left edge outward by the minimum "
        "distance needed and move the two left corner anchor holes by the same distance so their offset from the "
        "left edge stays unchanged. Leave everything else untouched.",
        view=around(sh_x0, sh_y0, sh_x1, sh_y1),
        start=start,
        steps=steps,
        other_ways=[other_way],
        needs_view=True,
    )


def panel_rev(rng: Random, i: int) -> Task:
    """Realistic ~210-shape industrial control panel layout (needs_view=True): fan upgrade cascading to duct, rail & lamps."""
    sh_w, sh_h = 800.0, 600.0
    # Enclosure & inner sub-panel plate on left
    ex0, ey0, ex1, ey1 = 18.0, 24.0, 566.0, 564.0
    px0, py0, px1, py1 = 44.0, 50.0, 540.0, 538.0

    # Old fan cutout in upper-left of inner sub-panel
    old_pitch = float(rng.choice([70, 74]))
    old_bore_r = 34.0
    old_screw_r = 2.2
    m_left = float(rng.choice([28, 32]))
    m_top = float(rng.choice([28, 32]))
    old_fx = px0 + m_left + old_pitch / 2
    old_fy = py1 - m_top - old_pitch / 2

    # Replacement fan cutout (shown in reference box on right): larger bore, wider pitch, larger screws
    new_pitch = float(rng.choice([102, 108, 114]))
    new_bore_r = 50.0
    new_screw_r = 3.0
    # Same top & left mounting-hole-centre margins from inner sub-panel edges!
    new_fx = px0 + m_left + new_pitch / 2
    new_fy = py1 - m_top - new_pitch / 2

    duct_gap = float(rng.choice([18, 22]))
    lamp_gap = float(rng.choice([20, 24]))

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

    # Outer sheet & enclosure + sub-panel + 4 studs + hinges + latch
    box(0.0, 0.0, sh_w, sh_h)
    box(ex0, ey0, ex1, ey1)
    box(px0, py0, px1, py1)
    for sx in (px0 + 10.0, px1 - 10.0):
        for sy in (py0 + 10.0, py1 - 10.0):
            circ(sx, sy, 4.0)
    # Hinges on left, latch on right
    for hy in (140.0, 440.0):
        box(ex0 - 10.0, hy - 20.0, ex0, hy + 20.0)
    box(ex1, 274.0, ex1 + 12.0, 314.0)
    circ(ex1 + 6.0, 294.0, 3.0)

    # --- Old cooling fan cutout (5 entities: bore + 4 small corner screw holes) ---
    circ(old_fx, old_fy, old_bore_r, sid="of_bore")
    for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        circ(old_fx + sx * old_pitch / 2, old_fy + sy * old_pitch / 2, old_screw_r, sid=f"of_{k}")

    # --- Vertical wire duct right of fan (CROWDED by larger fan!) ---
    old_fan_right = old_fx + old_pitch / 2 + old_screw_r
    new_fan_right = new_fx + new_pitch / 2 + new_screw_r
    dv_w = 28.0
    dv_x0 = old_fan_right + duct_gap + float(rng.choice([4.0, 6.0]))  # valid before, crowded by new fan!
    dv_y0, dv_y1 = 306.0, py1 - 18.0
    box(dv_x0, dv_y0, dv_x0 + dv_w, dv_y1, sid="dv_box")
    circ(dv_x0 + dv_w / 2, dv_y0 + 18.0, 3.0, sid="dv_h0")
    circ(dv_x0 + dv_w / 2, dv_y1 - 18.0, 3.0, sid="dv_h1")
    dx_duct = (new_fan_right + duct_gap) - dv_x0  # positive (moves right)

    # --- Upper DIN rail to the right of vertical wire duct (must keep exact original gap from duct's right edge!) ---
    rail_gap = float(rng.choice([16.0, 18.0, 20.0]))
    r1_x0 = dv_x0 + dv_w + rail_gap
    r1_x1 = px1 - 24.0
    r1_y0, r1_y1 = 414.0, 449.0  # standard 35 mm DIN rail!
    ln(r1_x0, r1_y0, r1_x1, r1_y0, sid="r1_b")
    ln(r1_x0, r1_y1, r1_x1, r1_y1, sid="r1_t")
    ln(r1_x0, r1_y0, r1_x0, r1_y1, sid="r1_l")
    ln(r1_x1, r1_y0, r1_x1, r1_y1)
    # 5 modular breakers/relays on the right half of Upper DIN rail (clear of left end trimming -> untouched!)
    mod_x = r1_x1 - 235.0
    for mw in (36.0, 36.0, 44.0, 44.0, 52.0):
        box(mod_x, r1_y0 - 24.0, mod_x + mw, r1_y1 + 24.0)
        for tx in (mod_x + 9.0, mod_x + mw - 9.0):
            circ(tx, r1_y1 + 14.0, 3.0)
            circ(tx, r1_y0 - 14.0, 3.0)
        mod_x += mw + 4.0

    # --- Row of 3 pilot indicator lamps below the fan (CROWDED by larger fan!) ---
    old_fan_bot = old_fy - old_pitch / 2 - old_screw_r
    new_fan_bot = new_fy - new_pitch / 2 - new_screw_r
    lp_h = 34.0
    lp_y1 = old_fan_bot - lamp_gap - float(rng.choice([4.0, 6.0]))  # valid before, crowded by new fan!
    lp_y0 = lp_y1 - lp_h
    lp_x0, lp_x1 = px0 + 20.0, px0 + 136.0
    box(lp_x0, lp_y0, lp_x1, lp_y1, sid="lp_bar")
    for k in range(3):
        circ(lp_x0 + 22.0 + k * 36.0, (lp_y0 + lp_y1) / 2, 8.0, sid=f"lp_{k}")
    dy_lamp = (new_fan_bot - lamp_gap) - lp_y1  # negative (moves down)

    # --- Rich untouched lower panel details (~120 shapes: slotted horizontal ducts, lower DIN rail + modules) ---
    for dy0 in (242.0, 66.0):
        box(px0 + 18.0, dy0, px1 - 18.0, dy0 + 26.0)
        for fx in range(int(px0 + 30), int(px1 - 26), 16):
            ln(float(fx), dy0, float(fx), dy0 + 8.0)
            ln(float(fx), dy0 + 18.0, float(fx), dy0 + 26.0)
    # Lower DIN rail + 6 terminal/PSU modules
    r2_y0, r2_y1 = 150.0, 185.0
    box(px0 + 24.0, r2_y0, px1 - 24.0, r2_y1)
    mx = px0 + 44.0
    for mw in (68.0, 56.0, 48.0, 48.0, 54.0, 66.0):
        box(mx, r2_y0 - 26.0, mx + mw, r2_y1 + 26.0)
        for tx in (mx + 10.0, mx + mw / 2, mx + mw - 10.0):
            circ(tx, r2_y1 + 15.0, 3.0)
            circ(tx, r2_y0 - 15.0, 3.0)
        mx += mw + 12.0

    # --- Reference Box on the right: NEW FAN F2 ---
    rf_x0, rf_y0, rf_x1, rf_y1 = 594.0, 260.0, 778.0, 564.0
    box(rf_x0, rf_y0, rf_x1, rf_y1)
    box(rf_x0 + 4.0, rf_y0 + 4.0, rf_x1 - 4.0, rf_y1 - 4.0)
    rf_cx, rf_cy = (rf_x0 + rf_x1) / 2, (rf_y0 + rf_y1) / 2 - 12.0
    circ(rf_cx, rf_cy, new_bore_r, sid="nf_bore")
    for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        circ(rf_cx + sx * new_pitch / 2, rf_cy + sy * new_pitch / 2, new_screw_r, sid=f"nf_{k}")

    # Title block in bottom-right corner
    tb_x0, tb_y0, tb_x1, tb_y1 = 594.0, 24.0, 778.0, 224.0
    box(tb_x0, tb_y0, tb_x1, tb_y1)
    for ty in (64.0, 104.0, 144.0, 184.0):
        ln(tb_x0, ty, tb_x1, ty)
    ln(tb_x0 + 84.0, tb_y0, tb_x0 + 84.0, 144.0)

    start += [
        {"cmd": "text", "at": [44, 574], "height": 12, "text": "CONTROL PANEL CP-04"},
        {"cmd": "text", "at": [616, 538], "height": 11, "text": "NEW FAN F2 (REF)"},
        {"cmd": "text", "at": [612, 198], "height": 9, "text": "REV C - BACKPLANE"},
        {"cmd": "text", "at": [612, 158], "height": 8, "text": "UNITS: MM"},
        {"cmd": "text", "at": [420, 492], "height": 9, "text": "RAIL R1"},
        {"cmd": "text", "at": [420, 218], "height": 9, "text": "RAIL R2"},
    ]

    zoom_ul = around(px0 - 12.0, min(lp_y0 + dy_lamp, dv_y0) - 55.0, r1_x0 + dx_duct + 55.0, py1 + 14.0)
    zoom_ref = around(rf_x0 - 6.0, rf_y0 - 6.0, rf_x1 + 6.0, rf_y1 + 6.0)
    steps: list[Step] = [
        {"cmd": "view", "p1": zoom_ul[0], "p2": zoom_ul[1]},
        {"cmd": "erase", "handles": ["@of_bore", "@of_0", "@of_1", "@of_2", "@of_3"]},
        {"cmd": "move", "handles": ["@r1_l"], "delta": [dx_duct, 0.0]},
        {"cmd": "trim", "handle": "@r1_t", "pick": [r1_x0 + dx_duct / 2, r1_y1]},
        {"cmd": "trim", "handle": "@r1_b", "pick": [r1_x0 + dx_duct / 2, r1_y0]},
        {"cmd": "move", "handles": ["@dv_box", "@dv_h0", "@dv_h1"], "delta": [dx_duct, 0.0]},
        {"cmd": "move", "handles": ["@lp_bar", "@lp_0", "@lp_1", "@lp_2"], "delta": [0.0, dy_lamp]},
        {"cmd": "view", "p1": zoom_ref[0], "p2": zoom_ref[1]},
        {
            "cmd": "copy",
            "handles": ["@nf_bore", "@nf_0", "@nf_1", "@nf_2", "@nf_3"],
            "delta": [new_fx - rf_cx, new_fy - rf_cy],
        },
    ]
    # Second independent route: draw new fan circles and shortened rail directly instead of copy/trim.
    other_way: list[Step] = [
        {"cmd": "erase", "handles": ["@of_bore", "@of_0", "@of_1", "@of_2", "@of_3", "@r1_t", "@r1_b", "@r1_l"]},
        {"cmd": "circle", "center": [new_fx, new_fy], "radius": new_bore_r},
        *(
            {"cmd": "circle", "center": [new_fx + sx * new_pitch / 2, new_fy + sy * new_pitch / 2], "radius": new_screw_r}
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ),
        {"cmd": "move", "handles": ["@dv_box", "@dv_h0", "@dv_h1"], "delta": [dx_duct, 0.0]},
        {"cmd": "line", "points": [[r1_x0 + dx_duct, r1_y0], [r1_x1, r1_y0]]},
        {"cmd": "line", "points": [[r1_x0 + dx_duct, r1_y1], [r1_x1, r1_y1]]},
        {"cmd": "line", "points": [[r1_x0 + dx_duct, r1_y0], [r1_x0 + dx_duct, r1_y1]]},
        {"cmd": "move", "handles": ["@lp_bar", "@lp_0", "@lp_1", "@lp_2"], "delta": [0.0, dy_lamp]},
    ]
    return Task(
        id=f"panel_rev-{i}",
        template="panel_rev",
        kind="long",
        prompt="Upgrade the cooling fan cutout in the upper-left corner of CONTROL PANEL CP-04 (its central circular "
        "bore and four corner mounting holes) to the larger fan cutout shown in NEW FAN F2 (REF) on the right, "
        "leaving the reference box intact. Position the new fan cutout so its top two mounting hole centres keep "
        "the exact same distance from the top edge of the inner sub-panel, and its left two mounting hole centres "
        "keep the exact same distance from the left edge of the inner sub-panel, as the old fan's mounting holes "
        "had. Then fix every clearance affected on the panel: (1) shift the vertical wire duct to the right of the "
        "fan (with its two mounting holes) straight right by the minimum distance needed so its left edge is at "
        f"least {n(duct_gap)} mm clear of the new fan's bore and mounting holes; (2) shorten the left end of RAIL R1 "
        "(to the right of that duct) so it keeps the exact same gap from the vertical duct's right edge as before, "
        "leaving the rail's right end and all mounted modules untouched; (3) shift the horizontal row of three pilot "
        "lamps below the fan (its plate and all three circles together) straight down by the minimum distance needed "
        f"so its top edge is at least {n(lamp_gap)} mm clear of the new fan's bore and mounting holes. Leave "
        "everything else untouched.",
        view=around(0.0, 0.0, sh_w, sh_h),
        start=start,
        steps=steps,
        other_ways=[other_way],
        needs_view=True,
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
        panel_rev,
    )
}


def make(template: Template, seed: int, i: int) -> Task:
    # The template's name is part of the seed, so adding a template never changes another one's tasks.
    return template(Random(f"{seed}:{template.__name__}:{i}"), i)

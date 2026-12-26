"""The public task templates. Each takes a random generator and returns a task with no goal filled in yet.

Rules for a template: everything graded is in the prompt or visible in the start file, sizes that must be told
apart differ by at least a quarter, and the numbers never repeat a default the app would offer.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from random import Random

from .geometry import circle
from .task import Change, Op, Step, Task

Template = Callable[[Random, int], Task]


def n(v: float) -> str:
    return f"{round(v, 4):g}"


def a_mm(v: float) -> str:
    """ "a 7 mm", but "an 18 mm"."""
    return ("an " if n(v).startswith("8") or n(v) in ("11", "18") else "a ") + n(v) + " mm"


def around(x0: float, y0: float, x1: float, y1: float) -> list[list[float]]:
    """A view that leaves room around the part."""
    m = 0.3 * max(x1 - x0, y1 - y0)
    return [[x0 - m, y0 - m], [x1 + m, y1 + m]]


def gui_circle(x: float, y: float, r: float) -> list[Op]:
    return [["tool", "Circle"], ["say", f"{n(x)},{n(y)}"], ["say", n(r)]]


def gui_move(at: tuple[float, float], dx: float, dy: float) -> list[Op]:
    return [["at", *at], ["tool", "Move"], ["say", "0,0"], ["say", f"{n(dx)},{n(dy)}"]]


def plate(rng: Random, i: int) -> Task:
    w, h = rng.choice([90, 110, 120, 130]), rng.choice([50, 70, 80])
    inset, r, big = rng.choice([9, 11, 12]), rng.choice([2.5, 3.5, 4]), rng.choice([9, 11, 13])
    down = rng.choice([6, 8, 9])
    corners = [(inset, inset), (w - inset, inset), (w - inset, h - inset), (inset, h - inset)]
    holes = [(x, y, r) for x, y in corners] + [(w / 2, h / 2, big)]
    solution: list[Step] = [{"cmd": "rectang", "p1": [0, 0], "p2": [w, h]}]
    solution += [{"cmd": "circle", "center": [x, y], "radius": q} for x, y, q in holes]
    solution[-1]["id"] = "centre"
    gui: list[Op] = [["tool", "Rectangle"], ["say", "0,0"], ["say", f"{w},{h}"]]
    for hole in holes:
        gui += gui_circle(*hole)
    return Task(
        id=f"plate-{i}",
        template="plate",
        kind="long",
        prompt=f"Draw a {w} x {h} mm plate with its lower-left corner at 0,0. Add {a_mm(2 * r)} diameter hole near "
        f"each corner, {inset} mm in from both edges, and {a_mm(2 * big)} diameter hole in the middle of the plate.",
        view=around(0, 0, w, h),
        solution=solution,
        gui=gui,
        change=Change(
            prompt=f"The middle hole needs to be {down} mm lower. Leave everything else where it is.",
            after=circle(w / 2, h / 2, big).to_json(),
            solution=[{"cmd": "move", "handles": ["@centre"], "delta": [0, -down]}],
            gui=gui_move((w / 2 + big, h / 2), 0, -down),
        ),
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
        solution=[
            {"cmd": "rectang", "p1": [0, 0], "p2": [w, h]},
            {
                "cmd": "pline",
                "closed": True,
                "vertices": [[x0, low], {"p": [x1, low], "bulge": 1}, [x1, high], {"p": [x0, high], "bulge": 1}],
            },
        ],
        # As in AutoCAD, points after the first are relative to the one before unless they start with #.
        gui=[["tool", "Rectangle"], ["say", "0,0"], ["say", f"{w},{h}"], ["tool", "Polyline"]]
        + [["say", t] for t in (f"{n(x0)},{n(low)}", f"#{n(x1)},{n(low)}", "A", f"#{n(x1)},{n(high)}", "L")]
        + [["say", t] for t in (f"#{n(x0)},{n(high)}", "A", "CL")],
    )


def flange(rng: Random, i: int) -> Task:
    outer, bore = rng.choice([110, 120, 130]), rng.choice([36, 42, 44])
    count, d = rng.choice([5, 6, 8]), rng.choice([7, 9, 11])
    ring = round((outer + bore) / 2) + rng.choice([-3, 1, 4])
    bigger = bore + rng.choice([4, 6])
    spots = [(ring / 2 * math.cos(2 * math.pi * k / count), ring / 2 * math.sin(2 * math.pi * k / count)) for k in range(count)]  # fmt: skip
    gui: list[Op] = [*gui_circle(0, 0, outer / 2), *gui_circle(0, 0, bore / 2)]
    for x, y in spots:
        gui += [["tool", "Circle"], ["say", f"{x:.6f},{y:.6f}"], ["say", n(d / 2)]]
    return Task(
        id=f"flange-{i}",
        template="flange",
        kind="long",
        prompt=f"Draw a round flange seen from the front, centred on 0,0: {a_mm(outer)} diameter outside edge, {a_mm(bore)} "
        f"diameter bore, and {count} evenly spaced {d} mm diameter bolt holes on {a_mm(ring)} diameter bolt circle, with "
        "one bolt hole directly to the right of the centre. The bolt circle itself must not appear in the drawing.",
        view=around(-outer / 2, -outer / 2, outer / 2, outer / 2),
        solution=[
            {"cmd": "circle", "center": [0, 0], "radius": outer / 2},
            {"id": "bore", "cmd": "circle", "center": [0, 0], "radius": bore / 2},
            *({"cmd": "circle", "center": [x, y], "radius": d / 2} for x, y in spots),
        ],
        gui=gui,
        change=Change(
            prompt=f"The bore has to be {bigger} mm in diameter, not {bore}. Nothing else changes.",
            after=circle(0, 0, bore / 2).to_json(),
            solution=[
                {"cmd": "erase", "handles": ["@bore"]},
                {"cmd": "circle", "center": [0, 0], "radius": bigger / 2},
            ],
            gui=[
                ["at", bore / 2 * math.cos(1), bore / 2 * math.sin(1)],
                ["tool", "Erase"],
                *gui_circle(0, 0, bigger / 2),
            ],
        ),
    )


def trim(rng: Random, i: int) -> Task:
    cut = rng.choice([70, 75, 85])
    rows = [12.0 * k + rng.choice([0, 1, 2]) for k in range(1, 7)]
    short = set(rng.sample(range(6), 2))  # these stop before the cutting line and must be left alone
    lines = [(rng.randint(0, 12), y, cut - rng.randint(9, 20) if k in short else cut + rng.randint(12, 30)) for k, y in enumerate(rows)]  # fmt: skip
    start: list[Step] = [{"id": "cut", "cmd": "line", "points": [[cut, 0], [cut, 90]]}]
    start += [{"id": f"l{k}", "cmd": "line", "points": [[a, y], [b, y]]} for k, (a, y, b) in enumerate(lines)]
    past = [k for k in range(6) if k not in short]
    gui: list[Op] = [["tool", "Trim"], *(["at", (cut + lines[k][2]) / 2, lines[k][1]] for k in past), ["key", "Return"]]
    return Task(
        id=f"trim-{i}",
        template="trim",
        kind="short",
        prompt="Some of the horizontal lines run past the vertical line on its right side. Trim those so they end exactly at "
        "the vertical line. Leave the vertical line and all the other lines as they are.",
        view=around(0, 0, 115, 90),
        start=start,
        solution=[
            {"cmd": "trim", "handle": f"@l{k}", "pick": [lines[k][2] - 1, lines[k][1]], "edges": ["@cut"]} for k in past
        ],
        gui=gui,
    )


def adjust(rng: Random, i: int) -> Task:
    sizes = [rng.choice([3, 4]), rng.choice([6, 6.5]), 8.5, 11, rng.choice([14, 15])]
    cells = [(35, 28), (80, 25), (125, 30), (35, 80), (80, 82), (125, 78)]
    rng.shuffle(cells)
    spots = [(x + rng.randint(-4, 4), y + rng.randint(-4, 4)) for x, y in cells[:5]]
    up, factor = rng.choice([7, 8, 9]), rng.choice([1.5, 2])
    small, large = (*spots[0], sizes[0]), (*spots[4], sizes[4])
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
        solution=[
            {"cmd": "move", "handles": ["@c4"], "delta": [-up, 0]},
            {"cmd": "scale", "handles": ["@c0"], "base": [small[0], small[1]], "factor": factor},
        ],
        gui=[
            *gui_move((large[0] + large[2], large[1]), -up, 0),
            ["key", "Escape"],
            ["at", small[0] + small[2], small[1]],
            ["tool", "Scale"],
            ["say", f"{n(small[0])},{n(small[1])}"],
            ["say", n(factor)],
        ],
    )


def grid(rng: Random, i: int) -> Task:
    rows, cols = rng.choice([(3, 4), (4, 3), (3, 5)])
    dx, dy = rng.choice([26, 28, 31]), rng.choice([22, 23, 27])
    side, r = rng.choice([14, 16]), rng.choice([3, 4])
    shifts = [(dx * c, dy * q) for q in range(rows) for c in range(cols) if c or q]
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
        solution=[{"cmd": "copy", "handles": ["@sq", "@hole"], "delta": [x, y]} for x, y in shifts],
        gui=[
            ["at", side, side / 2 + r / 2],
            ["at", side / 2 + r, side / 2],
            ["tool", "Copy"],
            ["say", "0,0"],
            *(["say", f"{x},{y}"] for x, y in shifts),
            ["key", "Return"],
        ],
    )


PUBLIC: dict[str, Template] = {f.__name__: f for f in (plate, slot, flange, trim, adjust, grid)}


def make(template: Template, seed: int, i: int) -> Task:
    # The template's name is part of the seed, so adding a template never changes another one's tasks.
    return template(Random(f"{seed}:{template.__name__}:{i}"), i)

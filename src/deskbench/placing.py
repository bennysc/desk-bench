"""Templates for work by hand: no number can be typed, so every part is picked up, turned and set down with the pointer.

`nest_by_hand` has the very puzzles of `nest`, so the two can be compared: the plan is as hard, only the placing differs.
In the others it is easy to see where each part belongs, and the work is all in the placing.
"""

from __future__ import annotations

import math
from random import Random
from typing import Any

from .apps import NoRoute
from .apps.cadcraft_by_hand import Look, recipe
from .geometry import distance, line
from .nesting import nest
from .task import Step, Task

Point = tuple[float, float]


def turned(p: Point, base: Point, angle: float) -> Point:
    if angle % 90 == 0:
        c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][round(angle / 90) % 4]
    else:
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))  # type: ignore[assignment]
    x, y = p[0] - base[0], p[1] - base[1]
    return base[0] + c * x - s * y, base[1] + s * x + c * y


def moved(p: Point, by: Any) -> Point:
    return p[0] + by[0], p[1] + by[1]


def outlines(shapes: dict[str, list[Point]], view: Any) -> Look:
    """The drawing as the table for work by hand wants to see it."""
    entities = [
        {"handle": k, "geometry": {"type": "lwPolyline", "closed": True, "vertices": [{"p": {"x": x, "y": y}, "bulge": 0} for x, y in v]}}
        for k, v in shapes.items()
    ]  # fmt: skip
    return Look(entities, {k: [k] for k in shapes}, view)


def clear_of_origin(steps: list[Step], by: float = 30) -> list[Step]:
    """The same a little further up and to the right, so that the axes icon at 0,0 lies over nothing that must be clicked."""
    out = []
    for s in steps:
        s = dict(s)
        for key in ("p1", "p2", "center", "base"):
            if key in s:
                s[key] = [n + by for n in s[key]]
        for key in ("points", "vertices"):
            if key in s:
                s[key] = [[n + by for n in p] for p in s[key]]
        out.append(s)
    return out


def by_hand(task: Task) -> list[Step]:
    """The same result as the task's own steps, in steps that can be done by hand.

    Each part turns about one of its own corners and then goes corner to corner onto what already lies in place. So the
    order matters: a part has to wait until one of its corners has something to meet.
    """
    now = {s.get("id", "sheet"): [(float(x), float(y)) for x, y in s["vertices"]] for s in task.start}
    end, angle = {k: list(v) for k, v in now.items()}, dict.fromkeys(now, 0.0)
    for s in task.steps:
        k = s["handles"][0][1:]
        if s["cmd"] == "rotate":
            end[k] = [turned(p, s["base"], s["angle"]) for p in end[k]]
            angle[k] += s["angle"]
        else:
            end[k] = [moved(p, s["delta"]) for p in end[k]]
    todo = [k for k in now if end[k] != now[k]]
    steps: list[Step] = []
    while todo:
        k, made, after = next(found for k in todo if (found := _place(k, now, end[k], angle[k], todo, task.view)))
        steps += made
        now[k] = after
        todo.remove(k)
    return steps


def _place(
    k: str, now: dict[str, list[Point]], end: list[Point], angle: float, waiting: list[str], view: Any
) -> tuple[str, list[Step], list[Point]] | None:
    """The steps that bring this part home, or none if nothing lies there yet to meet it."""
    placed = {p for q, v in now.items() if q not in waiting for p in v}
    if not placed & set(end):
        return None
    ref = [f"@{k}"]
    tries: list[tuple[float, list[Step], list[Point]]] = []
    for base in now[k] if angle % 360 else now[k][:1]:
        turn: list[Step] = [{"cmd": "rotate", "handles": ref, "base": list(base), "angle": (angle + 180) % 360 - 180}]
        there = [turned(p, base, angle) for p in now[k]]
        delta = [end[0][0] - there[0][0], end[0][1] - there[0][1]]
        move: Step = {"cmd": "move", "handles": ref, "delta": delta}
        try:
            if angle % 360:
                recipe(turn[0], outlines(now, view))
            recipe(move, outlines({**now, k: there}, view))
        except NoRoute:
            continue
        gap = min(math.dist(p, q) for p in there for o, v in now.items() if o != k for q in v)
        tries.append((gap, [*(turn if angle % 360 else []), move], [moved(p, delta) for p in there]))
    if not tries:
        return None
    _, steps, after = max(tries, key=lambda t: t[0])
    return k, steps, after


def nest_by_hand(rng: Random, i: int) -> Task:
    """The same puzzles as `nest`: the generator is seeded with that name, see `make`."""
    task = nest(rng, i)
    task.id, task.template, task.mode = f"nest-by-hand-{i}", "nest_by_hand", "by-hand"
    # A little higher up on the screen, as the command line grows while a command runs.
    task.view = [[x, y - 60] for x, y in task.view]
    task.steps = by_hand(task)
    return task


def lengths(v: list[Point]) -> list[float]:
    return [math.dist(a, b) for a, b in zip(v, v[1:] + v[:1], strict=True)]


def corners(v: list[Point]) -> list[float]:
    """The angle at each corner, in degrees. Below 180 all round for a shape without a dent."""
    out = []
    for a, b, c in zip(v[-1:] + v[:-1], v, v[1:] + v[:1], strict=True):
        turn = math.atan2(a[1] - b[1], a[0] - b[0]) - math.atan2(c[1] - b[1], c[0] - b[0])
        out.append(math.degrees(turn) % 360)
    return out


def unlike(a: list[Point], b: list[Point]) -> float:
    """How much two outlines differ when one is laid over the other in the best way: the worst side, in mm."""
    if len(a) != len(b):
        return math.inf
    la, lb = lengths(a) + [math.dist(a[0], a[2])], lengths(b)
    n = len(b)
    return min(
        max(abs(x - y) for x, y in zip(la, lb[k:] + lb[:k] + [math.dist(b[k], b[(k + 2) % n])], strict=True))
        for k in range(n)
    )


def roomiest(about: list[Point], outline: list[Point], angle: float, others: list[list[Point]]) -> int:
    """Which of these points to turn about, so that the outline swings over its neighbours as little as possible."""

    def gap(base: Point) -> float:
        there = [turned(p, base, angle) for p in outline]
        return min((distance(line(*a, *b), *p) for v in others for a, b in zip(v, v[1:] + v[:1], strict=True) for p in there), default=0.0)  # fmt: skip

    return max(range(len(about)), key=lambda n: gap(about[n]))


def panes(rng: Random, i: int) -> Task:
    """Ability: put a shape that lies at any angle exactly into its place, by eye and by hand. Which pane goes where is
    easy to see. Setting it down takes a turn until it lies like its opening, and a corner on a corner."""
    wide, high = 240, 200
    while True:
        # A window of 3 by 2 openings with crooked bars.
        xs, ys = [0, 80, 160, wide], [0, 100, high]
        at: dict[tuple[int, int], Point] = {}
        for a, x in enumerate(xs):
            for b, y in enumerate(ys):
                dx = rng.randint(-24, 24) if 0 < a < 3 else 0
                dy = rng.randint(-24, 24) if b == 1 else 0
                at[a, b] = (float(x + dx), float(y + dy))
        openings = [[at[a, b], at[a + 1, b], at[a + 1, b + 1], at[a, b + 1]] for b in range(2) for a in range(3)]
        # Each has only one place and only one way round, and none has a dent.
        others = [unlike(p, q) for k, p in enumerate(openings) for q in openings[:k]]
        round_ = [
            max(abs(x - y) for x, y in zip(lengths(p), lengths(p)[2:] + lengths(p)[:2], strict=True)) for p in openings
        ]
        if min(others) > 10 and min(round_) > 10 and all(max(corners(p)) < 160 for p in openings):
            break
    bars = [((a, b), (a + 1, b)) for b in range(3) for a in range(3)] + [((a, b), (a, b + 1)) for a in range(4) for b in range(2)]  # fmt: skip
    start: list[Step] = [{"id": f"bar{k}", "cmd": "line", "points": [list(at[p]), list(at[q])]} for k, (p, q) in enumerate(bars)]  # fmt: skip
    steps: list[Step] = []
    room = 135
    lies: dict[int, list[Point]] = {}
    turns: dict[int, float] = {}
    for spot, k in enumerate(rng.sample(range(6), 6)):
        angle = float(rng.choice([-1, 1]) * rng.randint(25, 155))
        if abs(angle % 90 - 45) > 35:
            angle += 20  # never nearly square, so that the lock is no help
        lying = [turned(p, (0, 0), -angle) for p in openings[k]]
        (x0, x1), (y0, y1) = ((min(c), max(c)) for c in zip(*lying, strict=True))
        middle = (wide + 90 + (spot % 3) * room, high / 2 + 68 - (spot // 3) * room)
        by = (middle[0] - (x0 + x1) / 2, middle[1] - (y0 + y1) / 2)
        lying = [moved(p, by) for p in lying]
        first = rng.randrange(4)
        start.append({"id": f"pane{k}", "cmd": "pline", "closed": True, "vertices": [list(p) for p in lying[first:] + lying[:first]]})  # fmt: skip
        lies[k], turns[k] = lying, angle
    for k in rng.sample(range(6), 6):
        # Turned until it lies like its opening, then set down with one corner on a corner.
        lying, ref = lies.pop(k), [f"@pane{k}"]
        base = lying[roomiest(lying, lying, turns[k], list(lies.values()))]
        steps.append({"cmd": "rotate", "handles": ref, "base": list(base), "angle": turns[k]})
        ax, ay = turned(lying[0], base, turns[k])
        steps.append({"cmd": "move", "handles": ref, "delta": [openings[k][0][0] - ax, openings[k][0][1] - ay]})
    prompt = (
        "On the left is the frame of a window with six empty openings. On the right are the six panes, cut to size, just "
        "as they came out of the box. Put each pane in the opening it was cut for, so that it fills it exactly. You may "
        "turn the panes, but not flip them over: they are coated on one side. Leave the frame where it is."
    )
    from .templates import around

    view = around(30, -50, wide + 55 + 3 * room, high + 35)
    start, steps = clear_of_origin(start), clear_of_origin(steps)
    return Task(f"panes-{i}", "panes", "long", prompt, view, steps, start=start, mode="by-hand", max_steps=150)


def brackets(rng: Random, i: int) -> Task:
    """Ability: move several objects as one, and line up holes with bolts where no corner touches anything."""
    count, wide, high = 4, 240, 210
    places = [(65.0, 155.0), (175.0, 155.0), (65.0, 55.0), (175.0, 55.0)]
    while True:
        # Three bolts per bracket, in a triangle with three clearly different sides, turned at random.
        sets: list[list[Point]] = []
        for x0, y0 in places:
            p = [(rng.randint(-32, -14), rng.randint(-26, -8)), (rng.randint(12, 34), rng.randint(-26, -2)), (rng.randint(-26, 26), rng.randint(12, 28))]  # fmt: skip
            tilt = rng.uniform(-180, 180)
            spots = [turned((x0 + x, y0 + y), (x0, y0), tilt) for x, y in p]
            sets.append([(round(x, 1), round(y, 1)) for x, y in spots])
        plates = [grown(s, 11) for s in sets]
        if not all(6 < x < wide - 6 and 6 < y < high - 6 for v in plates for x, y in v):
            continue
        sides = [lengths(s) for s in sets]
        own = min(abs(a - b) for s in sides for k, a in enumerate(s) for b in s[:k])
        others = min(unlike_three(a, b) for k, a in enumerate(sides) for b in sides[:k])
        flipped = min(unlike_three(a, b[::-1]) for a in sides for b in sides)
        apart = min(math.dist(p, q) for k, a in enumerate(sets) for b in sets[:k] for p in a for q in b)
        if own > 6 and others > 9 and flipped > 5 and min(min(s) for s in sides) > 30 and apart > 40:
            break
    start: list[Step] = [{"id": "slab", "cmd": "rectang", "p1": [0, 0], "p2": [wide, high]}]
    steps: list[Step] = []
    bolt, hole = 2.5, 4.5
    trays = rng.sample(range(count), count)
    lies: dict[int, tuple[list[Point], list[Point]]] = {}
    turns: dict[int, float] = {}
    for k, (bolts, home, plate) in enumerate(zip(sets, places, plates, strict=True)):
        start += [
            {"id": f"bolt{k}{n}", "cmd": "circle", "center": list(b), "radius": bolt} for n, b in enumerate(bolts)
        ]
        angle = float(rng.choice([-1, 1]) * rng.randint(25, 155))
        if abs(angle % 90 - 45) > 35:
            angle += 20
        by = (310.0 + (trays[k] % 2) * 110 - home[0], 165.0 - (trays[k] // 2) * 120 - home[1])
        lying = [moved(turned(b, home, -angle), by) for b in bolts]
        rim = [moved(turned(p, home, -angle), by) for p in plate]
        start.append({"id": f"plate{k}", "cmd": "pline", "closed": True, "vertices": [list(p) for p in rim]})
        start += [
            {"id": f"hole{k}{n}", "cmd": "circle", "center": list(b), "radius": hole} for n, b in enumerate(lying)
        ]
        lies[k], turns[k] = (lying, rim), angle
    for k in range(count):
        ref = [f"@plate{k}", *(f"@hole{k}{n}" for n in range(3))]
        # Turned first: over the bolts, a hole can no longer be clicked without hitting its bolt.
        lying, rim = lies.pop(k)
        pivot = roomiest(lying, rim, turns[k], [v for _, v in lies.values()])
        steps.append({"cmd": "rotate", "handles": ref, "base": list(lying[pivot]), "angle": turns[k]})
        steps.append(
            {
                "cmd": "move",
                "handles": ref,
                "delta": [sets[k][pivot][0] - lying[pivot][0], sets[k][pivot][1] - lying[pivot][1]],
            }
        )
    prompt = (
        "On the left is a concrete slab with twelve anchor bolts, the small circles, in four groups of three. On the right "
        "are four mounting plates, each with three holes that were drilled to fit one of the groups. Put every plate over "
        "its bolts, with its holes along, so that each hole has a bolt exactly in its middle. You may turn the plates, but "
        "not flip them over: their undersides are different. Leave the slab and the bolts where they are."
    )
    from .templates import around

    view = around(30, -40, 545, high + 35)
    start, steps = clear_of_origin(start), clear_of_origin(steps)
    return Task(f"brackets-{i}", "brackets", "long", prompt, view, steps, start=start, mode="by-hand", max_steps=150)


def unlike_three(a: list[float], b: list[float]) -> float:
    return min(max(abs(x - y) for x, y in zip(a, b[k:] + b[:k], strict=True)) for k in range(3))


def grown(v: list[Point], by: float) -> list[Point]:
    """A triangle whose sides lie this much further out, with its sharp corners cut off."""
    out: list[Point] = []
    n = len(v)
    for k in range(n):
        a, b, c = v[k - 1], v[k], v[(k + 1) % n]
        for p, q in ((a, b), (b, c)):
            size = math.dist(p, q)
            nx, ny = (q[1] - p[1]) / size, -(q[0] - p[0]) / size
            ux, uy = (q[0] - p[0]) / size, (q[1] - p[1]) / size
            along = by * 0.6 if q == b else -by * 0.6
            out.append((b[0] + nx * by + ux * along, b[1] + ny * by + uy * along))
    return out


SEEDS = {"nest_by_hand": "nest"}  # templates that share their random numbers with another one
PUBLIC = {"nest_by_hand": nest_by_hand, "panes": panes, "brackets": brackets}

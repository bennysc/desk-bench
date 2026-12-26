"""A SolidCraft template where a drawing and the part it shows lie in different directions."""

from __future__ import annotations

import math
from random import Random

from .apps.solidcraft import DRILL
from .scans import Sheet
from .stacking import TURNS, Cell, body, extent, home, turned
from .task import Step, Task

Vec = tuple[int, int, int]
# Each view of the drawing: the direction we look in, and what is right and up on paper. Third-angle projection.
VIEWS: dict[str, tuple[Vec, Vec, Vec]] = {
    "FRONT": ((0, 1, 0), (1, 0, 0), (0, 0, 1)),
    "TOP": ((0, 0, -1), (1, 0, 0), (0, 1, 0)),
    "RIGHT": ((-1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "LEFT": ((1, 0, 0), (0, -1, 0), (0, 0, 1)),
    "BACK": ((0, -1, 0), (-1, 0, 0), (0, 0, 1)),
    "BOTTOM": ((0, 0, 1), (1, 0, 0), (0, -1, 0)),
}
TIP = 0.5 / math.tan(math.radians(DRILL[1] / 2))  # how much deeper the point goes, per mm of diameter


def dot(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    return sum(p * q for p, q in zip(a, b, strict=True))


def blank(rng: Random) -> set[Cell]:
    """A block with a step and a cut corner, so that it looks different from every side and in every position."""
    a, b, c = 10, 7, 5
    step, deep = rng.randint(6, 7), rng.randint(3, 4)
    corner, wide = rng.randint(2, 3), rng.randint(4, 5)
    return {
        (x, y, z)
        for x in range(a) for y in range(b) for z in range(c)
        if not (x >= step and z >= deep) and not (x < corner and y >= wide)
    }  # fmt: skip


def seen(cells: set[Cell], name: str) -> dict[tuple[int, int], int]:
    """For each square of a view, how far away the first cell is. Counted from the view's own lower-left corner."""
    look, right, up = VIEWS[name]
    out: dict[tuple[int, int], int] = {}
    for c in cells:
        spot, far = (int(dot(right, c)), int(dot(up, c))), int(dot(look, c))
        out[spot] = min(far, out.get(spot, far))
    left, low, near = min(x for x, _ in out), min(y for _, y in out), min(out.values())
    return {(x - left, y - low): far - near for (x, y), far in out.items()}


Hole = tuple[str, float, float, float, float]  # view, from its left edge, from its lower edge, diameter, depth


def reach(cells: set[Cell], unit: float, hole: Hole) -> tuple[list[float], list[float]]:
    """The box a hole takes up, in the part's own directions."""
    name, x, y, d, depth = hole
    look, right, up = VIEWS[name]

    def start(way: Vec) -> float:
        """Where the part begins in this direction."""
        return min(min(dot(way, c), dot(way, tuple(n + 1 for n in c))) for c in cells) * unit

    middle = [start(look), start(right) + x, start(up) + y]
    spans = [(middle[0], middle[0] + depth + TIP * d), (middle[1] - d / 2, middle[1] + d / 2),
             (middle[2] - d / 2, middle[2] + d / 2)]  # fmt: skip
    corners = [tuple(sum(way[i] * span[e] for way, span in zip((look, right, up), spans, strict=True)) for i in range(3)) for e in (0, 1)]  # fmt: skip
    return [min(p[i] for p in corners) for i in range(3)], [max(p[i] for p in corners) for i in range(3)]


def fits(cells: set[Cell], unit: float, new: Hole, others: list[Hole]) -> bool:
    """Whether the hole stays 4 mm inside the material and away from the other holes. Its mouth is on the surface."""
    gap = 4.0
    low, high = reach(cells, unit, new)
    k = next(i for i in range(3) if VIEWS[new[0]][0][i])
    grown = [(a - gap * (i != k), b + gap * (i != k)) for i, (a, b) in enumerate(zip(low, high, strict=True))]
    inward = VIEWS[new[0]][0][k] > 0
    grown[k] = (grown[k][0] - gap * (not inward), grown[k][1] + gap * inward)
    ranges = [range(math.floor(p / unit + 1e-9), math.ceil(q / unit - 1e-9)) for p, q in grown]
    if any((x, y, z) not in cells for x in ranges[0] for y in ranges[1] for z in ranges[2]):
        return False
    for other in others:
        a2, b2 = reach(cells, unit, other)
        if all(p - gap < s and r < q + gap for p, q, r, s in zip(low, high, a2, b2, strict=True)):
            return False
        # Two centres nearly in line would put their numbers on top of each other.
        if other[0] == new[0] and (abs(other[1] - new[1]) < 9 or abs(other[2] - new[2]) < 7):
            return False
    return True


def draw(sheet: Sheet, cells: set[Cell], unit: float, name: str, x0: float, y0: float, holes: list[Hole]) -> None:
    far = seen(cells, name)
    w, h = max(x for x, _ in far) + 1, max(y for _, y in far) + 1
    for x in range(-1, w):
        for y in range(-1, h):
            here = far.get((x, y))
            if here != far.get((x + 1, y)):
                sheet.lines([(x0 + (x + 1) * unit, y0 + y * unit), (x0 + (x + 1) * unit, y0 + (y + 1) * unit)], 0.6)
            if here != far.get((x, y + 1)):
                sheet.lines([(x0 + x * unit, y0 + (y + 1) * unit), (x0 + (x + 1) * unit, y0 + (y + 1) * unit)], 0.6)
    for _, across, high, d, depth in holes:
        a, b, r = x0 + across, y0 + high, d / 2
        sheet.circle(a, b, r, 0.5)
        sheet.lines([(a, b + r + 1.5), (a, y0 - 4)], 0.18)
        sheet.lines([(a + r + 1.5, b), (x0 - 4, b)], 0.18)
        sheet.text(a, y0 - 7, f"{across:g}", 4)
        sheet.text(x0 - 5, b, f"{high:g}", 4, "rm")
        sheet.text(a + r + 1, b + r + 1.5, f"dia {d:g} x {depth:g}", 3.6, "lm")
    sheet.text(x0 + w * unit / 2, y0 + h * unit + 7, name, 5)


def machine(rng: Random, i: int) -> Task:
    """Ability: find out how a part lies compared with its drawing, and work on it from every side, also those that
    face away."""
    unit, count = 10.0, 6
    x: float
    y: float
    while True:
        cells = blank(rng)
        shape = home(cells)
        if any(turned(shape, m) == shape for m, a in TURNS.items() if any(a)):
            continue
        names = rng.sample(sorted(VIEWS), 5)
        holes: list[Hole] = []
        for _ in range(4000):
            name = names[len(holes)] if len(holes) < 5 else rng.choice(names)
            far = seen(cells, name)
            w, h = (max(p[n] for p in far) + 1 for n in (0, 1))
            x, y = rng.randint(8, w * 10 - 8), rng.randint(8, h * 10 - 8)
            hole = (name, float(x), float(y), rng.choice((5.0, 6.0, 8.0, 10.0)), float(rng.randint(8, 22)))
            if fits(cells, unit, hole, holes):
                holes.append(hole)
            if len(holes) == count:
                break
        else:
            continue
        break

    sheet = Sheet(480, 300)
    a, b, c = (n * unit for n in extent(shape))
    x, y, gap = 125.0, 125.0, 32.0  # the front view's corner, and the room between views
    corners = {
        "FRONT": (x, y), "TOP": (x, y + c + gap), "BOTTOM": (x, y - gap - b), "LEFT": (x - gap - b, y),
        "RIGHT": (x + a + gap, y), "BACK": (x + a + b + 2 * gap, y),
    }  # fmt: skip
    for name, (x0, y0) in corners.items():
        draw(sheet, cells, unit, name, x0, y0, [h for h in holes if h[0] == name])
    sheet.text(395, 40, "VALVE BODY   third-angle projection   all sizes in mm", 4.5)
    sheet.text(395, 30, "holes: diameter x depth, drilled straight in", 4.5)

    m, _ = rng.choice([(m, a) for m, a in TURNS.items() if sum(map(bool, a)) >= 2])
    lies = turned(shape, m)
    # Where the turned part's corner has to go so that it stands on the floor at 0,0,0.
    ends = [[sum(m[r][k] * p[k] for k in range(3)) for r in range(3)] for p in ((0, 0, 0), (a, b, c))]
    shift = [-min(p) for p in zip(*ends, strict=True)]
    solid, size = set(lies), extent(lies)

    def out(v: Vec) -> Vec:
        return tuple(int(sum(m[r][k] * v[k] for k in range(3))) for r in range(3))  # type: ignore[return-value]

    steps: list[Step] = []
    for hole in holes:
        low, high = reach(cells, unit, hole)
        look = VIEWS[hole[0]][0]
        mouth = [low[k] if look[k] > 0 else high[k] if look[k] < 0 else (low[k] + high[k]) / 2 for k in range(3)]
        at = [sum(m[r][k] * mouth[k] for k in range(3)) + shift[r] for r in range(3)]
        into = out(look)
        k = next(n for n in range(3) if into[n])
        layer = 0 if into[k] > 0 else size[k] - 1
        i1, j1 = [n for n in range(3) if n != k]
        edges, spots = [], []
        for p, q in ((i1, j1), (j1, i1)):
            # The longest stretch of an outer edge of this side, and its distance from the hole.
            side, places = max(
                ((s, [c[q] for c in solid if c[k] == layer and c[p] == s]) for s in (0, size[p] - 1)),
                key=lambda s: len(s[1]),
            )
            edge = [0.0, 0.0, 0.0]
            edge[k], edge[p] = at[k], 0.0 if side == 0 else size[p] * unit
            spots.append([[*edge[:q], (n + 0.5) * unit, *edge[q + 1 :]] for n in sorted(places)])
            edge = spots[-1][0]
            edges.append({"edge": edge, "distance": round(abs(at[p] - edge[p]), 6)})
        steps.append(
            {"cmd": "solid.hole", "position": [round(n, 6) + 0.0 for n in at], "direction": list(into),
             "references": edges, "spots": spots, "diameter": hole[3], "depth": hole[4], "type": DRILL[0], "tip_angle": DRILL[1]}
        )  # fmt: skip
    picture = sheet.step()
    start = [
        *body("Blank", lies, unit, (0, 0, 0), "#8fa3b0"),
        {"cmd": "canvas.insert", "png": picture["png"], "plane": "XY", "center": [390, 60], "width": sheet.w,
         "opacity": 1, "name": "Shop drawing"},
    ]  # fmt: skip
    return Task(
        id=f"machine-{i}", template="machine", kind="long", app="solidcraft", mode="standard",
        prompt=(
            "Beside the blank lies a scan of its shop drawing. The blank already has the right outside shape, but it "
            "lies in another position than the drawing shows. Drill all the holes from the drawing into it, without "
            "moving it. The drawing shows every side as you see it when you look straight at it. The numbers below and "
            "to the left of a view are how far the hole centres are from the left and from the lower end of that view. "
            "All holes are blind, start on the outside and go straight in, made with an ordinary drill with a 118 "
            "degree point. The depth is that of the full-width part, without the point."
        ),
        view={"yaw": 0, "pitch": 1.5707963, "target": [260, 50, 0], "distance": 660},
        start=start, steps=steps, max_steps=170,
    )  # fmt: skip


PUBLIC = {"machine": machine}

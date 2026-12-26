"""Templates where the deciding information is a picture. LIST can say nothing about what a scan shows."""

from __future__ import annotations

import base64
import io
import math
from random import Random
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from .task import Step, Task

INK, PAPER = 25, 243


class Sheet:
    """A scanned sheet of paper. Drawn in mm from its lower-left corner, like the CAD drawing it is placed in."""

    def __init__(self, w: float, h: float, dots: int = 10) -> None:
        self.w, self.h, self.dots = w, h, dots
        self.image = Image.new("L", (round(w * dots), round(h * dots)), PAPER)
        self.draw = ImageDraw.Draw(self.image)

    def px(self, x: float, y: float) -> tuple[float, float]:
        return x * self.dots, (self.h - y) * self.dots

    def lines(self, points: list[tuple[float, float]], width: float = 0.2) -> None:
        self.draw.line([self.px(*p) for p in points], fill=INK, width=max(1, round(width * self.dots)), joint="curve")

    def circle(self, x: float, y: float, r: float, width: float = 0.2, fill: int | None = None) -> None:
        a, b = self.px(x - r, y + r), self.px(x + r, y - r)
        self.draw.ellipse([a, b], outline=INK, width=max(1, round(width * self.dots)), fill=fill)

    def text(self, x: float, y: float, words: str, size: float = 3, anchor: str = "mm") -> None:
        font = ImageFont.load_default(size * self.dots)
        self.draw.text(self.px(x, y), words, fill=INK, font=font, anchor=anchor)

    def step(self, x: float = 0, y: float = 0) -> dict[str, Any]:
        out = io.BytesIO()
        self.image.convert("P", palette=Image.Palette.ADAPTIVE, colors=8).save(out, "PNG", optimize=True)
        png = base64.b64encode(out.getvalue()).decode()
        return {"cmd": "imageattach", "at": [x, y], "width": self.w, "png": png}

    def view(self) -> list[list[float]]:
        from .templates import around

        return around(0, 0, self.w, self.h)


def tangle(rng: Random, n: int, stages: int, x0: float, x1: float, y0: float, y1: float) -> tuple[list[Any], list[int]]:
    """n wires from left to right, and where each one ends. Every stretch has rows of its own, so no two wires ever share
    a line, touch, or meet at a corner."""
    pitch, span = (y1 - y0) / n, (x1 - x0) / stages
    order = [list(range(n))]
    for _ in range(stages):
        order.append(rng.sample(range(n), n))

    def row(k: int, i: int) -> float:
        return y1 - pitch * (i + 0.14 + 0.72 * ((k * 0.764) % 1))

    turns = [[x0 + span * (k + 0.12 + 0.76 * (s + 0.5) / n) for s in rng.sample(range(n), n)] for k in range(stages)]
    wires = []
    for w in range(n):
        points = [(x0, row(0, order[0][w]))]
        for k in range(stages):
            points += [(turns[k][w], row(k, order[k][w])), (turns[k][w], row(k + 1, order[k + 1][w]))]
        wires.append([*points, (x1, row(stages, order[-1][w]))])
    return wires, order[-1]


def wires(rng: Random, i: int) -> Task:
    """Ability: follow one line across many zoomed views of a sheet too dense to read at once."""
    sheet, n = Sheet(420, 297), 44
    paths, ends = tangle(rng, n, 8, 25, 395, 8, 289)
    for path in paths:
        sheet.lines(path, 0.15)
    for w in range(n):
        for x, y in (paths[w][0], paths[w][-1]):
            sheet.circle(x, y, 1, 0.15, PAPER)
        sheet.text(paths[w][0][0] - 8, paths[w][0][1], f"A{w + 1}")
        sheet.text(paths[w][-1][0] + 8, paths[w][-1][1], f"B{ends[w] + 1}")
    a, b, c = sorted(rng.sample(range(n), 3))
    prompt = (
        "The drawing holds a scan of an old wiring diagram. Wires that cross are not connected. "
        f"Find out where the wires that start at A{a + 1}, A{b + 1} and A{c + 1} on the left end on the right. "
        "Draw a circle 5 mm in diameter around each of those three end terminals, centred on the terminal."
    )
    steps = [{"cmd": "circle", "center": [round(v, 3) for v in paths[w][-1]], "radius": 2.5} for w in (a, b, c)]
    return Task(f"wires-{i}", "wires", "long", prompt, sheet.view(), steps, start=[sheet.step()], tolerance=1.0)


def scatter(
    rng: Random, n: int, w: float, h: float, sizes: list[float], gap: float
) -> list[tuple[float, float, float]]:
    """n holes in no pattern, on half millimetres, none closer to another or to the edge than `gap`."""
    out: list[tuple[float, float, float]] = []
    while len(out) < n:
        d = rng.choice(sizes)
        edge = d / 2 + gap
        x, y = (rng.randint(round(2 * edge), round(2 * (side - edge))) / 2 for side in (w, h))
        if all(math.dist((x, y), (a, b)) >= (d + e) / 2 + gap for a, b, e in out):
            out.append((x, y, d))
    return out


def approved(rng: Random, i: int) -> Task:
    """Ability: compare two large, irregular layouts view by view, keep track of what was checked, and find every
    difference."""
    w, h, n, apart = 300.0, 380.0, 330, 340.0
    sheet = Sheet(w + 10, h + 10)
    holes = scatter(rng, n, w, h, [4, 6, 8], 3.5)
    sheet.lines([(5, 5), (w + 5, 5), (w + 5, h + 5), (5, h + 5), (5, 5)])
    for x, y, d in holes:
        sheet.circle(x + 5, y + 5, d / 2)
    sheet.text(w / 2 + 5, 2.2, "APPROVED", 3)
    # The mistakes are far from each other, so each has to be found on its own.
    while True:
        lost, moved, sized = rng.sample(holes, 3)
        extra = scatter(rng, 1, w, h, [4, 6, 8], 3.5)[0]
        spots = [p[:2] for p in (lost, moved, sized, extra)]
        dx, dy = rng.choice([(3.5, 0), (-3.5, 0), (0, 3.5), (0, -3.5)])
        shifted = (moved[0] + dx, moved[1] + dy, moved[2])
        others = [p for p in holes if p != moved]
        free = all(math.dist(q[:2], p[:2]) >= (q[2] + p[2]) / 2 + 2.5 for q in (extra, shifted) for p in others)
        if free and min(math.dist(a, b) for a in spots for b in spots if a != b) > 90:
            break
    wrong = {4: 6, 6: 8, 8: 6}[int(sized[2])]
    start: list[Step] = [sheet.step(-5, -5), {"cmd": "rectang", "p1": [apart, 0], "p2": [apart + w, h]}]
    ours = [(p, "") for p in holes if p not in (lost, moved, sized)]
    ours += [(shifted, "moved"), ((*sized[:2], wrong), "sized"), (extra, "extra")]
    for (x, y, d), name in rng.sample(ours, len(ours)):
        start.append({"cmd": "circle", "center": [x + apart, y], "radius": d / 2, **({"id": name} if name else {})})

    def look(p: tuple[float, ...]) -> Step:
        return {"cmd": "view", "p1": [p[0] + apart - 25, p[1] - 20], "p2": [p[0] + apart + 25, p[1] + 20]}

    steps: list[Step] = [
        {"cmd": "circle", "center": [lost[0] + apart, lost[1]], "radius": lost[2] / 2},
        look(moved),
        {"cmd": "move", "handles": ["@moved"], "delta": [-dx, -dy]},
        look(sized),
        {"cmd": "scale", "handles": ["@sized"], "base": [sized[0] + apart, sized[1]], "factor": sized[2] / wrong},
        look(extra),
        {"cmd": "erase", "handles": ["@extra"]},
    ]
    prompt = (
        "On the left is a scan of the approved print of a plate, at full size. On the right is our drawing of the same "
        "plate. Someone edited our drawing by mistake, in several places. Find every difference and correct our drawing, "
        "so that every hole has the same diameter and the same place in the plate as on the print. All diameters are "
        "4, 6 or 8 mm. Leave the scan and everything that is already right as it is."
    )
    from .templates import around

    view = around(-5, -5, apart + w, h + 5)
    return Task(f"approved-{i}", "approved", "long", prompt, view, steps, start=start, tolerance=0.5, needs_view=True)


PUBLIC = {f.__name__: f for f in (wires, approved)}

"""A SolidCraft template that asks for the right result in the right way: a part that stays right when its size changes."""

from __future__ import annotations

import math
from fractions import Fraction
from itertools import permutations
from random import Random

from .scans import Sheet
from .task import Step, Task

SMALL, NOW, LARGE = (120, 60), (180, 90), (240, 120)
# Sizes the model is never told about. The grader rebuilds the part at each of them.
HIDDEN = [(120, 120), (240, 60), (200, 75)]
SHARES = [Fraction(0), Fraction(1), Fraction(1, 2), Fraction(1, 3), Fraction(2, 3)]
Rule = tuple[Fraction, int]  # a place along the part: this share of its size, plus this many mm


def at(rule: Rule, size: float) -> float:
    return float(rule[0]) * size + rule[1]


def clear(rules: list[tuple[Rule, Rule]], sizes: list[tuple[int, int]]) -> bool:
    """At every size all holes lie well inside the plate and apart from each other."""
    for size in sizes:
        spots = [(at(x, size[0]), at(y, size[1])) for x, y in rules]
        if any(not (10 <= a <= size[0] - 10 and 10 <= b <= size[1] - 10) for a, b in spots):
            return False
        if any(math.dist(p, q) < 16 for k, p in enumerate(spots) for q in spots[:k]):
            return False
    return True


def pairings(rules: list[tuple[Rule, Rule]]) -> int:
    """In how many ways the holes of the two pictures can belong together, so that each is halfway in our part."""

    def spots(size: tuple[int, int]) -> list[tuple[int, int]]:
        return [(round(2 * at(x, size[0])), round(2 * at(y, size[1]))) for x, y in rules]  # in half mm, so exact

    small, now, large = spots(SMALL), spots(NOW), spots(LARGE)
    # Where a hole must be in the large picture, if it is this one in the small picture and that one in our part.
    return sum(
        sorted((2 * m[0] - p[0], 2 * m[1] - p[1]) for p, m in zip(order, now, strict=True)) == sorted(large)
        for order in permutations(small)
    )


def written(rule: Rule, name: str, far: bool) -> str:
    """The distance from the near or the far edge, as a formula."""
    share, more = (1 - rule[0], -rule[1]) if far else rule
    if not share:
        return f"{more} mm"
    text = name if share == 1 else f"{name} * {share.numerator} / {share.denominator}"
    return text + (f" {'+' if more > 0 else '-'} {abs(more)} mm" if more else "")


def resize(rng: Random, i: int) -> Task:
    """Ability: see from two pictures how a part grows, tell which hole became which, and build that rule into the part."""
    count, d, deep = 6, 8, 10
    while True:
        rules = [
            ((rng.choice(SHARES), rng.randrange(-60, 61, 5)), (rng.choice(SHARES), rng.randrange(-40, 41, 5)))
            for _ in range(count)
        ]
        if len({r[0][0] for r in rules}) < 4 or len({r[1][0] for r in rules}) < 3:
            continue
        # On graph paper every place in the pictures must be easy to read.
        if any(at(r, size[k]) % 5 for pair in rules for k, r in enumerate(pair) for size in (SMALL, LARGE)):
            continue
        if not clear(rules, [SMALL, NOW, LARGE, *HIDDEN]):
            continue
        far = [(rng.random() < 0.5, rng.random() < 0.5) for _ in rules]
        fixed = [[(1 - r[0] if f else r[0]) == 0 for r, f in zip(pair, ends, strict=True)] for pair, ends in zip(rules, far, strict=True)]  # fmt: skip
        if any(all(f) for f in fixed) or pairings(rules) != 1:
            continue
        break

    long, wide = NOW
    start: list[Step] = [
        {"cmd": "also_at", "sizes": [{"length": f"{a} mm", "width": f"{b} mm"} for a, b in HIDDEN]},
        {"cmd": "parameters.add", "name": "length", "expression": f"{long} mm"},
        {"cmd": "parameters.add", "name": "width", "expression": f"{wide} mm"},
        {"cmd": "solid.box", "corner": [0, 0, 0], "length": long, "width": wide, "height": deep, "operation": "new",
         "body_name": "Bracket", "name": "Plate"},
        {"cmd": "appearance.assign", "bodies": ["Bracket"], "color": "#8fa3b0"},
    ]  # fmt: skip
    steps: list[Step] = [{"cmd": "parameters.change", "group": "Plate", "changes": {"d1": "length", "d2": "width"}}]
    for k, (pair, ends, same) in enumerate(zip(rules, far, fixed, strict=True)):
        x, y = at(pair[0], long), at(pair[1], wide)
        # Each dimension gets the next number: three for the plate, then diameter, depth and two distances per hole.
        names = [f"d{4 * k + 6}", f"d{4 * k + 7}"]
        edges = [{"edge": [long if ends[0] else 0, wide / 2, deep], "distance": long - x if ends[0] else x},
                 {"edge": [long / 2, wide if ends[1] else 0, deep], "distance": wide - y if ends[1] else y}]  # fmt: skip
        start.append(
            {"cmd": "solid.hole", "position": [x, y, deep], "direction": [0, 0, -1], "references": edges, "diameter": d,
             "depth": deep + 5, "name": f"Hole {k + 1}"}
        )  # fmt: skip
        changes = {
            n: written(r, p, e)
            for n, r, p, e, s in zip(names, pair, ("length", "width"), ends, same, strict=True)
            if not s
        }
        steps.append({"cmd": "parameters.change", "group": f"Hole {k + 1}", "changes": changes})

    sheet, left = Sheet(440, 170), 20.0
    for size, name in ((SMALL, "smallest"), (LARGE, "largest")):
        a, b = size
        for x in range(0, a + 1, 5):
            sheet.lines([(left + x, 25), (left + x, 25 + b)], 0.25 if x % 10 == 0 else 0.1)
        for y in range(0, b + 1, 5):
            sheet.lines([(left, 25 + y), (left + a, 25 + y)], 0.25 if y % 10 == 0 else 0.1)
        sheet.lines([(left, 25), (left + a, 25), (left + a, 25 + b), (left, 25 + b), (left, 25)], 0.9)
        for px, py in rules:
            sheet.circle(left + at(px, a), 25 + at(py, b), d / 2, 0.8, fill=255)
        sheet.text(left + a / 2, 14, f"{name}: {a} x {b}", 6)
        left += a + 40
    start.append(
        {"cmd": "canvas.insert", "png": sheet.step()["png"], "plane": "XY", "center": [90, -120], "width": sheet.w,
         "opacity": 1, "name": "Size sheet"}
    )  # fmt: skip
    return Task(
        id=f"resize-{i}", template="resize", kind="long", app="solidcraft", mode="standard",
        prompt=(
            "The bracket is right at its present size, 180 x 90 mm, but all its sizes and places are fixed numbers. We "
            "sell it in any length from 120 to 240 mm and any width from 60 to 120 mm. The scan below it shows the "
            "smallest and the largest one, both lying the same way as ours. The thick grid lines are 10 mm apart. In "
            "between, everything changes evenly: how far a hole is along the bracket depends only on the length, how "
            "far it is across only on the width, and each grows in a straight line from the smallest to the largest. "
            "The holes keep their diameter. Change the design so that someone only has to change the parameters length "
            "and width to get the right bracket of any size. We will try several sizes. Leave both parameters at their "
            "present values."
        ),
        view={"yaw": 0, "pitch": 1.5707963, "target": [57, -34, 0], "distance": 580},
        start=start, steps=steps, max_steps=160,
    )  # fmt: skip


PUBLIC = {"resize": resize}

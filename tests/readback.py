"""Reads generated requests back from their words alone and compares the result with the goal.

Written apart from where.py on purpose: it shares none of its code, so a mistake there does not hide itself here.
Usage: python tests/readback.py FOLDER
"""

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

NUM = r"(-?\d+(?:\.\d+)?)"
NAME = (
    r"(the largest circle|the smallest circle|the circle whose centre is (?:furthest to the right|furthest to the left"
    r"|highest up|lowest down)|the circle in the (?:top|bottom) (?:right|left) corner|the [\d.]+ mm diameter circle|the circle)"
)
RECT = r"(the largest rectangle|the smallest rectangle|the rectangle furthest to the (?:left|right)|the rectangle)"


def pick(name, circles):
    if name == "the circle":
        [c] = circles
        return c
    if m := re.fullmatch(rf"the {NUM} mm diameter circle", name):
        [c] = [c for c in circles if abs(2 * c[2] - float(m[1])) < 1e-3]
        return c
    if m := re.fullmatch(r"the circle in the (top|bottom) (right|left) corner", name):
        up, side = 1 if m[1] == "top" else -1, 1 if m[2] == "right" else -1
        x, y = side * max(side * c[0] for c in circles), up * max(up * c[1] for c in circles)
        [c] = [c for c in circles if math.dist(c[:2], (x, y)) < 1e-6]
        return c
    key = {
        "largest circle": lambda c: c[2], "smallest circle": lambda c: -c[2], "to the right": lambda c: c[0],
        "to the left": lambda c: -c[0], "highest up": lambda c: c[1], "lowest down": lambda c: -c[1],
    }  # fmt: skip
    [f] = [f for end, f in key.items() if name.endswith(end)]
    ranked = sorted(circles, key=f, reverse=True)
    assert len(ranked) == 1 or f(ranked[0]) > f(ranked[1]) + 1e-6, f"{name} fits two circles"
    return ranked[0]


def boxes(facts):
    """Upright rectangles made of four whole lines."""
    lines = {tuple(round(v, 4) for v in p) for f in facts if f[0] == "line" for p in (f[1:5], [*f[3:5], *f[1:3]])}
    corners = {p[:2] for p in lines}
    return [
        (x0, y0, x1, y1)
        for x0, y0 in corners for x1, y1 in corners
        if x0 < x1 and y0 < y1 and {(x0, y0, x1, y0), (x1, y0, x1, y1), (x0, y1, x1, y1), (x0, y0, x0, y1)} <= lines
    ]  # fmt: skip


def box(name, facts):
    def area(b):
        return (b[2] - b[0]) * (b[3] - b[1])

    found = boxes(facts)
    if name == "the rectangle":
        [b] = found
        return b
    f = {"largest": area, "smallest": lambda b: -area(b), "left": lambda b: -b[0], "right": lambda b: b[2]}
    return max(found, key=next(f[w] for w in ("largest", "smallest", "left", "right") if w in name))


def where(text, facts, circles):
    if m := re.search(
        rf"inside {RECT}, {NUM}(% of the way across| mm) from {RECT}'s (left|right) edge and "
        rf"{NUM}(% of the way up| % of the way down|% of the way down| mm) from {RECT}'s (top|bottom) edge", text
    ):  # fmt: skip
        x0, y0, x1, y1 = box(m[1], facts)
        a = float(m[2]) * ((x1 - x0) / 100 if "%" in m[3] else 1)
        b = float(m[6]) * ((y1 - y0) / 100 if "%" in m[7] else 1)
        return x0 + a if m[5] == "left" else x1 - a, y0 + b if m[9] == "bottom" else y1 - b
    if m := re.search(rf"{NUM} mm to the (right|left) of and {NUM} mm (above|below) the centre of {NAME}", text):
        x, y, _ = pick(m[5], circles)
        return x + float(m[1]) * (1 if m[2] == "right" else -1), y + float(m[3]) * (1 if m[4] == "above" else -1)
    if m := re.search(rf"{NUM} mm from the centre of {NAME}, in the direction {NUM}° (above|below) horizontal towards the (right|left)", text):  # fmt: skip
        x, y, _ = pick(m[2], circles)
        d, t = float(m[1]), math.radians(float(m[3]))
        return x + d * math.cos(t) * (1 if m[5] == "right" else -1), y + d * math.sin(t) * (
            1 if m[4] == "above" else -1
        )
    if m := re.search(rf"halfway between the centres of {NAME} and {NAME}", text):
        a, b = pick(m[1], circles), pick(m[2], circles)
        return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    if m := re.search(
        rf"{NUM}% of the way along the straight line from the centre of {NAME} to the centre of {NAME}", text
    ):
        a, b, p = pick(m[2], circles), pick(m[3], circles), float(m[1]) / 100
        return a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p
    m = re.search(rf"at {NUM},{NUM}", text)
    return float(m[1]), float(m[2])


def wide(text, circles, now=None):
    if m := re.search(rf"a diameter of {NUM} mm", text):
        return float(m[1])
    if m := re.search(rf"{NUM} times its current diameter", text):
        return float(m[1]) * now
    if m := re.search(rf"the same diameter as {NAME}", text):
        return 2 * pick(m[1], circles)[2]
    m = re.search(rf"{NUM} times the diameter of {NAME}", text)
    return float(m[1]) * 2 * pick(m[2], circles)[2]


def expected(text, facts):
    """The circles after the request, by its words, and what kind of request it was."""
    circles = [tuple(f[1:4]) for f in facts if f[0] == "circle"]
    if m := re.match(r"Add one more circle with (.*?)\. Its centre goes (.*?)\. Leave", text):
        return [*circles, (*where(m[2], facts, circles), wide(m[1], circles) / 2)], "add"
    if m := re.match(rf"Actually, delete {NAME}\. Leave", text):
        c = pick(m[1], circles)
        return [o for o in circles if o != c], "delete"
    if m := re.match(rf"Move {NAME} {NUM} mm (up|down|to the right|to the left)\. Leave", text):
        c, d = pick(m[1], circles), float(m[2])
        sx, sy = {"up": (0, 1), "down": (0, -1), "to the right": (1, 0), "to the left": (-1, 0)}[m[3]]
        return [*(o for o in circles if o != c), (c[0] + sx * d, c[1] + sy * d, c[2])], "shift"
    if m := re.match(rf"Move {NAME} so that its centre is (.*?)\. Leave", text):
        c = pick(m[1], circles)
        return [*(o for o in circles if o != c), (*where(m[2], facts, circles), c[2])], "place"
    if m := re.match(rf"Change {NAME} to (.*?), with its centre where it is\. Leave", text):
        c = pick(m[1], circles)
        return [*(o for o in circles if o != c), (c[0], c[1], wide(m[2], circles, 2 * c[2]) / 2)], "resize"
    return None, "written by the template"


def check(folder):
    seen, bad = Counter(), []
    for path in sorted(Path(folder).glob("*.json")):
        t = json.loads(path.read_text(encoding="utf-8"))
        before = t["goal"]
        for s in t["stages"]:
            try:
                want, kind = expected(s["prompt"], before)
                got = [tuple(f[1:4]) for f in s["goal"] if f[0] == "circle"]
                right = want is None or (
                    len(got) == len(want) and all(any(math.dist(w, g) < 1e-3 for g in got) for w in want)
                )
            except Exception as ex:
                right, kind = False, repr(ex)[:120]
            seen[kind] += 1
            if not right:
                bad.append((t["id"], kind, s["prompt"]))
            before = s["goal"]
    return seen, bad


if __name__ == "__main__":
    seen, bad = check(sys.argv[1])
    print(dict(seen))
    print(len(bad), "wrong")
    for b in bad[:12]:
        print(b)
    sys.exit(bool(bad))

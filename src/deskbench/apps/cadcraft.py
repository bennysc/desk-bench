"""CADCraft: how each command is done with the toolbar, the pointer and typed values.

This table is the only place that knows it. A command that is not here, or parameters a recipe does not cover,
cannot be used in a task. Every recipe is tested against the command itself: see `cases` and `deskbench recipes`.
Command names are never typed, so a recipe works in both setups.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from random import Random
from typing import Any

from ..geometry import Fact, distance, error, facts, points_on
from . import NoRoute, Op, Step

FILE = "drawing"  # what its work is called in the instructions
ESC: Op = ["key", "Escape"]
ENTER: Op = ["key", "Return"]
CLEAR_PX = 8  # a click must be this far from every other object, on every screen size we check
# The drawing area at 1280 x 720 and at 1920 x 1080, and the wide and tall mixes of the two, so that a click that is
# safe on all four is safe in every window in between.
CANVASES = [(756, 612), (1396, 972), (1396, 612), (756, 972)]


def covered(left: float, top: float, w: int, h: int, low: int = 50) -> bool:
    """Whether a place in the drawing area is under the view cube or the command line, which is `low` pixels high."""
    return (left > w - 180 and top < 195) or (abs(left - w / 2) < 350 and top > h - low)


def setup(view: list[list[float]], start: list[Step]) -> list[tuple[str, dict[str, Any]]]:
    first: list[tuple[str, dict[str, Any]]] = [] if start else [("new", {"metric": True})]
    return [*first, ("zoom", {"mode": "window", "p1": view[0], "p2": view[1]})]


def hidden(shapes: list[Fact], view: list[list[float]]) -> list[Fact]:
    """Shapes that cannot be seen whole at the start, on one of the screens we check."""
    (x0, y0), (x1, y1) = view
    out = []
    for f in shapes:
        for w, h in CANVASES:
            k = min(w / (x1 - x0), h / (y1 - y0))
            spots = [(w / 2 + (x - (x0 + x1) / 2) * k, h / 2 - (y - (y0 + y1) / 2) * k) for x, y in points_on(f)]
            if any(covered(a, b, w, h) or not (0 <= a <= w and 0 <= b <= h) for a, b in spots):
                out.append(f)
                break
    return out


@dataclass
class Look:
    """What is in the drawing just before a step, so a recipe can find a safe place to click."""

    entities: list[dict[str, Any]]
    names: dict[str, list[str]]
    view: list[list[float]]
    LOW = 95  # how far up the command line reaches after a few commands, when their last three lines show above it

    def safe(self, x: float, y: float) -> bool:
        """Whether a click here reaches the drawing, and not something that floats over it, on every screen size."""
        (x0, y0), (x1, y1) = self.view
        for w, h in CANVASES:
            k = min(w / (x1 - x0), h / (y1 - y0))

            def px(ax: float, ay: float, k: float = k, w: int = w, h: int = h) -> tuple[float, float]:
                return w / 2 + (ax - (x0 + x1) / 2) * k, h / 2 - (ay - (y0 + y1) / 2) * k

            (left, top), (ox, oy) = px(x, y), px(0, 0)
            if not (12 < left < w - 12 and 30 < top < h - 12):  # the edge, and the view name along the top
                return False
            if covered(left, top, w, h, low=self.LOW):
                return False
            if not (0 <= ox <= w and 0 <= oy <= h):
                ox, oy = 20, h - 20  # the axes icon moves to the corner when 0,0 is out of view
            arms = [Fact("line", (ox, oy, ox + 80, oy)), Fact("line", (ox, oy, ox, oy - 80))]
            if min(distance(arm, left, top) for arm in arms) < 14:
                return False
        return True

    @property
    def clear(self) -> float:
        """The clearance in mm that is CLEAR_PX on the screen where the drawing is smallest."""
        (x0, y0), (x1, y1) = self.view
        return CLEAR_PX * max(max((x1 - x0) / w, (y1 - y0) / h) for w, h in CANVASES)

    def at(self, x: float, y: float) -> Op:
        if not self.safe(x, y):
            raise NoRoute(f"a click at {x:g},{y:g} would not reach the drawing")
        return ["at", x, y]

    def handles(self, refs: list[str]) -> list[str]:
        out: list[str] = []
        for r in refs:
            if r.startswith("@circle:"):
                want = Fact("circle", tuple(float(n) for n in r[8:].split(",")))
                out += [e["handle"] for e in self.entities for f in facts([e]) if error(f, want) < 1e-6][:1]
            else:
                out += self.names[r[1:]] if r.startswith("@") else [r]
        return out

    def spot(self, handle: str, near: list[float] | None = None) -> Op:
        """A click on this object and nothing else; the one closest to `near`, or else the clearest."""
        own = [f for e in self.entities if e["handle"] == handle for f in facts([e])]
        if any(f.kind in ("text", "mtext", "dim", "image") for f in own):
            raise NoRoute("no reliable way yet to click a label")
        if not own:
            raise NoRoute(f"object {handle} is not in the drawing")
        others = [f for e in self.entities if e["handle"] != handle for f in facts([e])]
        found = [(min((distance(o, *p) for o in others), default=math.inf), p) for f in own for p in points_on(f)]
        clear = self.clear
        safe = [(d, p) for d, p in found if d >= clear and self.safe(*p)]
        if not safe:
            raise NoRoute(f"no clear place to click object {handle}")
        if near is None:
            return ["at", *max(safe, key=lambda s: min(s[0], 4 * clear))[1]]
        return ["at", *min(safe, key=lambda s: math.dist(s[1], near))[1]]

    def select(self, refs: list[str]) -> list[Op]:
        return [ESC, *(self.spot(h) for h in self.handles(refs))]


def v(x: float) -> str:
    return f"{x + 0.0:.10f}".rstrip("0").rstrip(".") if abs(x) > 1e-10 else "0"


def pt(p: Any) -> str:
    return f"{v(p[0])},{v(p[1])}"


def say(*texts: str) -> list[Op]:
    return [["say", t] for t in texts]


def only(step: Step, *allowed: str) -> None:
    extra = set(step) - {"id", "cmd", *allowed}
    if extra:
        raise NoRoute(f"{step['cmd']} with {', '.join(sorted(extra))} has no recipe")


# After the first point of a command, a typed point is relative to the last one unless it starts with #, as in AutoCAD.


def do_circle(s: Step, look: Look) -> list[Op]:
    only(s, "center", "radius")
    return [ESC, ["tool", "Circle"], *say(pt(s["center"]), v(s["radius"]))]


def do_rectang(s: Step, look: Look) -> list[Op]:
    only(s, "p1", "p2")
    return [ESC, ["tool", "Rectangle"], *say(pt(s["p1"]), "#" + pt(s["p2"]))]


def do_line(s: Step, look: Look) -> list[Op]:
    only(s, "points", "closed")
    first, *rest = s["points"]
    return [ESC, ["tool", "Line"], *say(pt(first), *("#" + pt(p) for p in rest)), *(say("C") if s.get("closed") else [ENTER])]  # fmt: skip


def do_pline(s: Step, look: Look) -> list[Op]:
    only(s, "vertices", "closed")
    points = [p if isinstance(p, dict) else {"p": p} for p in s["vertices"]]
    ops: list[Op] = [ESC, ["tool", "Polyline"], *say(pt(points[0]["p"]))]
    ends = points[1:] + ([points[0]] if s.get("closed") else [])
    curved = False
    for i, (a, b) in enumerate(zip(points, ends, strict=False)):
        (x1, y1), (x2, y2), bulge = a["p"], b["p"], a.get("bulge", 0)
        if bulge:
            # The point halfway along the arc: a bulge is its height over half the chord.
            mid = ((x1 + x2) / 2 + bulge * (y2 - y1) / 2, (y1 + y2) / 2 - bulge * (x2 - x1) / 2)
            ops += say(*([] if curved else ["A"]), "S", "#" + pt(mid), "#" + pt((x2, y2)))
        else:
            ops += say("L") if curved else []
            if s.get("closed") and i == len(ends) - 1:
                return [*ops, *say("C")]
            ops += say("#" + pt((x2, y2)))
        curved = bool(bulge)
    return [*ops, ENTER]


def do_arc(s: Step, look: Look) -> list[Op]:
    only(s, "p1", "p2", "p3")
    return [ESC, ["tool", "Arc"], *say(pt(s["p1"]), "#" + pt(s["p2"]), "#" + pt(s["p3"]))]


def do_view(s: Step, look: Look) -> list[Op]:
    """Look at one part of the drawing, with Zoom Window and typed corners, so it works from any view.

    Never the mouse wheel: how far a notch zooms differs from one computer to the next.
    """
    only(s, "p1", "p2")
    return [ESC, ["tool", "Zoom Window"], *say(pt(s["p1"]), "#" + pt(s["p2"]))]


def do_move(s: Step, look: Look) -> list[Op]:
    only(s, "handles", "delta")
    return [*look.select(s["handles"]), ["tool", "Move"], *say("0,0", pt(s["delta"]))]


def do_copy(s: Step, look: Look) -> list[Op]:
    only(s, "handles", "delta")
    return [*look.select(s["handles"]), ["tool", "Copy"], *say("0,0", pt(s["delta"])), ENTER]


def do_rotate(s: Step, look: Look) -> list[Op]:
    only(s, "handles", "base", "angle")
    return [*look.select(s["handles"]), ["tool", "Rotate"], *say(pt(s["base"]), v(s["angle"]))]


def do_scale(s: Step, look: Look) -> list[Op]:
    only(s, "handles", "base", "factor")
    return [*look.select(s["handles"]), ["tool", "Scale"], *say(pt(s["base"]), v(s["factor"]))]


def do_stretch(s: Step, look: Look) -> list[Op]:
    """Stretch with a crossing box. Its two corners only choose objects, so each must be well clear of every object:
    a click on an object would pick that object and not start a box."""
    only(s, "window", "delta")
    (x0, y0), (x1, y1) = s["window"]
    corners = [[max(x0, x1), y0], [min(x0, x1), y1]]  # right to left makes the box a crossing one
    shapes = facts(look.entities)
    if any(distance(f, *c) < look.clear for f in shapes for c in corners):
        raise NoRoute("a corner of the stretch box is too close to an object")
    return [ESC, ["tool", "Stretch"], *(look.at(*c) for c in corners), ENTER, *say("0,0", pt(s["delta"]))]


def do_mirror(s: Step, look: Look) -> list[Op]:
    only(s, "handles", "p1", "p2", "erase")
    keep = "Y" if s.get("erase") else "N"
    return [*look.select(s["handles"]), ["tool", "Mirror"], *say(pt(s["p1"]), "#" + pt(s["p2"]), keep)]


def do_erase(s: Step, look: Look) -> list[Op]:
    only(s, "handles")
    return [*look.select(s["handles"]), ["tool", "Erase"]]


def do_explode(s: Step, look: Look) -> list[Op]:
    only(s, "handles")
    return [*look.select(s["handles"]), ["tool", "Explode"]]


def do_offset(s: Step, look: Look) -> list[Op]:
    only(s, "handle", "distance", "side")
    [h] = look.handles([s["handle"]])
    return [ESC, ["tool", "Offset"], *say(v(s["distance"])), look.spot(h), look.at(*s["side"]), ENTER]


def do_trim(s: Step, look: Look) -> list[Op]:
    only(s, "handle", "pick")
    [h] = look.handles([s["handle"]])
    return [ESC, ["tool", "Trim"], look.spot(h, s["pick"]), ENTER]


def do_extend(s: Step, look: Look) -> list[Op]:
    """`pick` has to be on the object, near the end that grows."""
    only(s, "handle", "pick")
    [h] = look.handles([s["handle"]])
    return [ESC, ["tool", "Extend"], look.spot(h, s["pick"]), ENTER]


def do_fillet(s: Step, look: Look) -> list[Op]:
    only(s, "h1", "p1", "h2", "p2", "radius")
    [a], [b] = look.handles([s["h1"]]), look.handles([s["h2"]])
    return [ESC, ["tool", "Fillet"], *say("R", v(s["radius"])), look.spot(a, s["p1"]), look.spot(b, s["p2"])]


def do_chamfer(s: Step, look: Look) -> list[Op]:
    only(s, "h1", "p1", "h2", "p2", "d1", "d2")
    [a], [b] = look.handles([s["h1"]]), look.handles([s["h2"]])
    return [ESC, ["tool", "Chamfer"], *say("D", v(s["d1"]), v(s["d2"])), look.spot(a, s["p1"]), look.spot(b, s["p2"])]


def do_arrayrect(s: Step, look: Look) -> list[Op]:
    only(s, "handles", "rows", "cols", "rowSpacing", "colSpacing", "associative")
    options = ("AS", "Y" if s.get("associative", True) else "N", "COU", str(s["cols"]), str(s["rows"]))
    spacing = ("S", v(s["colSpacing"]), v(s["rowSpacing"]))
    return [*look.select(s["handles"]), ["tool", "Rectangular Array"], *say(*options, *spacing), ENTER]


def do_arraypolar(s: Step, look: Look) -> list[Op]:
    only(s, "handles", "center", "count", "associative")
    options = ("AS", "Y" if s.get("associative", True) else "N", "I", str(s["count"]))
    return [*look.select(s["handles"]), ["tool", "Polar Array"], *say(pt(s["center"]), *options), ENTER]


RECIPES: dict[str, Callable[[Step, Look], list[Op]]] = {
    k[3:]: f for k, f in list(globals().items()) if k.startswith("do_")
}


def recipe(step: Step, look: Look) -> list[Op]:
    if step["cmd"] not in RECIPES:
        raise NoRoute(f"{step['cmd']} has no recipe")
    return RECIPES[step["cmd"]](step, look)


CASE_VIEW = [[-60.0, -60.0], [160.0, 120.0]]


def cases(cmd: str, rng: Random) -> list[list[Step]]:
    """Start steps and then the step under test, with random values, for checking a recipe against its command."""

    def r(lo: float, hi: float) -> float:
        return round(rng.uniform(lo, hi), 3)

    turn = rng.choice([-1, 1])
    box: Step = {"id": "a", "cmd": "rectang", "p1": [r(0, 9), r(0, 9)], "p2": [r(50, 70), r(30, 45)]}
    hole: Step = {"id": "b", "cmd": "circle", "center": [r(80, 100), r(55, 70)], "radius": r(6, 9)}
    ell: list[Step] = [
        {"id": "a", "cmd": "line", "points": [[0, 0], [r(60, 90), 0]]},
        {"id": "b", "cmd": "line", "points": [[0, 0], [0, r(50, 80)]]},
    ]
    corner = {"h1": "@a", "p1": [30, 0], "h2": "@b", "p2": [0, 25]}
    wall: Step = {"id": "w", "cmd": "line", "points": [[60, -20], [60, 60]]}
    both = {"handles": ["@a", "@b"]}
    c: dict[str, list[list[Step]]] = {
        "circle": [[{"cmd": "circle", "center": [r(-40, 90), r(-40, 90)], "radius": r(1, 30)}]],
        "rectang": [[{"cmd": "rectang", "p1": [r(-40, 40), r(-40, 40)], "p2": [r(50, 99), r(50, 99)]}]],
        "line": [
            [{"cmd": "line", "points": [[r(-40, 99), r(-40, 99)] for _ in range(4)], "closed": closed}]
            for closed in (False, True)
        ],
        "pline": [
            [{"cmd": "pline", "closed": closed, "vertices": [[0, 0], {"p": [r(40, 60), r(-5, 5)], "bulge": turn * r(0.2, 1.5)}, [r(45, 65), r(20, 30)], {"p": [0, r(20, 30)], "bulge": last}]}]
            for closed, last in ((True, turn * r(0.3, 1)), (True, 0), (False, 0))
        ],
        "arc": [[{"cmd": "arc", "p1": [r(0, 9), 0], "p2": [r(20, 40), turn * r(15, 40)], "p3": [r(60, 90), r(-9, 9)]}]],
        "move": [[box, hole, {"cmd": "move", **both, "delta": [r(-30, 30), r(-30, 30)]}]],
        "copy": [[box, hole, {"cmd": "copy", **both, "delta": [r(-40, 40), r(-40, -9)]}]],
        "rotate": [[box, hole, {"cmd": "rotate", **both, "base": [r(0, 50), r(0, 50)], "angle": r(-90, 90)}]],
        "scale": [[box, hole, {"cmd": "scale", "handles": ["@b"], "base": [r(70, 99), r(50, 60)], "factor": r(0.5, 2)}]],
        "mirror": [
            [box, hole, {"cmd": "mirror", **both, "p1": [r(-9, 0), 0], "p2": [r(-20, 0), 50], "erase": erase}]
            for erase in (False, True)
        ],
        "erase": [[box, hole, {"cmd": "erase", "handles": ["@a"]}]],
        "explode": [[box, hole, {"cmd": "explode", "handles": ["@a"]}]],
        "offset": [
            [box, {"cmd": "offset", "handle": "@a", "distance": r(3, 9), "side": side}] for side in ([30, 20], [90, 10])
        ],
        "trim": [
            [wall, {"id": "a", "cmd": "line", "points": [[r(0, 9), y], [r(80, 99), y]]}, {"cmd": "trim", "handle": "@a", "pick": pick}]
            for y in (r(0, 40),) for pick in ([78, y], [20, y])
        ],
        "extend": [[wall, {"id": "a", "cmd": "line", "points": [[r(0, 9), 10], [r(30, 45), 10]]}, {"cmd": "extend", "handle": "@a", "pick": [40, 10]}]],
        "fillet": [[*ell, {"cmd": "fillet", **corner, "radius": r(3, 18)}]],
        "chamfer": [[*ell, {"cmd": "chamfer", **corner, "d1": r(3, 18), "d2": r(3, 18)}]],
        "arrayrect": [
            [hole, {"cmd": "arrayrect", "handles": ["@b"], "rows": rng.randint(2, 4), "cols": rng.randint(2, 5), "rowSpacing": -r(5, 30), "colSpacing": -r(5, 35), "associative": linked}]
            for linked in (False, True)
        ],
        "stretch": [
            [box, {"cmd": "stretch", "window": [[box["p2"][0] - r(8, 15), -30], [box["p2"][0] + r(8, 12), 52]], "delta": [r(5, 30), r(-9, 9)]}]
        ],
        "arraypolar": [
            [hole, {"cmd": "arraypolar", "handles": ["@b"], "center": [r(40, 60), r(20, 40)], "count": rng.randint(3, 9), "associative": linked}]
            for linked in (False, True)
        ],
    }  # fmt: skip
    return c[cmd]

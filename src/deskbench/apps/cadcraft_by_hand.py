"""CADCraft by hand: how each command is done when no number can be typed.

The second table for the same commands. Every exact place is a point the app snaps to, such as a corner or the middle of
a circle, and every quarter turn comes from the right-angle lock, which is on from the start. A step that needs any other
place has no recipe here, so a task with such a step cannot be made.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from functools import cached_property
from itertools import combinations
from random import Random
from typing import Any

from . import NoRoute, Op, Step, cadcraft
from .cadcraft import CASE_VIEW, CLEAR_PX, ENTER, ESC, FILE, hidden, only, say, setup

__all__ = ["CASE_VIEW", "FILE", "RECIPES", "Look", "cases", "hidden", "recipe", "setup", "snaps"]

Point = tuple[float, float]
SAME = 1e-6  # mm
AIM_PX = 16  # a click that must not snap stays this far from everything the app snaps to. It snaps from 10 away


def snaps(entity: dict[str, Any]) -> list[Point]:
    """The points of one object that the app snaps to: its ends and corners, and the middle of a circle."""
    g = entity["geometry"]
    if g["type"] == "line":
        return [(g[k]["x"], g[k]["y"]) for k in ("a", "b")]
    if g["type"] == "lwPolyline":
        return [(v["p"]["x"], v["p"]["y"]) for v in g["vertices"]]
    if g["type"] == "circle":
        return [(g["center"]["x"], g["center"]["y"])]
    return []


def sides(entity: dict[str, Any]) -> list[tuple[Point, Point]]:
    points = snaps(entity)
    ring = entity["geometry"].get("closed") and len(points) > 2
    return list(zip(points, points[1:] + points[:1] * bool(ring), strict=False))


def crossing(a: tuple[Point, Point], b: tuple[Point, Point]) -> Point | None:
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = *a, *b
    ux, uy, vx, vy = bx - ax, by - ay, dx - cx, dy - cy
    det = ux * vy - uy * vx
    if abs(det) < 1e-9:
        return None
    t, s = ((cx - ax) * vy - (cy - ay) * vx) / det, ((cx - ax) * uy - (cy - ay) * ux) / det
    return (ax + t * ux, ay + t * uy) if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= s <= 1 + 1e-9 else None


class Look(cadcraft.Look):
    LOW = 125  # here places are clicked while a command asks for them, and then the command line is up to three lines high

    @cached_property
    def all_snaps(self) -> list[Point]:
        lines = [side for e in self.entities for side in sides(e)]
        crossings = [p for a, b in combinations(lines, 2) if (p := crossing(a, b))]
        return [p for e in self.entities for p in snaps(e)] + crossings

    @property
    def px(self) -> float:
        """One pixel in mm, on the screen where the drawing is smallest."""
        return self.clear / CLEAR_PX

    def sure(self, p: Point) -> bool:
        """Whether a click aimed here snaps to exactly this point, on every screen."""
        near = [math.dist(p, q) for q in self.all_snaps if math.dist(p, q) < self.clear]
        return bool(near) and max(near) < SAME and self.safe(*p)

    def snap(self, p: Any) -> Op:
        here = (float(p[0]), float(p[1]))
        if not self.sure(here):
            raise NoRoute(f"nothing to snap to at {here[0]:g},{here[1]:g}, or it cannot be clicked with certainty")
        return ["at", *here]

    def own(self, refs: list[str]) -> list[Point]:
        handles = set(self.handles(refs))
        return [p for e in self.entities if e["handle"] in handles for p in snaps(e) if self.sure(p)]

    def others(self, refs: list[str]) -> list[Point]:
        handles = set(self.handles(refs))
        return [p for e in self.entities if e["handle"] not in handles for p in snaps(e) if self.sure(p)]

    def there(self, p: Point, among: list[Point]) -> Point | None:
        return next((q for q in among if math.dist(p, q) < SAME), None)

    def aim(self, base: Point, angle: float) -> Op:
        """A click that points from `base` in one of the four directions of the lock. It lies a little beside the line, so
        that only the lock can make it exact, and far from every point the app would snap to."""
        c, s = round(math.cos(math.radians(angle))), round(math.sin(math.radians(angle)))
        found = []
        for far in range(40, 700, 10):
            for beside in (8, -8):
                q = (base[0] + (c * far - s * beside) * self.px, base[1] + (s * far + c * beside) * self.px)
                if self.safe(*q):
                    gap = min((math.dist(q, p) for p in self.all_snaps), default=math.inf) / self.px
                    found.append((min(gap, 3 * AIM_PX) - far / 50, gap, q))
        if not found or max(found)[1] < AIM_PX:
            raise NoRoute("no clear place to point to for a quarter turn")
        return ["at", *max(found)[2]]


def _carry(s: Step, look: Look) -> list[Op]:
    """Pick up a point of the objects and put it on a point of something else."""
    (dx, dy), there = s["delta"], look.others(s["handles"])
    for p in look.own(s["handles"]):
        if q := look.there((p[0] + dx, p[1] + dy), there):
            return [look.snap(p), look.snap(q)]
    raise NoRoute("no point of it lands on a point of something else")


def do_move(s: Step, look: Look) -> list[Op]:
    only(s, "handles", "delta")
    return [*look.select(s["handles"]), ["tool", "Move"], *_carry(s, look)]


def do_copy(s: Step, look: Look) -> list[Op]:
    only(s, "handles", "delta")
    return [*look.select(s["handles"]), ["tool", "Copy"], *_carry(s, look), ENTER]


def do_rotate(s: Step, look: Look) -> list[Op]:
    """A quarter turn with the lock, or any other turn from one point of the object onto a point of something else. If the
    object is not yet there, it can also turn until it lies like two points of something else."""
    only(s, "handles", "base", "angle")
    base = (float(s["base"][0]), float(s["base"][1]))
    start = [*look.select(s["handles"]), ["tool", "Rotate"], look.snap(base)]
    if s["angle"] % 90 == 0:
        for first in (0, 90, 180, 270):  # there may be no room on one side. Then it turns from another one
            try:
                end = look.aim(base, first + s["angle"])
                return [*start, *([*say("R"), look.snap(base), look.aim(base, first)] if first else []), end]
            except NoRoute:
                continue
        raise NoRoute("no clear place to point to for a quarter turn")
    c, d = math.cos(math.radians(s["angle"])), math.sin(math.radians(s["angle"]))
    there = [q for q in look.others(s["handles"]) if math.dist(q, base) > 40 * look.px]
    for x, y in look.own(s["handles"]):
        ux, uy = x - base[0], y - base[1]
        vx, vy = c * ux - d * uy, d * ux + c * uy
        if math.hypot(ux, uy) < 40 * look.px:
            continue
        for q in there:
            wx, wy = q[0] - base[0], q[1] - base[1]
            if wx * vx + wy * vy > 0 and abs(wx * vy - wy * vx) < SAME * math.hypot(wx, wy):
                return [*start, *say("R"), look.snap(base), look.snap((x, y)), look.snap(q)]
        for q in there:
            for p in there:
                wx, wy = q[0] - p[0], q[1] - p[1]
                size = math.hypot(wx, wy)
                if size > 40 * look.px and wx * vx + wy * vy > 0 and abs(wx * vy - wy * vx) < SAME * size:
                    turn = [*say("R"), look.snap(base), look.snap((x, y)), *say("P"), look.snap(p), look.snap(q)]
                    return [*start, *turn]
    raise NoRoute("no point of it turns towards a point of something else")


def do_mirror(s: Step, look: Look) -> list[Op]:
    """`p1` is a point to snap to. So is `p2`, or it lies straight above, below or beside it."""
    only(s, "handles", "p1", "p2", "erase")
    (x1, y1), (x2, y2) = s["p1"], s["p2"]
    if look.sure((x2, y2)):
        second = look.snap((x2, y2))
    elif x1 == x2 or y1 == y2:
        second = look.aim((x1, y1), math.degrees(math.atan2(y2 - y1, x2 - x1)))
    else:
        raise NoRoute("nothing to snap to for the mirror line")
    keep = say("Y" if s.get("erase") else "N")
    return [*look.select(s["handles"]), ["tool", "Mirror"], look.snap(s["p1"]), second, *keep]


def do_line(s: Step, look: Look) -> list[Op]:
    only(s, "points", "closed")
    end = say("C") if s.get("closed") else [ENTER]
    return [ESC, ["tool", "Line"], *(look.snap(p) for p in s["points"]), *end]


def do_rectang(s: Step, look: Look) -> list[Op]:
    only(s, "p1", "p2")
    return [ESC, ["tool", "Rectangle"], look.snap(s["p1"]), look.snap(s["p2"])]


def do_circle(s: Step, look: Look) -> list[Op]:
    """Through a point to snap to."""
    only(s, "center", "radius")
    for e in look.entities:
        for p in snaps(e):
            if look.sure(p) and abs(math.dist(p, s["center"]) - s["radius"]) < SAME:
                return [ESC, ["tool", "Circle"], look.snap(s["center"]), look.snap(p)]
    raise NoRoute("no point to snap to on that circle")


RECIPES: dict[str, Callable[[Step, Any], list[Op]]] = {
    k[3:]: f for k, f in list(globals().items()) if k.startswith("do_")
} | {k: cadcraft.RECIPES[k] for k in ("erase", "explode", "trim", "extend")}  # these only ever took clicks


def recipe(step: Step, look: Look) -> list[Op]:
    if step["cmd"] not in RECIPES:
        raise NoRoute(f"{step['cmd']} cannot be done by hand")
    return RECIPES[step["cmd"]](step, look)


def cases(cmd: str, rng: Random) -> list[list[Step]]:
    """Start steps and then the step under test, with random shapes, for checking a recipe against its command."""
    if cmd in ("erase", "explode", "trim", "extend"):
        return cadcraft.cases(cmd, rng)

    def r(lo: float, hi: float) -> float:
        return round(rng.uniform(lo, hi), 3)

    # Clear of 0,0, where the axes icon lies over the drawing.
    o, w, h, x, y = 14, r(39, 54), r(30, 38), r(76, 85), r(48, 60)
    part: Step = {"id": "a", "cmd": "pline", "closed": True, "vertices": [[o, o], [w, o], [w, h], [r(20, 26), h]]}
    post: Step = {"id": "b", "cmd": "line", "points": [[x, y], [x + r(15, 21), y + r(10, 18)]]}
    hole: Step = {"id": "c", "cmd": "circle", "center": [x, y - 30], "radius": r(4, 9)}
    a: dict[str, Any] = {"handles": ["@a"]}
    turn, quarter = r(20, 70), rng.choice([90, 180, -90])
    mark: Step = {"id": "m", "cmd": "line", "points": [[o, o], [o + 60 * math.cos(math.radians(turn)), o + 60 * math.sin(math.radians(turn))]]}  # fmt: skip
    c: dict[str, list[list[Step]]] = {
        "move": [
            [part, post, {"cmd": "move", **a, "delta": [x - o, y - o]}],
            [part, hole, {"cmd": "move", "handles": ["@c"], "delta": [w - x, h - y + 30]}],
            [part, hole, {"cmd": "move", **a, "delta": [x - w, y - 30 - h]}],
        ],
        "copy": [[part, post, {"cmd": "copy", **a, "delta": [x - o, y - o]}]],
        "rotate": [
            [part, post, {"cmd": "rotate", **a, "base": [w, h], "angle": quarter}],
            [part, post, {"cmd": "rotate", **a, "base": [o, o], "angle": -quarter}],
            [part, mark, {"cmd": "rotate", **a, "base": [o, o], "angle": turn}],
            [
                part,
                post,
                {
                    "cmd": "rotate",
                    **a,
                    "base": [o, o],
                    "angle": math.degrees(math.atan2(post["points"][1][1] - y, post["points"][1][0] - x)),
                },
            ],
            # Low down there is no room below, so it turns from another side.
            [
                part,
                {"cmd": "move", **a, "delta": [70, -33]},
                {"cmd": "rotate", **a, "base": [70 + o, o - 33], "angle": -90},
            ],
        ],
        "mirror": [
            [part, post, {"cmd": "mirror", **a, "p1": [w, o], "p2": [w, 80], "erase": erase}] for erase in (False, True)
        ]
        + [[part, post, {"cmd": "mirror", **a, "p1": [x, y], "p2": post["points"][1], "erase": False}]],
        "line": [
            [part, post, hole, {"cmd": "line", "points": [[w, h], [x, y], [x, y - 30]], "closed": closed}]
            for closed in (False, True)
        ],
        "rectang": [[part, post, {"cmd": "rectang", "p1": [w, h], "p2": [x, y]}]],
        "circle": [[part, post, {"cmd": "circle", "center": [x, y], "radius": math.dist((x, y), (w, h))}]],
    }
    return c[cmd]

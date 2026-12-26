"""SolidCraft: how each command is done with the browser, the toolbar and the dialogs.

Same rules as for CADCraft: a command without a recipe cannot be used in a task, and every recipe is tested against the
command itself. Controls are found by the names the app gives them, so nothing depends on pixel positions.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from itertools import product
from random import Random
from typing import Any

from ..geometry import Fact
from . import NoRoute, Op, Step

FILE = "design"  # what its work is called in the instructions
ESC: Op = ["key", "Escape"]
Matrix = tuple[tuple[float, ...], ...]


@dataclass
class Look:
    """What is in the design just before a step."""

    entities: list[dict[str, Any]]
    names: list[str]
    view: Any

    def middle(self, body: str) -> list[float]:
        """The middle of the box around a body. The app turns a part about this point unless told otherwise."""
        box = next((e["geometry"]["box"] for e in self.entities if e["handle"] == body), None)
        if not box:
            raise NoRoute(f"there is no body {body}")
        return [(a + b) / 2 for a, b in zip(*box, strict=True)]


def v(x: float) -> str:
    return f"{x + 0.0:.8f}".rstrip("0").rstrip(".") if abs(x) > 1e-8 else "0"


def turn(axis: list[float], degrees: float) -> Matrix:
    n = math.hypot(*axis)
    x, y, z = (a / n for a in axis)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    k = 1 - c
    return (
        (c + x * x * k, x * y * k - z * s, x * z * k + y * s),
        (y * x * k + z * s, c + y * y * k, y * z * k - x * s),
        (z * x * k - y * s, z * y * k + x * s, c + z * z * k),
    )


def after(b: Matrix, a: Matrix) -> Matrix:
    """First a, then b."""
    return tuple(tuple(sum(b[i][k] * a[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def axis_angle(m: Matrix) -> tuple[list[float], float]:
    """The one turn that does the same as this rotation, as the app's commands want it."""
    angle = math.acos(max(-1.0, min(1.0, (m[0][0] + m[1][1] + m[2][2] - 1) / 2)))
    if angle < 1e-9:
        return [0, 0, 1], 0
    if math.pi - angle < 1e-6:  # half a turn: the axis is the longest column of m + 1
        columns = [[m[i][j] + (i == j) for i in range(3)] for j in range(3)]
        axis = max(columns, key=lambda c: math.hypot(*c))
    else:
        axis = [m[2][1] - m[1][2], m[0][2] - m[2][0], m[1][0] - m[0][1]]
    size = math.hypot(*axis)
    return [round(a / size, 12) + 0.0 for a in axis], round(math.degrees(angle), 9)


def in_steps(angles: tuple[float, ...]) -> Matrix:
    """What the three angle fields of the Move dialog do: about X, then about Y, then about Z."""
    x, y, z = angles
    return after(turn([0, 0, 1], z), after(turn([0, 1, 0], y), turn([1, 0, 0], x)))


def angles_of(m: Matrix) -> tuple[float, ...]:
    """The quarter turns to type for this rotation, as few as possible."""
    quarters = sorted(product((0, 90, 180, 270), repeat=3), key=lambda a: (sum(map(bool, a)), a))
    for a in quarters:
        if all(abs(p - q) < 1e-6 for r, s in zip(in_steps(a), m, strict=True) for p, q in zip(r, s, strict=True)):
            return a
    raise NoRoute("only quarter turns have a recipe")


def only(step: Step, *allowed: str) -> None:
    if extra := set(step) - {"id", "cmd", *allowed}:
        raise NoRoute(f"{step['cmd']} with {', '.join(sorted(extra))} has no recipe")


def do_move(s: Step, look: Look) -> list[Op]:
    """One body, moved and turned in one go."""
    only(s, "bodies", "translate", "axis", "angle", "origin")
    (body,) = s["bodies"]
    angles: tuple[float, ...] = ()
    if s.get("angle"):
        if math.dist(s["origin"], look.middle(body)) > 1e-6:
            raise NoRoute("a part is turned about its own middle")
        angles = angles_of(turn(s["axis"], s["angle"]))
    typed = "\t".join(v(x) for x in (*s["translate"], *angles))
    fields: list[Op] = [["tool", "dialog:X Distance"], ["key", "ctrl+a"], ["say", typed]]
    return [ESC, ["tool", f"row:{body}"], ["tool", "button:solid.move"], *fields]


DRILL = ("drilled", 118)
SIDES = {(1, 0, 0): "x", (-1, 0, 0): "-x", (0, 1, 0): "y", (0, -1, 0): "-y", (0, 0, 1): "z", (0, 0, -1): "-z"}


def do_hole(s: Step, look: Look) -> list[Op]:
    """A blind hole, straight into a flat side that faces along an axis, placed by its distances from two edges.

    The step names a point on each edge. Both must be on the outline as seen from that side.
    """
    only(s, "position", "direction", "references", "diameter", "depth", "tip_angle", "type", "spots")
    if (s.get("type"), s.get("tip_angle")) != DRILL:
        raise NoRoute("the dialog drills with the usual pointed bit")
    side = SIDES.get(tuple(-round(a) for a in s["direction"]))
    if not side:
        raise NoRoute("only sides that face along an axis have a recipe")
    one, two = s["references"]
    # More places on the two edges, for when one is covered on a small screen.
    first, second = s.get("spots") or ([one["edge"]], [two["edge"]])
    return [
        ESC, ["tool", "axis_view:home"], ["tool", f"axis_view:{side}"], ["tool", "button:solid.hole"],
        ["on", s["position"]], ["end", "dialog:card", "up"], ["tool", "dialog:Reference 1"], ["clear", s["position"], first], ["clear", s["position"], second],
        ["type", f"{v(one['distance'])}\t{v(two['distance'])}\t"],
        ["end", "dialog:card", "down"],
        ["tool", "dialog:Depth"], ["key", "ctrl+a"], ["type", f"{v(s['depth'])}\t{v(s['diameter'])}\t"],
        ["tool", "dialog:ok"],
    ]  # fmt: skip


def do_change(s: Step, look: Look) -> list[Op]:
    """Dimensions of one feature, in the Parameters window. The step names the feature, which has not been opened before."""
    only(s, "group", "changes")
    out: list[Op] = [ESC, ["tool", "button:parameters.change"], ["tool", "params:view:dimensions"]]
    out += [["tool", "dialog:Filter"], ["type", s["group"]], ["tool", f"dialog:section:{s['group']}"]]
    for name, formula in s["changes"].items():
        out += [["tool", f"param:{name}"], ["key", "ctrl+a"], ["type", f"{formula}\t"]]
    return [*out, ["tool", "dialog:ok"]]


RECIPES: dict[str, Callable[[Step, Look], list[Op]]] = {
    "solid.move": do_move,
    "solid.hole": do_hole,
    "parameters.change": do_change,
}


def recipe(step: Step, look: Look) -> list[Op]:
    if step["cmd"] not in RECIPES:
        raise NoRoute(f"{step['cmd']} has no recipe")
    return RECIPES[step["cmd"]](step, look)


def setup(view: Any, start: list[Step]) -> list[tuple[str, dict[str, Any]]]:
    return [("ui.camera", view)]


def hidden(shapes: list[Fact], view: Any) -> list[Fact]:
    """In 3D there is always something behind something else. Turning the view is part of the work."""
    return []


# Tests of the recipes ------------------------------------------------------------------------------------------------

CASE_VIEW = {"yaw": 0.6, "pitch": 0.6, "target": [30, 20, 10], "distance": 220}


def cases(cmd: str, rng: Random) -> list[list[Step]]:
    """Start steps, then the step under test, with random values."""

    out: list[list[Step]]

    def r(low: int = -40, high: int = 40) -> float:
        return rng.randint(low * 4, high * 4) / 4

    def box(name: str, at: list[float], size: list[float], **more: Any) -> Step:
        return {"cmd": "solid.box", "corner": at, "length": size[0], "width": size[1], "height": size[2], **more}

    if cmd == "solid.hole":
        block = box("A", [0, 0, 0], [100, 60, 40], operation="new", body_name="A")
        size, out = (100, 60, 40), []
        for k, sign in product(range(3), (1, -1)):
            i, j = [a for a in range(3) if a != k]
            at = [float(rng.randint(8, n - 8)) for n in size]
            at[k] = size[k] if sign > 0 else 0
            edges = []
            for a, b in ((i, j), (j, i)):  # the edge where a is 0, seen at a place well away from the corners
                edge = [0.0, 0.0, 0.0]
                edge[k], edge[b] = at[k], size[b] * 0.7
                edges.append({"edge": edge, "distance": at[a]})
            into = [0, 0, 0]
            into[k] = -sign
            hole = {
                "cmd": cmd,
                "position": at,
                "direction": into,
                "references": edges,
                "type": "drilled",
                "tip_angle": 118,
            }
            out.append([block, {**hole, "diameter": rng.choice((4, 6.5, 9)), "depth": rng.randint(5, 25)}])
        return out
    if cmd == "parameters.change":
        plate = box("A", [0, 0, 0], [100, 60, 10], operation="new", body_name="A") | {"name": "Plate"}
        param = {"cmd": "parameters.add", "name": "size", "expression": "80 mm"}
        changes = {"d1": "size * 2 / 3 + 10 mm", "d2": "size", "d3": f"{rng.randint(3, 30)} mm"}
        return [[param, plate, {"cmd": cmd, "group": "Plate", "changes": dict(rng.sample(sorted(changes.items()), 2))}]]
    ell = [
        box("A", [0, 0, 0], [30, 10, 10], operation="new", body_name="A"),
        box("A", [0, 10, 0], [10, 10, 25], operation="join", targets=["A"]),
        box("B", [50, 0, 0], [10, 20, 30], operation="new", body_name="B"),
    ]
    middle = [15, 10, 12.5]
    out = [[*ell, {"cmd": cmd, "bodies": ["A"], "translate": [r(), r(), r()]}]]
    for axis in ([1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 0], [1, -1, 1]):
        angle = 180 if axis == [1, 1, 0] else 120 if axis == [1, -1, 1] else rng.choice((90, 180, 270))
        step = {"cmd": cmd, "bodies": ["A"], "translate": [r(), r(), r()], "axis": axis, "angle": angle}
        out.append([*ell, {**step, "origin": middle}])
    return out

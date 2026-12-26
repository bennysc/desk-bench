"""QCAD: how each command is done with its tools, dialogs and typed coordinates.

Tools are started from the toolbar on the left, where the Modify button opens a panel of tools and Escape closes it again.
Coordinates go into the command line, which has to be clicked first. Command names are never typed.
"""

from __future__ import annotations

from collections.abc import Callable
from random import Random
from typing import Any

from ..geometry import Fact, points_on
from . import NoRoute, Op, Step, cadcraft
from .cadcraft import CLEAR_PX, ENTER, only, pt, v

FILE = "drawing"  # what its work is called in the instructions
CANVASES = [
    (827, 412),
    (1467, 772),
    (1467, 412),
    (827, 772),
]  # as in cadcraft.py; nothing floats over this drawing area
LINE: Op = ["tool", "CommandEdit"]
MODIFY: Op = ["tool", "ModifyToolsPanelButton"]


def scale(view: list[list[float]], w: int, h: int) -> float:
    (x0, y0), (x1, y1) = view
    return min(w / (x1 - x0), h / (y1 - y0))


class Look(cadcraft.Look):
    def safe(self, x: float, y: float) -> bool:
        (x0, y0), (x1, y1) = self.view
        for w, h in CANVASES:
            k = scale(self.view, w, h)
            left, top = w / 2 + (x - (x0 + x1) / 2) * k, h / 2 - (y - (y0 + y1) / 2) * k
            if not (12 < left < w - 12 and 12 < top < h - 12):
                return False
        return True

    @property
    def clear(self) -> float:
        return CLEAR_PX / min(scale(self.view, w, h) for w, h in CANVASES)


def select(refs: list[str], look: Look) -> list[Op]:
    if len(look.handles(refs)) != 1:
        raise NoRoute("a second click replaces the selection, so a step can only take one object")
    return look.select(refs)


def do_move(s: Step, look: Look) -> list[Op]:
    only(s, "handles", "delta")
    return [
        *select(s["handles"], look),
        MODIFY,
        ["tool", "TranslateButton"],
        LINE,
        ["say", f"0,0\n{pt(s['delta'])}"],
        ENTER,
    ]


def do_rotate(s: Step, look: Look) -> list[Op]:
    only(s, "handles", "base", "angle")
    angle: list[Op] = [["tool", "Angle"], ["key", "ctrl+a"], ["say", v(s["angle"])]]
    return [*select(s["handles"], look), MODIFY, ["tool", "RotateButton"], LINE, ["say", pt(s["base"])], *angle]


def do_erase(s: Step, look: Look) -> list[Op]:
    only(s, "handles")
    return [*select(s["handles"], look), ["key", "Delete"]]


RECIPES: dict[str, Callable[[Step, Look], list[Op]]] = {"move": do_move, "rotate": do_rotate, "erase": do_erase}


def recipe(step: Step, look: Look) -> list[Op]:
    if step["cmd"] not in RECIPES:
        raise NoRoute(f"{step['cmd']} has no recipe")
    return RECIPES[step["cmd"]](step, look)


def setup(view: list[list[float]], start: list[Step]) -> list[tuple[str, dict[str, Any]]]:
    return [("zoom", {"args": view})]


def hidden(shapes: list[Fact], view: list[list[float]]) -> list[Fact]:
    (x0, y0), (x1, y1) = view
    out = []
    for f in shapes:
        for w, h in CANVASES:
            k = scale(view, w, h)
            spots = [(abs(x - (x0 + x1) / 2) * k, abs(y - (y0 + y1) / 2) * k) for x, y in points_on(f)]
            if any(a > w / 2 or b > h / 2 for a, b in spots):
                out.append(f)
                break
    return out


CASE_VIEW = cadcraft.CASE_VIEW


def cases(cmd: str, rng: Random) -> list[list[Step]]:
    if cmd not in RECIPES:
        return []
    # The same cases as CADCraft's, with one object to a step.
    return [[*start, {**step, "handles": step["handles"][:1]}] for *start, step in cadcraft.cases(cmd, rng)]

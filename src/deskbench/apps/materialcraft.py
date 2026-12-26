"""MaterialCraft: how each command is done in the graph, where nodes with plugs are joined by wires."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from random import Random
from typing import Any

from ..geometry import Fact
from . import NoRoute, Op, Step

FILE = "graph"  # what its work is called in the instructions


@dataclass
class Look:
    entities: list[dict[str, Any]]
    names: list[str]
    view: Any


def do_connect(s: Step, look: Look) -> list[Op]:
    """Pull a wire from a node's only output to one input of another node."""
    if extra := set(s) - {"cmd", "from", "to", "toPort"}:
        raise NoRoute(f"a wire with {', '.join(sorted(extra))} has no recipe")
    return [["pull", {"node": s["from"], "output": True}, {"node": s["to"], "port": s["toPort"], "output": False}]]


RECIPES: dict[str, Callable[[Step, Look], list[Op]]] = {"graph.connect": do_connect}


def recipe(step: Step, look: Look) -> list[Op]:
    if step["cmd"] not in RECIPES:
        raise NoRoute(f"{step['cmd']} has no recipe")
    return RECIPES[step["cmd"]](step, look)


def setup(view: Any, start: list[Step]) -> list[tuple[str, dict[str, Any]]]:
    return [("ui.menu.invoke", {"id": view})] if view else []


def hidden(shapes: list[Fact], view: Any) -> list[Fact]:
    return []


# Tests of the recipes ------------------------------------------------------------------------------------------------

CASE_VIEW = ""


def cases(cmd: str, rng: Random) -> list[list[Step]]:
    """Start steps, then the step under test, with random values."""

    def add(kind: str, x: int, y: int, **params: Any) -> Step:
        return {"cmd": "graph.node.add", "def": kind, "at": [x, y], "params": params}

    gray = [round(rng.random(), 2) for _ in range(2)]
    start = [
        add("uniform", 0, 0, color=[gray[0]] * 3 + [1], color_mode=False),
        add("uniform", 0, 200, color=[gray[1]] * 3 + [1], color_mode=False),
        add("blend", 250, 100, mode=2),
        add("output", 500, 100, identifier="result"),
        {"cmd": "graph.connect", "from": 3, "to": 4, "toPort": "input"},
        {"cmd": "graph.connect", "from": 1, "to": 3, "toPort": "background"},
    ]
    return [
        [*start, {"cmd": cmd, "from": 2, "to": 3, "toPort": "foreground"}],
        [*start, {"cmd": cmd, "from": 2, "to": 4, "toPort": "input"}],
    ]

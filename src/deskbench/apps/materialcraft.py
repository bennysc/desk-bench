"""MaterialCraft: how each command is done in the graph, where nodes with plugs are joined by wires."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from random import Random
from typing import Any

from ..geometry import Fact
from . import NoRoute, Op, Step

PLAIN = {"offset": [0, 0], "matrix": [1, 0, 0, 1]}  # a new Transformation
FILE = "graph"  # what its work is called in the instructions


@dataclass
class Look:
    entities: list[dict[str, Any]]
    names: list[Any]  # the settings of each node
    view: Any


def do_connect(s: Step, look: Look) -> list[Op]:
    """Pull a wire from a node's only output to one input of another node."""
    if extra := set(s) - {"cmd", "from", "to", "toPort"}:
        raise NoRoute(f"a wire with {', '.join(sorted(extra))} has no recipe")
    return [["pull", {"node": s["from"], "output": True}, {"node": s["to"], "port": s["toPort"], "output": False}]]


def do_param(s: Step, look: Look) -> list[Op]:
    """Select a Transformation and type the numbers that change into its Properties."""
    if set(s) != {"cmd", "id", "param", "value"} or s["param"] not in PLAIN:
        raise NoRoute("only the offset and the matrix of a Transformation have a recipe")
    ops: list[Op] = [["node", s["id"]], ["foot"]]
    now = look.names[s["id"] - 1].get(s["param"], PLAIN[s["param"]])
    for k, v in enumerate(s["value"]):
        if abs(now[k] - v) > 1e-6:
            ops += [["field", s["param"], k], ["type", f"{v:g}\n"]]
    return ops


RECIPES: dict[str, Callable[[Step, Look], list[Op]]] = {
    "graph.connect": do_connect,
    "graph.node.param": do_param,
}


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

    if cmd == "graph.node.param":
        from ..relinking import picture

        # Two corners and a side of the picture are marked, so that every turn and every shift looks different.
        tile = [picture(0x0100000000070307, "Marks"), add("bitmap", 0, 0, resource="Marks", color_mode=False)]
        wires = [{"cmd": "graph.connect", "from": a, "to": a + 1, "toPort": "input"} for a in (1, 2)]
        node = add("transformation", 250, 0, filtering=1)
        end = [add("output", 500, 0, identifier="result")]
        shift = [rng.randint(-7, 7) / 8, rng.choice((-1, 1)) * rng.randint(1, 7) / 8]
        return [
            [*tile, node, *end, *wires, {"cmd": cmd, "id": 2, "param": "offset", "value": shift}],
            [*tile, node, *end, *wires, {"cmd": cmd, "id": 2, "param": "matrix", "value": rng.choice(([0, 1, -1, 0], [0, -1, 1, 0]))}],
        ]  # fmt: skip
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

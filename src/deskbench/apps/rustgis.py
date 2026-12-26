"""RustGIS: how each command is done with the list of layers and the attribute table."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from random import Random
from typing import Any

from ..geometry import Fact
from . import NoRoute, Op, Step

FILE = "project"  # what its work is called in the instructions


@dataclass
class Look:
    entities: list[dict[str, Any]]
    names: Any
    view: Any


def do_fill(s: Step, look: Look) -> list[Op]:
    """Type values down a column of a layer's table. Enter opens a cell and closes it, and the arrow goes to the next one.

    Not with a double-click: that only works on the words in a cell, and an empty cell has none.
    """
    if set(s) != {"cmd", "layer", "field", "column", "row", "values"} or s["row"] > 5:
        raise NoRoute("only a column that starts in one of the first rows has a recipe")
    cells: list[list[Op]] = [[["type", f"\n{value}\n"], ["key", "Down"]] for value in s["values"]]
    return [
        ["layer", s["layer"]],
        ["key", "ctrl+t"],
        ["cell", s["row"], s["column"]],
        *(op for c in cells for op in c),
    ][:-1]


RECIPES: dict[str, Callable[[Step, Look], list[Op]]] = {"fill": do_fill}


def recipe(step: Step, look: Look) -> list[Op]:
    if step["cmd"] not in RECIPES:
        raise NoRoute(f"{step['cmd']} has no recipe")
    return RECIPES[step["cmd"]](step, look)


def setup(view: Any, start: list[Step]) -> list[tuple[str, dict[str, Any]]]:
    return []  # the project itself says what part of the map is shown


def hidden(shapes: list[Fact], view: Any) -> list[Fact]:
    return []


CASE_VIEW = ""


def cases(cmd: str, rng: Random) -> list[list[Step]]:
    """Start steps, then the step under test, with random values."""
    rows = [
        {"type": "Feature", "properties": {"plot": k + 1, "owner": ""}, "geometry": {"type": "Point", "coordinates": [k, 0]}}
        for k in range(12)
    ]  # fmt: skip
    text = json.dumps({"type": "FeatureCollection", "features": rows})
    start: list[Step] = [{"cmd": "layer.addDataText", "fileName": "Plots.geojson", "name": "Plots", "text": text}]
    out = []
    for first, count in ((0, 12), (rng.randint(1, 5), 5)):
        values = [rng.choice("BCDEGHJKLMNPQRSTVWXZ") for _ in range(count)]
        out.append(
            [*start, {"cmd": cmd, "layer": "Plots", "field": "owner", "column": 1, "row": first, "values": values}]
        )
    return out

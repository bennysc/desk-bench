"""QGIS: how each command is done with the list of layers and the attribute table."""

from __future__ import annotations

from collections.abc import Callable
from random import Random

from . import NoRoute, Op, Step, rustgis
from .rustgis import CASE_VIEW, FILE, Look, hidden, setup

__all__ = ["CASE_VIEW", "FILE", "RECIPES", "Look", "cases", "hidden", "recipe", "setup"]


def do_fill(s: Step, look: Look) -> list[Op]:
    """Fill a column with the bar above a layer's table, which works out a value for every row."""
    if set(s) != {"cmd", "layer", "field", "column", "row", "values"}:
        raise NoRoute("this way to fill a column has no recipe")
    first, field = s["row"] + 1, f'"{s["field"]}"'
    values = ", ".join(f"'{v}'" for v in s["values"])
    here = f'"fid" >= {first} and "fid" < {first + len(s["values"])}'
    return [
        ["layer", s["layer"]],
        ["tool", "mActionToggleEditing"],
        ["key", "F6"],
        ["tool", "mFieldCombo"],
        ["say", s["field"]],
        ["tool", "mUpdateExpressionText"],
        ["type", f'if({here}, array_get(array({values}), "fid" - {first}), {field})'],
        ["tool", "mRunFieldCalc"],
    ]


RECIPES: dict[str, Callable[[Step, Look], list[Op]]] = {"fill": do_fill}


def recipe(step: Step, look: Look) -> list[Op]:
    if step["cmd"] not in RECIPES:
        raise NoRoute(f"{step['cmd']} has no recipe")
    return RECIPES[step["cmd"]](step, look)


def cases(cmd: str, rng: Random) -> list[list[Step]]:
    return rustgis.cases(cmd, rng)

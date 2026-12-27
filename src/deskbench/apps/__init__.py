"""One module per app: how its commands are done by mouse and keyboard.

Each has `Look` (what is there just before a step), `recipe` (a command as mouse and keyboard actions), `setup` (what to
run once the start file is open), `hidden` (shapes nobody could see at the start), and `RECIPES`, `CASE_VIEW` and
`cases` for testing the recipes.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

Step = dict[str, Any]
Op = list[Any]


class NoRoute(ValueError):
    """There is no reliable way to do this by mouse and keyboard."""


def module(app: str, setup: str = "") -> Any:
    """Work by hand has a table of its own, since nothing exact can be typed there."""
    return import_module(f"{__name__}.{app}" + ("_by_hand" if setup.endswith("by-hand") else ""))

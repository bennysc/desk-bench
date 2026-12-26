"""The original slice task, until task files exist."""

from __future__ import annotations

import sys
from typing import Any

from .env import ROOT

sys.path.insert(0, str(ROOT / "slice"))
from facts import facts, grade  # type: ignore[import-not-found]  # noqa: E402

HOLES = [(10, 10, 3), (90, 10, 3), (90, 50, 3), (10, 50, 3), (50, 30, 8)]
PROMPT = (
    "Draw a 100 x 60 mm plate with its lower-left corner at 0,0. Add four 3 mm radius holes 10 mm in from each "
    "corner and one 8 mm radius hole in the centre."
)
SETUP: list[tuple[str, dict[str, Any]]] = [
    ("new", {"metric": True}),
    ("zoom", {"mode": "window", "p1": [-20, -60], "p2": [140, 80]}),
]
GOAL = sorted(
    [("poly", (0.0, 0.0), (0.0, 60.0), (100.0, 60.0), (100.0, 0.0))]
    + [("circle", float(x), float(y), float(r)) for x, y, r in HOLES],
    key=str,
)


def score(entities: list[dict[str, Any]]) -> dict[str, Any]:
    got = facts(entities)
    return {**grade(got, GOAL), "got": [list(g) for g in got]}

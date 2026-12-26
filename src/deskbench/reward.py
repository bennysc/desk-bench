"""A training signal for every step, read from the drawing alone. Kept apart from the benchmark's grade.

The value of a drawing is the work it contains: shapes added that should be there, shapes removed that should go, less
damage to shapes that should have stayed and clutter that nobody asked for. A step earns the change in that value, so
undoing something gives back exactly what it earned, and drawing and erasing the same thing earns nothing.

- How the model did it plays no part. Any clicks, order or tools that give the same drawing give the same reward.
- A new request changes the goal. A step is always judged by the goal the model knew when it acted, so the request
  itself never costs anything.
- A shape that is nearly right earns part of its credit. The benchmark never gives any.
- The agent never sees any of this.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .geometry import TOLERANCE, Fact, _unmatched, error, facts
from .runlog import entity_key, read_jsonl
from .task import LOOSE, Task

Entities = list[dict[str, Any]]


@dataclass(frozen=True)
class Weights:
    progress: float = 0.3  # for a run that does all the work, spread over its steps
    passed: float = 0.7  # at the end, only for a drawing that is right. The larger part, so half a job never pays best
    near: float = 0.5  # most a shape can earn while it is not right yet. 0 turns this off
    damage: float = 1.0  # per shape that should have been left alone, against 1 for a shape of the work
    clutter: float = 0.5  # per shape nobody asked for


def nearness(off: float, tol: float = TOLERANCE) -> float:
    """1 at the tolerance, falling to 0 at 5 mm. Each tenfold improvement is worth the same."""
    if off >= LOOSE:
        return 0.0
    return min(1.0, 1 - math.log(max(off, tol) / tol) / math.log(LOOSE / tol))


def value(got: list[Fact], begin: list[Fact], goal: list[Fact], w: Weights, tol: float = TOLERANCE) -> float:
    """How much of the work is in the drawing, counted in shapes."""
    add, remove = _unmatched(goal, begin, tol), _unmatched(begin, goal, tol)
    keep = _unmatched(goal, add, tol)
    broken = len(_unmatched(keep, got, tol))
    rest = _unmatched(got, keep, tol)
    gone = _unmatched(remove, rest, tol)
    rest = _unmatched(rest, remove, tol)  # an old shape still in its place is no attempt at a new one
    missing = _unmatched(add, rest, tol)
    rest = _unmatched(rest, add, tol)
    done = float(len(add) - len(missing) + len(gone))
    pairs = sorted((error(f, g), i, j) for i, f in enumerate(missing) for j, g in enumerate(rest))
    used_f, used_g = set(), set()
    for off, i, j in pairs:
        if off < LOOSE and w.near and i not in used_f and j not in used_g:
            done += w.near * nearness(off, tol)
            used_f.add(i)
            used_g.add(j)
    clutter = len(rest) - len(used_g)
    return done - w.damage * broken - w.clutter * clutter


class Reward:
    """Feed it the drawing after every step. `total` is 1 for a perfect run."""

    def __init__(self, task: Task, weights: Weights | None = None) -> None:
        self.w, self.tol = weights or Weights(), task.tolerance
        self.begin = [Fact.of(f) for f in task.begin]
        self.goals = [[Fact.of(f) for f in g] for g in (task.goal, *(s.goal for s in task.stages))]
        # All the work a perfect run does, request by request.
        self.work = sum(
            value(goal, self.begin, goal, self.w, self.tol) - value(old, self.begin, goal, self.w, self.tol)
            for old, goal in zip([self.begin, *self.goals], self.goals, strict=False)
        )
        self.now = self.begin
        self.steps: list[float] = []

    def step(self, entities: Entities, requests: int) -> float:
        """`requests` is how many had been sent before the model took this step."""
        new, goal = facts(entities), self.goals[requests]
        change = value(new, self.begin, goal, self.w, self.tol) - value(self.now, self.begin, goal, self.w, self.tol)
        self.now = new
        earned = round(self.w.progress * change / self.work, 5) if self.work else 0.0
        self.steps.append(earned)
        return earned

    def finish(self, passed: bool) -> dict[str, Any]:
        end = self.w.passed if passed else 0.0
        return {"steps": self.steps, "end": end, "total": round(sum(self.steps) + end, 4)}


def drawings(run: Path) -> list[tuple[int, Entities]]:
    """The drawing after every step of a finished run, put back together from its log."""
    now: dict[str, Any] = {}
    out = []
    for row in read_jsonl(run / "env.jsonl"):
        for e in row["diff"]["removed"]:
            now.pop(entity_key(e), None)
        for c in row["diff"]["changed"]:
            now.pop(entity_key(c["before"]), None)
            now[entity_key(c["after"])] = c["after"]
        for e in row["diff"]["added"]:
            now[entity_key(e)] = e
        out.append((row["step"], list(now.values())))
    return out


def from_log(run: Path, task: Task, result: dict[str, Any], weights: Weights | None = None) -> dict[str, Any]:
    """The same signal for a run that is already over, also with other weights than it was made with."""
    reward = Reward(task, weights)
    sent = result.get("request_steps", [])
    for step, entities in drawings(run)[1:]:
        reward.step(entities, sum(s < step for s in sent))
    return reward.finish(bool(result["valid"] and result["grade"]["passed"]))

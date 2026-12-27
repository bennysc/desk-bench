"""The oracle: a compiled run that takes the test exactly as a model does.

It answers through the same messages and the same actions, and only acts on a change after it has been told about it.
Unlike a model it may look up where a button or a point of the drawing is on screen.
"""

from __future__ import annotations

import json
import math
from typing import Any

from .actions import CoordSpace
from .apps import module
from .env import ContainerEnv
from .task import Op, Step, Task


def compile_steps(
    steps: list[Step], states: list[Any], names: list[Any], view: Any, app: str = "cadcraft", setup: str = ""
) -> list[list[Op]]:
    """Mouse and keyboard steps for each command. `states` and `names` are from just before each one."""
    out, m = [], module(app, setup)
    for step, state, name in zip(steps, states, names, strict=True):
        out.append(m.recipe(step, m.Look(state, name, view)))
        if step["cmd"] == "view":
            view = [step["p1"], step["p2"]]
    return out


def to_call(op: Op, env: ContainerEnv) -> tuple[str, dict[str, Any]]:
    if op[0] == "tool":
        x, y = env.call("button", label=op[1])
        return "click", {"x": x, "y": y}
    if op[0] == "at":
        x, y = env.call("pixel", x=op[1], y=op[2])
        return "click", {"x": x, "y": y}
    if op[0] == "on":  # a place in a 3D design
        x, y = env.call("spot", world=op[1])
        return "click", {"x": x, "y": y}
    if op[0] == "clear":  # the place among these that is best clear of a hole and of the box with its size beside it
        hx, hy = env.call("spot", world=op[1])
        spots = [env.call("spot", world=p) for p in op[2]]
        free = [(x, y) for x, y in spots if not (-15 < x - hx < 170 and abs(y - hy) < 45)]
        x, y = max(free or spots, key=lambda s: math.dist(s, (hx, hy)))
        return "click", {"x": x, "y": y}
    if op[0] == "pull":  # a wire from one plug to another
        (x1, y1), (x2, y2) = (env.call("spot", **plug) for plug in op[1:])
        return "drag", {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
    if op[0] == "layer":  # its name in the list of layers
        x, y = env.call("spot", layer=op[1])
        return "click", {"x": x, "y": y}
    if op[0] == "cell":  # of a table
        x, y = env.call("spot", cell=op[1:])
        return "click", {"x": x, "y": y}
    if op[0] == "node":
        x, y = env.call("spot", node=op[1])
        return "click", {"x": x, "y": y}
    if op[0] == "field":
        x, y = env.call("spot", field=op[1], part=op[2])
        return "click", {"x": x, "y": y}
    if op[0] == "foot":  # the end of the panel with a node's settings
        x, y = env.call("spot", field="panel", part=0)
        return "scroll", {"x": x, "y": y, "direction": "down", "amount": 20}
    if op[0] == "end":  # scroll a panel to its end, which does not depend on how far a notch goes
        x, y = env.call("button", label=op[1])
        return "scroll", {"x": x, "y": y, "direction": op[2], "amount": 20}
    if op[0] == "type":
        return "type", {"text": op[1]}
    if op[0] == "say":
        return "type", {"text": op[1] + "\n"}
    if op[0] == "key":
        return "key", {"keys": op[1]}
    raise ValueError(f"unknown step {op[0]!r}")


class Scripted:
    """An agent without a model behind it. It gets the same messages and answers with the same tool calls."""

    id = short = "scripted"
    coords: CoordSpace = "pixels"
    n = 0

    def next(self, news: str, env: ContainerEnv) -> tuple[str, dict[str, Any]]:
        raise NotImplementedError

    def reply(self, messages: list[dict[str, Any]], env: ContainerEnv) -> dict[str, Any]:
        name, args = self.next(" ".join(p.get("text", "") for p in messages[-1]["content"]), env)
        self.n += 1
        call = {"id": f"s{self.n}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
        return {"choices": [{"message": {"content": None, "tool_calls": [call]}, "finish_reason": "tool_calls"}]}


class Oracle(Scripted):
    id = short = "oracle"

    def __init__(self, task: Task) -> None:
        self.todo = list(task.oracle)
        self.later = {s.prompt: s.oracle for s in task.stages}

    def next(self, news: str, env: ContainerEnv) -> tuple[str, dict[str, Any]]:
        for prompt in [p for p in self.later if p in news]:
            self.todo += self.later.pop(prompt)
        return to_call(self.todo.pop(0), env) if self.todo else ("done", {"summary": "Finished."})

"""Does a scripted solution with the mouse and keyboard, through the same actions a model has.

It may look up where buttons are, which a model cannot. It never edits the drawing any other way.
"""

from __future__ import annotations

from .env import ContainerEnv
from .task import Op


def perform(env: ContainerEnv, ops: list[Op]) -> int:
    """Returns how many actions were still unsettled when their time ran out."""
    late = 0

    def act(name: str, **args: object) -> None:
        nonlocal late
        late += not env.act(name, dict(args))["settled"]

    for op in ops:
        if op[0] == "tool":
            x, y = env.call("button", label=op[1])
            act("click", x=x, y=y)
        elif op[0] == "say":
            act("type", text=op[1] + "\n")
        elif op[0] == "key":
            act("key", keys=op[1])
        elif op[0] == "at":
            px, py = env.call("pixel", x=op[1], y=op[2])
            act("click", x=px, y=py)
        else:
            raise ValueError(f"unknown step {op[0]!r}")
    return late

"""Does compiled steps directly, outside a run, for checking them one at a time."""

from __future__ import annotations

from .env import ContainerEnv
from .oracle import to_call
from .task import Op


def perform(env: ContainerEnv, ops: list[Op]) -> int:
    """Returns how many actions were still unsettled when their time ran out."""
    return sum(not env.act(*to_call(op, env))["settled"] for op in ops)

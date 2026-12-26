"""Two logs per run that share step numbers and a clock.

agent.jsonl   what the model was sent, said and did, with tokens, cost and provider
env.jsonl     what changed in the app after each action; the agent never sees it
shots/        the exact screenshots the agent saw
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

State = dict[str, Any]


def entity_key(e: dict[str, Any]) -> str:
    return str(e.get("handle") or e.get("id") or json.dumps(e.get("geometry"), sort_keys=True))


def diff(before: State | None, after: State) -> dict[str, Any]:
    """Objects added, changed and removed, plus which other parts of the state moved."""
    old = {entity_key(e): e for e in before["entities"]} if before else {}
    new = {entity_key(e): e for e in after["entities"]}
    out: dict[str, Any] = {
        "added": [new[k] for k in new if k not in old],
        "removed": [old[k] for k in old if k not in new],
        "changed": [{"before": old[k], "after": new[k]} for k in new if k in old and old[k] != new[k]],
    }
    if before:
        out["moved"] = [k for k in ("view", "window", "canvas", "focus", "undo") if before.get(k) != after.get(k)]
    return out


class RunLog:
    def __init__(self, path: Path) -> None:
        self.path = path
        (path / "shots").mkdir(parents=True, exist_ok=False)
        self.t0 = time.time()
        self.last: State | None = None

    def _append(self, name: str, row: dict[str, Any]) -> None:
        with (self.path / name).open("a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time() - self.t0, 3), **row}) + "\n")

    def shot(self, step: int, png: bytes) -> None:
        (self.path / "shots" / f"{step:03}.png").write_bytes(png)

    def agent(self, step: int, **row: Any) -> None:
        self._append("agent.jsonl", {"step": step, **row})

    def env(self, step: int, state: State, **row: Any) -> dict[str, Any]:
        d = diff(self.last, state)
        self.last = state
        rest = {k: v for k, v in state.items() if k != "entities"}
        self._append("env.jsonl", {"step": step, **row, "diff": d, "objects": len(state["entities"]), "state": rest})
        return d

    def write(self, name: str, data: Any) -> None:
        (self.path / name).write_text(json.dumps(data, indent=1), encoding="utf-8")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

"""How the run was done, read from the logs and kept apart from whether the drawing is right.

These are counts, not faults. A way of working is only judged when a task's own prompt asks for it.
"""

from __future__ import annotations

from typing import Any

IDLE = "Command:"


def typed_commands(agent: list[dict[str, Any]], env: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Steps that typed letters while no command was running, which is how a command name is entered.

    Letters typed while a command is asking for something are answers to its prompt, so they do not count.
    """
    prompt_after = {r["step"]: r["state"]["cmdline"]["prompt"] for r in env}
    out, prompt = [], prompt_after.get(0, IDLE)
    for row in agent:
        a = row.get("action") or {}
        text = a.get("args", {}).get("text", "") if a.get("name") == "type" else ""
        if a.get("name") == "key" and len(a["args"]["keys"]) == 1:
            text = a["args"]["keys"]
        if prompt.strip() == IDLE and any(c.isalpha() for c in text):
            out.append({"step": row["step"], "typed": text})
        prompt = prompt_after.get(row["step"], prompt)
    return out

"""The model track: the same small loop for every model. One screenshot in, one action out."""

from __future__ import annotations

import base64
import json
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import method
from .actions import TOOLS, BadAction, parse
from .env import ROOT, ContainerEnv, EnvError, Setup
from .geometry import TOLERANCE
from .models import Model, ProviderError, chat
from .oracle import Scripted
from .runlog import RunLog, read_jsonl
from .task import CANARY, Task, ready, score

SYSTEM = """You are using a CAD application through its window. You see a screenshot and act with a mouse and keyboard.

- Call exactly one tool per turn. After each action you get a new screenshot.
- Positions are {coords}. The top-left corner is 0,0.
- You may zoom, pan, undo and correct mistakes freely. Only the final drawing is judged, and it must contain what \
was asked for and nothing else.
- The user may send a new message while you work. Do what it asks as well.
- Call done when the task is finished. You have at most {steps} turns."""
NEWS = "New message from the user: "
# Endings that say something about the model. Any other ending is ours or the provider's: repeat the run.
VALID_ENDS = ("done", "step_limit", "no_action")
COORDS = {
    "pixels": "whole pixels in the {w} x {h} screenshot",
    "norm1000": "scaled to 0-1000 in both directions, whatever the screenshot size",
}


@dataclass(frozen=True)
class Limits:
    steps: int = 100
    # Only a guard against runaway spending. A run that hits it is not a model failure and must be repeated.
    cost_usd: float = 6.0
    keep_shots: int = 3  # after old screenshots are dropped
    max_shots: int = 12  # they pile up to this many first
    idle_turns: int = 3  # turns in a row without a usable action


def image_part(png: bytes) -> dict[str, Any]:
    return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(png).decode()}}


def trimmed(messages: list[dict[str, Any]], keep: int, most: int) -> list[dict[str, Any]]:
    """Keep every word of the history but only the newest screenshots, between `keep` and `most` of them.

    Old ones are dropped in batches. Dropping one per turn changes the start of the conversation every
    turn, so nothing is ever read from the provider's prompt cache. What a model sees depends only on
    the turn number, so it is the same for all of them.
    """
    shots = [i for i, m in enumerate(messages) if m.get("_shot")]
    batch = most - keep + 1
    drop = set(shots[: batch * max(0, -(-(len(shots) - most) // batch))])
    out = []
    for i, m in enumerate(messages):
        m = {k: v for k, v in m.items() if k != "_shot"}
        if i in drop:
            m["content"] = [p for p in m["content"] if p["type"] == "text"] + [
                {"type": "text", "text": "[older screenshot]"}
            ]
        out.append(m)
    return out


def run_task(
    task: Task,
    model: Model | Scripted,
    setup: Setup = "standard",
    out: Path | None = None,
    limits: Limits | None = None,
    size: tuple[int, int] = (1920, 1080),
    tolerance: float = TOLERANCE,
) -> dict[str, Any]:
    limits = limits or Limits()
    stamp = f"{datetime.now(UTC):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
    log = RunLog((out or ROOT / "runs") / f"{task.id}_{model.short}_{stamp}")
    meta = {
        "task": task.id,
        "template": task.template,
        "kind": task.kind,
        "setup": setup,
        "prompt": task.prompt,
        "model": model.id,
        "short": model.short,
        "coords": model.coords,
        "size": size,
    }
    log.write("meta.json", {"canary": CANARY, **meta, "limits": vars(limits), "started": datetime.now(UTC).isoformat()})
    res: dict[str, Any] = {
        **meta,
        "run": log.path.name,
        "end": "",
        "steps": 0,
        "cost": 0.0,
        "tokens_in": 0,
        "tokens_out": 0,
        "bad_actions": 0,
        "requests_sent": 0,
        "cut_off": 0,
        "late": 0,
        "tokens_cached": 0,
        "tokens_reasoning": 0,
        "model_seconds": 0.0,
        "app_seconds": 0.0,
    }
    t0 = time.time()
    try:
        with ContainerEnv(setup) as env:
            env.reset(size, 1, task.setup, task.start)
            state = env.state()
            log.env(0, state, action=None)
            at_change = None
            try:
                at_change = _loop(task, model, env, log, limits, size, res)
            except ProviderError as ex:
                res.update(end="provider_error", error=str(ex))
            state = env.state()
            log.env(res["steps"] + 1, state, action="final")
            log.shot(res["steps"] + 1, env.screenshot())
            res["grade"] = score(task, env.flat_entities(), res["requests_sent"], at_change, tolerance)
            res["typed_commands"] = method.typed_commands(
                read_jsonl(log.path / "agent.jsonl"), read_jsonl(log.path / "env.jsonl")
            )
    except EnvError as ex:
        res.update(end="app_exited" if ex.app_dead else "harness_error", error=str(ex)[:1500])
    res["seconds"] = round(time.time() - t0, 1)
    res["cost"] = round(res["cost"], 5)
    res["valid"] = res["end"] in VALID_ENDS
    log.write("result.json", res)
    return res


def _loop(
    task: Task,
    model: Model | Scripted,
    env: ContainerEnv,
    log: RunLog,
    limits: Limits,
    size: tuple[int, int],
    res: dict[str, Any],
) -> list[dict[str, Any]] | None:
    """Returns what was in the drawing when the first change was sent, if one was."""
    at_change: list[dict[str, Any]] | None = None
    coords = COORDS[model.coords].format(w=size[0], h=size[1])
    png = env.screenshot()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM.format(coords=coords, steps=limits.steps)},
        {
            "role": "user",
            "content": [{"type": "text", "text": "Task: " + task.prompt}, image_part(png)],
            "_shot": True,
        },
    ]
    idle = 0
    for step in range(1, limits.steps + 1):
        res["steps"] = step
        log.shot(step, png)
        t = time.time()
        sending = trimmed(messages, limits.keep_shots, limits.max_shots)
        if isinstance(model, Scripted):
            data = model.reply(sending, env)
        else:
            data = chat(model, sending, TOOLS, session=log.path.name)
        msg, usage = data["choices"][0]["message"], data.get("usage") or {}
        res["cost"] += usage.get("cost") or 0
        res["tokens_in"] += usage.get("prompt_tokens") or 0
        res["tokens_out"] += usage.get("completion_tokens") or 0
        res["tokens_cached"] += (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
        res["tokens_reasoning"] += (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
        res["model_seconds"] = round(res["model_seconds"] + time.time() - t, 2)
        calls = msg.get("tool_calls") or []
        seen: dict[str, Any] = {
            "text": msg.get("content"), "reasoning": msg.get("reasoning"),
            "calls": [{"name": c["function"]["name"], "arguments": c["function"]["arguments"]} for c in calls],
            "finish": data["choices"][0].get("finish_reason"), "provider": data.get("provider"),
            "usage": usage, "model_s": round(time.time() - t, 2),
        }  # fmt: skip
        keep = {k: msg[k] for k in ("content", "tool_calls", "reasoning_details") if msg.get(k)}
        messages.append({"role": "assistant", "content": None, **keep})
        if not calls:
            idle += 1
            cut = seen["finish"] == "length"
            res["cut_off"] += cut
            log.agent(step, **seen, note="cut off" if cut else "no tool call")
            if idle >= limits.idle_turns:
                res["end"] = "no_action"
                return at_change
            why = "Your reply reached the length limit before it called a tool. " if cut else ""
            ask = why + "Call one tool to act, or call done if the task is finished."
            messages.append({"role": "user", "content": ask})
            continue
        for extra in calls[1:]:
            messages.append(
                {"role": "tool", "tool_call_id": extra["id"], "content": "Not run. Only one action per turn."}
            )
        name, action, news = calls[0]["function"]["name"], None, ""
        try:
            action = parse(name, json.loads(calls[0]["function"]["arguments"] or "{}"), size, model.coords)
            note = "Done."
            idle = 0
        except (BadAction, json.JSONDecodeError) as ex:
            note = f"Not run: {ex}"
            idle += 1
            res["bad_actions"] += 1
        reply = {"role": "tool", "tool_call_id": calls[0]["id"], "content": note}
        messages.insert(len(messages) - len(calls[1:]), reply)
        log.agent(step, **seen, action=vars(action) if action else None, note=note)
        if action and action.name == "done":
            res["end"] = "done"
            return at_change
        if idle >= limits.idle_turns:
            res["end"] = "no_action"
            return at_change
        if action:
            timing = env.act(action.name, action.args)
            res["late"] += not timing["settled"]
            res["app_seconds"] = round(res["app_seconds"] + timing["act_s"], 2)
            state = env.state()
            log.env(step, state, action=vars(action), **timing)
            png = env.screenshot()
            if ready(task, res["requests_sent"], state["entities"], state["cmdline"]["prompt"]):
                at_change = at_change or state["entities"]
                news = f" {NEWS}{task.stages[res['requests_sent']].prompt}"
                res["requests_sent"] += 1
                res.setdefault("request_steps", []).append(step)
        messages.append(
            {
                "role": "user",
                "content": [{"type": "text", "text": f"Screenshot after turn {step}.{news}"}, image_part(png)],
                "_shot": True,
            }
        )
        if res["cost"] >= limits.cost_usd:
            res["end"] = "cost_limit"
            return at_change
    res["end"] = "step_limit"
    return at_change

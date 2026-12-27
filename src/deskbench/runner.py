"""The model track: the same small loop for every model. One screenshot in, one action out."""

from __future__ import annotations

import base64
import json
import time
import uuid
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from . import method
from .actions import TOOLS, BadAction, CoordSpace, parse
from .apps import module
from .clis import Cli, play
from .env import NO_COMMAND_LINE, ROOT, ContainerEnv, EnvError, Setup
from .geometry import facts
from .models import Model, ProviderError, chat
from .oracle import Scripted
from .reward import Reward
from .runlog import RunLog, read_jsonl
from .task import CANARY, Task, ready, score
from .world import World

SYSTEM = """You are using a CAD application through its window. You see a screenshot and act with a mouse and keyboard.

- Call exactly one tool per turn. After each action you get a new screenshot.
- Positions are {coords}. The top-left corner is 0,0.
- You may zoom, pan, undo and correct mistakes freely. Only the final {file} is judged, and it must contain what \
was asked for and nothing else.
- Sizes and positions must be right to within {tolerance:g} mm.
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
    steps: int = 0  # 0: as many as the task allows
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
    model: Model | Scripted | Cli,
    setup: Setup | None = None,
    out: Path | None = None,
    limits: Limits | None = None,
    size: tuple[int, int] | None = None,
    tolerance: float | None = None,
) -> dict[str, Any]:
    """The screen comes from the arguments, else from the task, else from the model, else it is the usual one. The setup is the other way round."""
    limits = limits or Limits()
    limits = replace(limits, steps=limits.steps or task.max_steps)
    # A task that names its setup is only fair in that one.
    setup = cast(Setup, task.mode or setup or "standard")
    if not size and not task.world and isinstance(model, Model):
        size = model.screen
    world = World(screen=size) if size else World.of(task.world)
    size = world.screen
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
        "world": asdict(world),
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
        with ContainerEnv(setup, task.app) as env:
            env.reset(size, world.scale, task.setup, task.start, world.window, world.backdrop)
            state = env.state()
            log.env(0, state, action=None)
            desk = Desk(task, env, log, limits, size, res)
            try:
                if isinstance(model, Cli):
                    play(desk, model)
                else:
                    _loop(desk, model)
            except ProviderError as ex:
                res.update(end="provider_error", error=str(ex))
            state = env.state()
            log.env(res["steps"] + 1, state, action="final")
            log.shot(res["steps"] + 1, env.screenshot())
            entities = env.flat_entities()
            res["grade"] = score(task, entities, res["requests_sent"], desk.at_change, tolerance or task.tolerance)
            res["final"] = [f.to_json() for f in facts(entities)]
            # Taking arrays apart can still change the value of the last drawing.
            desk.reward.step(entities, res["requests_sent"])
            res["reward"] = desk.reward.finish(res["grade"]["passed"] and res["end"] in VALID_ENDS)
            actions = read_jsonl(log.path / "agent.jsonl")
            env_log = read_jsonl(log.path / "env.jsonl")
            res["typed_commands"] = [] if task.app in NO_COMMAND_LINE else method.typed_commands(actions, env_log)
            res["reached_out"] = method.reached_out(actions)
    except EnvError as ex:
        res.update(end="app_exited" if ex.app_dead else "harness_error", error=str(ex)[:1500])
    res["seconds"] = round(time.time() - t0, 1)
    res["cost"] = round(res["cost"], 5)
    res["valid"] = res["end"] in VALID_ENDS
    log.write("result.json", res)
    return res


@dataclass
class Reply:
    note: str  # what became of the action
    news: str = ""  # a new request from the user, if one arrived
    png: bytes | None = None  # the next screenshot, unless the run is over


class Desk:
    """The app during one run: takes actions, writes the logs, and passes on new requests. Same for every kind of agent."""

    def __init__(
        self, task: Task, env: ContainerEnv, log: RunLog, limits: Limits, size: tuple[int, int], res: dict[str, Any]
    ) -> None:
        self.task, self.env, self.log, self.limits, self.size, self.res = task, env, log, limits, size, res
        self.idle = 0
        self.at_change: list[dict[str, Any]] | None = None  # the drawing when the first change was sent
        self.reward = Reward(task)  # for the logs; the agent never sees it
        self.png = env.screenshot()

    def next_step(self) -> int:
        self.res["steps"] += 1
        self.log.shot(self.res["steps"], self.png)
        return int(self.res["steps"])

    def no_action(self, seen: dict[str, Any]) -> None:
        self.idle += 1
        cut = seen["finish"] == "length"
        self.res["cut_off"] += cut
        self.log.agent(self.res["steps"], **seen, note="cut off" if cut else "no tool call")
        self._check_idle()

    def _check_idle(self) -> None:
        if self.idle >= self.limits.idle_turns:
            self.res["end"] = "no_action"

    def act(self, name: str, arguments: str, coords: CoordSpace, seen: dict[str, Any]) -> Reply:
        step, res, action = self.res["steps"], self.res, None
        try:
            action = parse(name, json.loads(arguments or "{}"), self.size, coords)
            reply = Reply("Done.")
            self.idle = 0
        except (BadAction, json.JSONDecodeError) as ex:
            reply = Reply(f"Not run: {ex}")
            self.idle += 1
            res["bad_actions"] += 1
        self.log.agent(step, **seen, action=vars(action) if action else None, note=reply.note)
        if action and action.name == "done":
            res["end"] = "done"
            return reply
        self._check_idle()
        if res["end"]:
            return reply
        if action:
            timing = self.env.act(action.name, action.args)
            res["late"] += not timing["settled"]
            res["app_seconds"] = round(res["app_seconds"] + timing["act_s"], 2)
            state = self.env.state()
            earned = self.reward.step(state["entities"], res["requests_sent"])
            self.log.env(step, state, action=vars(action), reward=earned, **timing)
            self.png = self.env.screenshot()
            if ready(self.task, res["requests_sent"], state["entities"], state["cmdline"]["prompt"]):
                self.at_change = self.at_change or state["entities"]
                reply.news = self.task.stages[res["requests_sent"]].prompt
                res["requests_sent"] += 1
                res.setdefault("request_steps", []).append(step)
        reply.png = self.png
        return reply


def _loop(desk: Desk, model: Model | Scripted) -> None:
    res, limits = desk.res, desk.limits
    coords = COORDS[model.coords].format(w=desk.size[0], h=desk.size[1])
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": SYSTEM.format(
                file=module(desk.task.app).FILE, coords=coords, steps=limits.steps, tolerance=desk.task.tolerance
            ),
        },
        {
            "role": "user",
            "content": [{"type": "text", "text": "Task: " + desk.task.prompt}, image_part(desk.png)],
            "_shot": True,
        },
    ]
    while not res["end"]:
        if res["steps"] >= limits.steps:
            res["end"] = "step_limit"
            return
        step = desk.next_step()
        t = time.time()
        sending = trimmed(messages, limits.keep_shots, limits.max_shots)
        if isinstance(model, Scripted):
            data = model.reply(sending, desk.env)
        else:
            data = chat(model, sending, TOOLS, session=desk.log.path.name)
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
            desk.no_action(seen)
            why = "Your reply reached the length limit before it called a tool. " if seen["finish"] == "length" else ""
            ask = why + "Call one tool to act, or call done if the task is finished."
            messages.append({"role": "user", "content": ask})
            continue
        reply = desk.act(calls[0]["function"]["name"], calls[0]["function"]["arguments"], model.coords, seen)
        messages.append({"role": "tool", "tool_call_id": calls[0]["id"], "content": reply.note})
        for extra in calls[1:]:
            messages.append(
                {"role": "tool", "tool_call_id": extra["id"], "content": "Not run. Only one action per turn."}
            )
        if reply.png:
            news = f" {NEWS}{reply.news}" if reply.news else ""
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": f"Screenshot after turn {step}.{news}"},
                        image_part(reply.png),
                    ],
                    "_shot": True,
                }
            )
        if not res["end"] and res["cost"] >= limits.cost_usd:
            res["end"] = "cost_limit"

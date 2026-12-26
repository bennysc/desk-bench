"""The one set of actions every model gets, and the checks that turn a tool call into an action."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

CoordSpace = Literal["pixels", "norm1000"]


class BadAction(ValueError):
    """The model asked for something malformed. It is told why and the step counts."""


def _tool(name: str, description: str, props: dict[str, Any], required: list[str]) -> dict[str, Any]:
    schema = {"type": "object", "properties": props, "required": required, "additionalProperties": False}
    return {"type": "function", "function": {"name": name, "description": description, "parameters": schema}}


_X = {"type": "integer", "description": "Horizontal position in the screenshot"}
_Y = {"type": "integer", "description": "Vertical position in the screenshot"}
_BUTTON = {"type": "string", "enum": ["left", "middle", "right"], "description": "Default left"}

TOOLS: list[dict[str, Any]] = [
    _tool("click", "Click once.", {"x": _X, "y": _Y, "button": _BUTTON}, ["x", "y"]),
    _tool("double_click", "Double-click with the left button.", {"x": _X, "y": _Y}, ["x", "y"]),
    _tool("move", "Move the pointer without clicking.", {"x": _X, "y": _Y}, ["x", "y"]),
    _tool(
        "drag",
        "Press at (x1, y1), move to (x2, y2), release.",
        {"x1": _X, "y1": _Y, "x2": _X, "y2": _Y, "button": _BUTTON},
        ["x1", "y1", "x2", "y2"],
    ),
    _tool(
        "scroll",
        "Turn the mouse wheel at a position.",
        {
            "x": _X,
            "y": _Y,
            "direction": {"type": "string", "enum": ["up", "down"]},
            "amount": {"type": "integer", "description": "Wheel clicks, 1 to 20"},
        },
        ["x", "y", "direction", "amount"],
    ),
    _tool("type", "Type text on the keyboard.", {"text": {"type": "string"}}, ["text"]),
    _tool(
        "key",
        "Press one key or combination, such as Enter, Escape, Delete, ctrl+z.",
        {"keys": {"type": "string"}},
        ["keys"],
    ),
    _tool(
        "wait",
        "Wait before the next screenshot.",
        {"seconds": {"type": "number", "description": "Up to 5"}},
        ["seconds"],
    ),
    _tool("done", "Say that the task is finished.", {"summary": {"type": "string"}}, ["summary"]),
]
NAMES = {t["function"]["name"] for t in TOOLS}

_KEYS = {
    "enter": "Return", "return": "Return", "esc": "Escape", "escape": "Escape", "del": "Delete", "delete": "Delete",
    "backspace": "BackSpace", "tab": "Tab", "space": "space", "up": "Up", "down": "Down", "left": "Left",
    "right": "Right", "arrowup": "Up", "arrowdown": "Down", "arrowleft": "Left", "arrowright": "Right",
    "home": "Home", "end": "End", "pageup": "Prior", "page_up": "Prior", "pagedown": "Next", "page_down": "Next",
    "insert": "Insert", "ctrl": "ctrl", "control": "ctrl", "shift": "shift", "alt": "alt", "option": "alt",
    "cmd": "super", "meta": "super", "super": "super", "win": "super", "plus": "plus", "minus": "minus",
    "+": "plus", "-": "minus", ",": "comma", ".": "period", "/": "slash",
}  # fmt: skip


@dataclass(frozen=True)
class Action:
    name: str
    args: dict[str, Any]


def normalize_keys(keys: str) -> str:
    parts = ["+"] if keys.strip() == "+" else [p for p in keys.replace(" ", "").split("+") if p]
    out = []
    for p in parts:
        low = p.lower()
        if low in _KEYS:
            out.append(_KEYS[low])
        elif len(p) == 1 and p.isalnum():
            out.append(low if len(parts) > 1 else p)
        elif low[0] == "f" and low[1:].isdigit() and 1 <= int(low[1:]) <= 12:
            out.append(low.upper())
        else:
            raise BadAction(f"unknown key {p!r}")
    if not out:
        raise BadAction("no key given")
    return "+".join(out)


def parse(name: str, args: Any, size: tuple[int, int], space: CoordSpace) -> Action:
    """Check a tool call and convert its position to screen pixels."""
    if name not in NAMES:
        raise BadAction(f"unknown tool {name!r}")
    if not isinstance(args, dict):
        raise BadAction("arguments must be an object")
    a = dict(args)
    for key in ("x", "x1", "x2", "y", "y1", "y2"):
        tool_props = next(t for t in TOOLS if t["function"]["name"] == name)["function"]["parameters"]["properties"]
        if key not in tool_props:
            continue
        try:
            v = float(a[key])
        except (KeyError, TypeError, ValueError):
            raise BadAction(f"{name} needs a number for {key}") from None
        limit = size[0] if key[0] == "x" else size[1]
        px = round(v * limit / 1000) if space == "norm1000" else round(v)
        if not 0 <= px <= limit:
            raise BadAction(f"{key}={a[key]} is outside the screenshot")
        a[key] = min(px, limit - 1)
    if a.get("button", "left") not in ("left", "middle", "right"):
        raise BadAction("button must be left, middle or right")
    if name == "scroll":
        if a.get("direction") not in ("up", "down"):
            raise BadAction("direction must be up or down")
        a["amount"] = max(1, min(20, int(a.get("amount", 3))))
    elif name == "type":
        if not isinstance(a.get("text"), str) or not a["text"]:
            raise BadAction("type needs text")
        a["text"] = a["text"][:500]
    elif name == "key":
        a["keys"] = normalize_keys(str(a.get("keys", "")))
    elif name == "wait":
        a["seconds"] = max(0.0, min(5.0, float(a.get("seconds", 1))))
    return Action(name, a)

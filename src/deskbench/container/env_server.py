"""Runs inside the app container. One JSON request per stdin line, one JSON reply per stdout line.

The container has no network, so stdin and stdout are the only way in or out. Standard library only.
"""

import base64
import json
import os
import re
import subprocess
import sys
import time
import traceback
from typing import Any

import headless
from gui_env import Env

BUTTONS = {"left": 1, "middle": 2, "right": 3}


class Server:
    def __init__(self) -> None:
        self.e: Any = None
        self.log_at = 0
        self.box = [0, 0, 0, 0]  # where the app is on the screen

    def replay(self, parts: list[list[dict[str, Any]]]) -> dict[str, Any]:
        return headless.replay(parts)

    def reset(
        self,
        size: list[int],
        scale: float,
        setup: list[list[Any]],
        start: list[dict[str, Any]] | None = None,
        window: list[int] | None = None,
        backdrop: str = "",
    ) -> dict[str, Any]:
        """A fresh app. `start` is built without a window and opened as a file, so its steps cannot be undone.

        The app fills the screen, unless `window` gives it a place and size and a title bar.
        """
        self.e = Env(10, tuple(size), scale, fill=not window)
        self.box = [0, 0, *size]
        if window:
            self.place(window, scale)
        else:
            self.e.check(scale)
        if backdrop:
            subprocess.run(["xsetroot", "-solid", backdrop], env=self.e.env, check=True)
        # The fake mouse has no real wheel, so every notch reaches the app twice. 1.26 twice is the 1.6 of a real one.
        self.e.ex("setvar", {"name": "ZOOMFACTOR", "value": 26})
        self.fresh(setup, start)
        return {"boot_s": round(self.e.boot, 2)}

    def place(self, window: list[int], scale: float) -> None:
        """Put the window somewhere and make sure it really is there. The title bar comes on top of the size asked for."""
        e = self.e
        time.sleep(1.2)
        found = subprocess.run(["xdotool", "search", "--name", "^CADCraft"], env=e.env, capture_output=True, text=True)
        wid = found.stdout.split()[0]
        undo = ["wmctrl", "-r", "CADCraft", "-b", "remove,maximized_vert,maximized_horz"]
        subprocess.run(undo, env=e.env)
        time.sleep(0.3)
        x, y, w, h = window
        e.x("windowsize", wid, w, h, "windowmove", wid, x, y)
        last = None
        for _ in range(40):
            time.sleep(0.2)
            out = subprocess.run(["xwininfo", "-id", wid], env=e.env, capture_output=True, text=True).stdout
            read = {k.strip(): v.strip() for k, _, v in (row.partition(":") for row in out.splitlines())}
            box = [int(read[k]) for k in ("Absolute upper-left X", "Absolute upper-left Y", "Width", "Height")]
            points = e.call("ui.inspect")["window"]
            fits = abs(box[2] - w) <= 2 and abs(box[3] - h) <= 2 and abs(points[0] * scale - box[2]) < 1.5
            if fits and box == last:
                self.box = box
                return
            last = box
        raise RuntimeError(f"the window is at {last}, not {window}")

    def fresh(self, setup: list[list[Any]], start: list[dict[str, Any]] | None = None) -> None:
        """Open a start file in the running app, then run the setup commands."""
        if start:
            path = "/tmp/start.dxf"
            with open(path, "wb") as f:
                f.write(base64.b64decode(headless.replay([start])["dxf"]))
            self.e.ex("open", {"path": path})
            time.sleep(0.5)
        for command, params in setup:
            self.e.ex(command, params)
            time.sleep(0.5)
        if os.environ.get("CADCRAFT_BY_HAND") == "1":  # numbers are off, so right angles come from the lock
            self.e.ex("ortho", {"on": True})
            # Ends and centres. Where an edge lies on another one, turned by the smallest rounding error, the app finds a
            # crossing of the two anywhere along them and would snap to that.
            self.e.ex("setvar", {"name": "OSMODE", "value": 5})

    def act(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        e = self.e
        t, late = time.time(), getattr(e, "late", 0)
        if name == "wait":
            time.sleep(args["seconds"])
        else:
            before = e.frames()
            self.send(name, args)
            e.settle(before)
        return {"act_s": round(time.time() - t, 3), "settled": getattr(e, "late", 0) == late}

    def send(self, name: str, a: dict[str, Any]) -> None:
        e = self.e
        if name in ("click", "double_click"):
            f = e.frames()
            e.x("mousemove", a["x"], a["y"])
            e.settle(f, 2)
            n = 2 if name == "double_click" else 1
            e.x("click", "--repeat", n, "--delay", 90, BUTTONS[a.get("button", "left")])
        elif name == "move":
            e.x("mousemove", a["x"], a["y"])
        elif name == "drag":
            x0, y0, x1, y1 = a["x1"], a["y1"], a["x2"], a["y2"]
            e.x("mousemove", x0, y0)
            time.sleep(0.1)
            e.x("mousedown", BUTTONS[a.get("button", "left")])
            for k in range(1, 13):
                e.x("mousemove", round(x0 + (x1 - x0) * k / 12), round(y0 + (y1 - y0) * k / 12))
                time.sleep(0.03)
            e.x("mouseup", BUTTONS[a.get("button", "left")])
        elif name == "scroll":
            e.x("mousemove", a["x"], a["y"])
            e.x("click", "--repeat", a["amount"], "--delay", 60, 4 if a["direction"] == "up" else 5)
        elif name == "type":
            # The app ignores the line feed xdotool sends for a newline, and at this speed letters overtake a tab. So
            # both are pressed as keys, and the app gets time to react.
            for part in re.split("([\n\t])", a["text"].replace("\r\n", "\n")):
                if part:
                    f = e.frames()
                    if part in "\n\t":
                        e.x("key", "Return" if part == "\n" else "Tab")
                    else:
                        e.x("type", "--delay", "25", "--", part)
                    e.settle(f, 3)
        elif name == "key":
            e.x("key", "--", a["keys"])
        else:
            raise ValueError(f"unknown action {name}")

    def screenshot(self) -> dict[str, Any]:
        r = subprocess.run(["import", "-window", "root", "png:-"], env=self.e.env, capture_output=True, check=True)
        return {"png": base64.b64encode(r.stdout).decode()}

    def state(self) -> dict[str, Any]:
        """Everything the environment log records. None of it is shown to the agent."""
        e = self.e
        ui, cmd, drawing = e.call("ui.inspect"), e.call("cmdline.state"), e.call("drawing.inspect")
        with open(e.dir + "/app.log", errors="replace") as f:
            f.seek(self.log_at)
            app_log = f.read()
            self.log_at = f.tell()
        return {
            "entities": e.ex("entities", {"limit": 5000})["entities"],
            "cmdline": {"prompt": cmd["prompt"], "buffer": cmd["buffer"], "history": cmd["history"][-12:]},
            "undo": len(drawing["undo"]),
            "undo_steps": drawing["undo"][-20:],
            "view": ui["view"],
            "window": ui["window"],
            "canvas": ui["canvasRect"],
            "focus": ui["focus"].get("id"),
            "app_log": app_log[-4000:],
        }

    def button(self, label: str, max_width: float = 60, role: str = "button") -> list[int]:
        """Where a control is, in screen pixels. For our own tests and the oracle only."""
        scale = self.box[2] / self.e.call("ui.inspect")["window"][0]
        for i in self.elements():
            x, y, w, h = i["rect"]
            if i.get("visible", True) and i["role"] == role and i["label"] == label and w < max_width:
                return [self.box[0] + round((x + w / 2) * scale), self.box[1] + round((y + h / 2) * scale)]
        raise ValueError(f"no {role} labelled {label!r}")

    def pixel(self, x: float, y: float) -> list[int]:
        """Where a point of the drawing is on screen. For our own tests and the oracle only."""
        ui = self.e.call("ui.inspect")
        scale, view, (left, top, w, h) = self.box[2] / ui["window"][0], ui["view"], ui["canvasRect"]
        k = h / view["height"]
        px, py = left + w / 2 + (x - view["center"][0]) * k, top + h / 2 - (y - view["center"][1]) * k
        return [self.box[0] + round(px * scale), self.box[1] + round(py * scale)]

    def elements(self) -> list[dict[str, Any]]:
        found = self.e.call("ui.elements")
        items: list[dict[str, Any]] = found.get("elements", found) if isinstance(found, dict) else found
        return items

    def flat_entities(self) -> list[dict[str, Any]]:
        """All objects with arrays and blocks taken apart. This edits the drawing, so only call it when a run is over."""
        for _ in range(4):
            found = self.e.ex("entities", {"limit": 5000})["entities"]
            blocks = [x["handle"] for x in found if x["geometry"]["type"] == "insert"]
            if not blocks:
                break
            self.e.ex("explode", {"handles": blocks})
        return found

    def execute(self, command: str, params: dict[str, Any]) -> Any:
        return self.e.ex(command, params)

    def close(self) -> dict[str, Any]:
        if self.e:
            self.e.close()
            self.e = None
        return {}


def main(s: Any) -> None:
    out, sys.stdout = sys.stdout, sys.stderr  # nothing else may write to the reply channel
    for line in sys.stdin:
        req = json.loads(line)
        op = req.pop("op")
        try:
            reply = {"ok": True, "result": getattr(s, op)(**req)}
        except Exception as ex:
            dead = s.e is not None and s.e.app.poll() is not None
            reply = {"ok": False, "error": repr(ex)[:800], "app_dead": dead, "trace": traceback.format_exc()[-1500:]}
        out.write(json.dumps(reply) + "\n")
        out.flush()
        if op == "close":
            break


if __name__ == "__main__":
    main(Server())

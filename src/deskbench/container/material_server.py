"""The same server as env_server, for MaterialCraft. What counts is the pictures its graph puts out."""

import contextlib
import hashlib
import json
import math
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import zlib
from typing import Any

import env_server
from solid_server import TOKEN, SolidEnv, SolidServer, as_command

APP = "/opt/materialcraft/bin/materialcraft"
CELLS, SIZE = 16, 256  # a picture is judged at this size, by the mean and the spread of 16 x 16 fields
REFERENCE = "Reference"  # a picture to compare with. It is taken away before the outputs are judged.


class MaterialEnv(SolidEnv):
    app_path = APP

    def __init__(self, size: tuple[int, int], scale: float, fill: bool = True) -> None:
        super().__init__(size, scale, fill)
        self.used = 0.0

    def call(self, m: str, p: dict[str, Any] | None = None) -> Any:
        # The app hangs up after 30 s of silence, and a model may think longer than that.
        if time.time() - self.used > 15:
            self.sock.close()
            self.sock = socket.create_connection(("127.0.0.1", self.port), 5)
            self.sock.settimeout(60)
            self.f = self.sock.makefile("r")
            super().call("auth", {"token": TOKEN})
        result = super().call(m, p)
        self.used = time.time()
        return result

    def variables(self) -> dict[str, str]:
        quiet = {"MATERIALCRAFT_NO_PREFS": "1", "MATERIALCRAFT_COMPUTE": "cpu"}
        return {"MATERIALCRAFT_CONTROL_TOKEN": TOKEN, **quiet}

    def ex(self, command: str, params: dict[str, Any] | None = None) -> Any:
        return self.call("command.run", {"id": command, "params": params or {}})

    def look(self) -> dict[str, Any]:
        """What the window shows, without the times that differ every time."""
        u = self.call("ui.inspect", {"limit": 1})
        return {
            k: v for k, v in u.items() if k not in ("fps", "uiMs", "render3dMs", "widgets", "count", "view3dPicture")
        }

    def settle(self, before: int, limit: float = 10) -> None:
        t, last = time.time(), None
        while time.time() - t < limit:
            time.sleep(0.06)
            u = self.look()
            if u == last and not u["cooking"]:
                return
            last = u
        self.late = getattr(self, "late", 0) + 1

    def rest(self, limit: float = 60) -> None:
        """Wait until the app stops working in the background. After its start it draws the pictures of its library, and
        until then every action takes seconds."""

        def used() -> float:
            with open(f"/proc/{self.app.pid}/stat") as f:
                fields = f.read().split(")")[1].split()
            return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")

        t, last = time.time(), used()
        while time.time() - t < limit:
            time.sleep(0.5)
            now = used()
            if now - last < 0.15:
                return
            last = now


class MaterialServer(SolidServer):
    def __init__(self) -> None:
        super().__init__()
        self.hidden: set[str] = set()  # what the reference pictures look like, as files
        self.seen: tuple[str, list[dict[str, Any]]] = ("", [])

    def replay(self, parts: list[list[dict[str, Any]]]) -> dict[str, Any]:
        with tempfile.TemporaryDirectory(dir="/tmp") as folder:
            script: list[dict[str, Any]] = []
            for k, part in enumerate([[], *parts[1:]]):
                script += [as_command(s) for s in part]
                script.append({"id": "file.export", "params": {"dir": f"{folder}/{k}", **EXPORT}})
            batch(script, self.build(parts[0]))
            states = [read(f"{folder}/{k}") for k in range(len(parts))]
        # The names are the settings of all nodes at that time. Nodes are numbered in the order they were made.
        names, nodes = [], list[dict[str, Any]]()
        for part in parts:
            for step in part:
                if step["cmd"] == "graph.node.add":
                    nodes.append(dict(step["params"]))
                elif step["cmd"] == "graph.node.param":
                    nodes[step["id"] - 1][step["param"]] = step["value"]
            names.append([dict(n) for n in nodes])
        return {"states": states, "names": names}

    def build(self, start: list[dict[str, Any]]) -> str:
        key = json.dumps(start)
        if key not in self.built:
            folder = tempfile.mkdtemp(dir="/tmp")
            cli("new", "empty", f"{folder}/empty.sbs", "--size", str(SIZE), "--name", "Tile")
            os.makedirs(f"{folder}/start")
            batch([as_command(s) for s in start], f"{folder}/empty.sbs", f"{folder}/start/Tile.sbs")
            for s in start:
                if s.get("name") == REFERENCE and "png" in s:
                    with open(as_command(s)["params"]["path"], "rb") as f:
                        self.hidden.add(hashlib.sha256(f.read()).hexdigest())
            self.built[key] = f"{folder}/start/Tile.sbs"
        return self.built[key]

    def open(self, start: list[dict[str, Any]]) -> None:
        folder = tempfile.mkdtemp(dir="/tmp")
        shutil.copytree(os.path.dirname(self.build(start)), f"{folder}/work")
        self.e.ex("file.open", {"path": f"{folder}/work/Tile.sbs"})
        for d in self.e.ex("session.inspect")["documents"]:
            if not d["active"]:
                self.e.ex("package.close", {"document": d["id"], "discard": True})
        self.e.call("ui.set", {"windows": {"home": False}})
        self.e.rest()

    def start(self, size: list[int], scale: float, fill: bool = True) -> None:
        self.e = MaterialEnv((size[0], size[1]), scale, fill)
        t = time.time()
        while self.e.look().get("graphView") is None:  # the window is drawn
            if time.time() - t > 20:
                raise RuntimeError("the window never drew its graph")
            time.sleep(0.2)

    def entities(self) -> list[dict[str, Any]]:
        """The pictures of all outputs, worked out from a copy of the file in which the reference is black."""
        with tempfile.TemporaryDirectory(dir="/tmp") as folder:
            self.e.ex("file.saveCopyAs", {"path": f"{folder}/copy.sbs"})
            with open(f"{folder}/copy.sbs", "rb") as f:
                key = hashlib.sha256(f.read()).hexdigest()
            if key != self.seen[0]:
                for place, _, files in os.walk(folder):
                    for name in files:
                        with open(f"{place}/{name}", "rb") as f:
                            known = hashlib.sha256(f.read()).hexdigest() in self.hidden
                        if known:
                            with open(f"{place}/{name}", "wb") as f:
                                f.write(black())
                with contextlib.suppress(RuntimeError):  # a graph without outputs has no pictures
                    batch([{"id": "file.export", "params": {"dir": f"{folder}/out", **EXPORT}}], f"{folder}/copy.sbs")
                self.seen = (key, read(f"{folder}/out"))
        return [dict(e) for e in self.seen[1]]

    def state(self) -> dict[str, Any]:
        u, s = self.e.look(), self.e.ex("session.inspect")
        with open(self.e.dir + "/app.log", errors="replace") as f:
            f.seek(self.log_at)
            app_log = f.read()
            self.log_at = f.tell()
        doing = [d["key"] for d in u["dialogs"]] + [k for k, on in u["state"]["windows"].items() if on]
        doing += [k for k in ("unsaved", "nodeSearch", "drag") if u[k]]
        g = s["graph"]
        return {
            "entities": self.entities(),
            # Named like CADCraft's: "Command:" means that nothing is going on.
            "cmdline": {"prompt": f"{doing[0]}..." if doing else "Command:", "buffer": "", "history": u["toasts"]},
            "undo": len(s["history"]) if s["canUndo"] else 0,
            "nodes": [[n["id"], n["def"], n["label"], n["disabled"], n["params"]] for n in g["nodes"]],
            "wires": g["connections"],
            "selection": u["selection"],
            "view": u["state"]["graphCamera"],
            "app_log": app_log[-4000:],
        }

    def button(self, label: str, max_width: float = 60, role: str = "button") -> list[int]:
        """Where a control is on screen, by its label. For our own tests and scripted solutions only."""
        for w in self.e.call("ui.inspect", {"query": label})["widgets"]:
            if w.get("label") == label and w.get("rect") and w.get("clickable"):
                x, y, wide, high = w["rect"]
                return [round((x + wide / 2) * self.scale), round((y + high / 2) * self.scale)]
        raise ValueError(f"no control labelled {label!r}")

    def controls(self) -> list[str]:
        return sorted({w["label"] for w in self.e.call("ui.inspect")["widgets"] if w.get("label")})

    def spot(self, **where: Any) -> list[int]:
        """Where a node, one of its plugs, or a number of the selected Transformation is on screen. For scripted solutions
        only."""
        u = self.e.look()
        if "field" in where:
            return self.field(u, where["field"], where["part"])
        if "output" not in where and "port" not in where:
            x, y, wide, high = next(n["rect"] for n in u["nodes"] if n["id"] == where["node"])
            return [round((x + wide / 2) * self.scale), round((y + high / 2) * self.scale)]
        for p in u["ports"]:
            if all(p[k] == v for k, v in where.items()):
                return [round(v * self.scale) for v in p["pos"]]
        raise ValueError(f"no plug {where}")

    def field(self, u: dict[str, Any], name: str, part: int) -> list[int]:
        """The app does not tell where the fields of its Properties are, so look for the last dark bar with a title. They
        are always this far below it."""
        x, _, wide, _ = u["graphView"]
        left, right, high = x + wide, self.e.size[0] / self.scale, self.e.size[1] / self.scale
        if name == "panel":
            return [round((left + right) / 2 * self.scale), round(high / 2 * self.scale)]
        at = round((left + (right - left) * 0.8) * self.scale)
        crop = f"1x{self.e.size[1]}+{at}+0"
        r = subprocess.run(["import", "-window", "root", "-crop", crop, "-depth", "8", "gray:-"], capture_output=True, check=True, env=self.e.env)  # fmt: skip
        dark = [v < 45 for v in r.stdout]
        need, run, bar = round(14 * self.scale), 0, 0
        for y in range(round(100 * self.scale), len(dark) - round(24 * self.scale)):
            run = run + 1 if dark[y] else 0
            if run == need:
                bar = y - need // 2
        if not bar:
            raise ValueError("no section in the Properties")
        down, across = {"offset": ((53, 81)[part % 2], 0.89), "matrix": (137, (0.16, 0.4, 0.65, 0.88)[part])}[name]
        return [round((left + (right - left) * across) * self.scale), round(bar + down * self.scale)]


EXPORT = {"format": "png", "depth": 8, "size": SIZE, "pattern": "$(identifier)"}


def cli(*args: str) -> str:
    r = subprocess.run([APP + "-cli", *args], capture_output=True, text=True, timeout=120, cwd="/tmp")
    if r.returncode:
        raise RuntimeError(f"the headless run failed: {r.stderr[-200:]} {r.stdout[-500:]}")
    return r.stdout


def batch(steps: list[dict[str, Any]], start: str, save: str | None = None) -> list[Any]:
    """Run commands on a file with the app's own tool for that, without a window. Returns what each one answered."""
    script = {"open": start, "steps": [{"id": s.get("command", s.get("id")), "params": s["params"]} for s in steps]}
    with tempfile.NamedTemporaryFile("w", suffix=".json", dir="/tmp") as f:
        json.dump(script | ({"save": save} if save else {}), f)
        f.flush()
        done = json.loads(cli("batch", f.name))
    if done["failed"] is not None:
        raise RuntimeError(f"a step failed: {str(done['failed'])[:500]}")
    answers: list[Any] = done["results"]
    return answers


def black() -> bytes:
    def chunk(name: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    head = struct.pack(">IIBBBBB", 8, 8, 8, 0, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(bytes(72))) + chunk(b"IEND", b"")


def read(folder: str) -> list[dict[str, Any]]:
    """Every picture in a folder, as the mean and the spread of each field. Gray pictures have one channel."""
    out = []
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        r = subprocess.run(["convert", f"{folder}/{name}", "-alpha", "off", "-depth", "8", "rgb:-"], capture_output=True, check=True)  # fmt: skip
        raw, n = r.stdout, SIZE // CELLS
        planes = [raw[c::3] for c in range(3)]
        if planes[0] == planes[1] == planes[2]:
            planes = planes[:1]
        fields: list[float] = []
        for p in planes:
            for y in range(CELLS):
                for x in range(CELLS):
                    part = b"".join(p[(y * n + k) * SIZE + x * n : (y * n + k) * SIZE + (x + 1) * n] for k in range(n))
                    mean = sum(part) / len(part)
                    spread = math.sqrt(max(0.0, sum(v * v for v in part) / len(part) - mean * mean))
                    fields += [round(mean, 2), round(spread, 2)]
        out.append({"handle": name.rsplit(".", 1)[0], "geometry": {"type": "picture", "fields": fields}})
    return out


if __name__ == "__main__":
    env_server.main(MaterialServer())

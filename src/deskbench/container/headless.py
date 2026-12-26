"""Runs commands in the app with no window, to build start files and goals. Inside the container only."""

import base64
import hashlib
import json
import os
import subprocess
from typing import Any


class Headless:
    def __init__(self) -> None:
        self.p = subprocess.Popen(
            [os.environ.get("CADCRAFT_BIN_DIR", "/opt/cadcraft") + "/cadcraft-cli", "mcp", "--headless"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            cwd="/tmp",
            env={"CADCRAFT_CONFIG_DIR": "", "PATH": "/usr/bin", "HOME": "/tmp"},
        )
        self.n = 0
        hello = {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "gen", "version": "0"}}
        self.rpc("initialize", hello)
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def send(self, message: dict[str, Any]) -> None:
        self.p.stdin.write(json.dumps(message) + "\n")
        self.p.stdin.flush()

    def rpc(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        self.n += 1
        self.send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
        while True:
            reply = json.loads(self.p.stdout.readline())
            if reply.get("id") == self.n:
                return reply

    def tool(self, name: str, args: dict[str, Any]) -> Any:
        r = self.rpc("tools/call", {"name": name, "arguments": args})
        text = r["result"]["content"][0]["text"] if "result" in r else str(r["error"])
        if "error" in r or r["result"].get("isError"):
            raise RuntimeError(f"{name} {json.dumps(args)[:300]}: {text[:500]}")
        return json.loads(text)

    def entities(self) -> list[dict[str, Any]]:
        return self.tool("query_entities", {"limit": 5000})["entities"]

    def run(self, steps: list[dict[str, Any]], names: dict[str, list[str]]) -> None:
        """Steps look like {"id": "a", "cmd": "circle", ...params}. "@a" in a parameter is the object step a made."""

        def named(ref: str) -> list[str]:
            if ref.startswith("@circle:"):  # "@circle:x,y,r" is whichever circle is there now
                want = [float(n) for n in ref[8:].split(",")]
                for e in self.entities():
                    g = e["geometry"]
                    if g["type"] == "circle":
                        have = (g["center"]["x"], g["center"]["y"], g["radius"])
                        if max(abs(a - b) for a, b in zip(have, want, strict=True)) < 1e-6:
                            return [e["handle"]]
                raise RuntimeError(f"no circle at {ref[8:]}")
            return names[ref[1:]]

        def fill(v: Any) -> Any:
            if isinstance(v, str) and v.startswith("@"):
                return named(v)[0]
            if isinstance(v, list):
                flat: list[Any] = []
                for x in v:
                    flat += named(x) if isinstance(x, str) and x.startswith("@") else [fill(x)]
                return flat
            return v

        for step in steps:
            if step["cmd"] == "view":  # looking changes nothing
                continue
            params = {k: fill(v) for k, v in step.items() if k not in ("id", "cmd", "png")}
            if "png" in step:  # a picture travels inside the step that attaches it
                data = base64.b64decode(step["png"])
                params["path"] = f"/tmp/scan-{hashlib.sha256(data).hexdigest()[:8]}.png"
                with open(params["path"], "wb") as f:
                    f.write(data)
            r = self.tool("execute", {"command": step["cmd"], "params": params})
            if "id" in step and isinstance(r, dict):
                names[step["id"]] = r.get("handles") or [r["handle"]]


def replay(parts: list[list[dict[str, Any]]]) -> dict[str, Any]:
    """Run each part in turn on one new metric drawing.

    Returns the objects and the names of objects after each part, and the file at the end.
    """
    h = Headless()
    try:
        h.tool("new_drawing", {"metric": True})
        names: dict[str, list[str]] = {}
        states, named = [], []
        for part in parts:
            h.run(part, names)
            states.append(h.entities())
            named.append(dict(names))
        path = "/tmp/replay.dxf"
        h.tool("save", {"path": path})
        with open(path, "rb") as f:
            return {"states": states, "names": named, "dxf": base64.b64encode(f.read()).decode()}
    finally:
        h.p.kill()

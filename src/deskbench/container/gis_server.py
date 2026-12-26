"""The same server as env_server, for RustGIS. Projects are made by its command line; the open window is only ever read."""

import contextlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
from typing import Any

import env_server
from material_server import MaterialEnv
from solid_server import SolidServer

APP = "/opt/rustgis/rustgis"
PORT = 8768


def reader(sent: Any, url: str, headers: dict[str, str]) -> Any:
    head = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", **headers}
    with urllib.request.urlopen(urllib.request.Request(url, json.dumps(sent).encode(), head), timeout=20) as r:
        return json.loads(r.read())


def answer(reply: dict[str, Any]) -> Any:
    result = reply["result"]
    text = result["content"][0]["text"]
    if result.get("isError"):
        raise RuntimeError(text[:600])
    return json.loads(text)


def read(ask: Any) -> list[dict[str, Any]]:
    """Every value in every table, and how many shapes each layer has and how far they reach. An empty value is no entry,
    so that filling in something wrong is worth nothing."""
    out = []
    for layer in ask("list_layers", include_fields=True)["layers"]:
        reach = [round(x * 1e5, 1) for x in layer["extent"] or []]  # about metres
        out.append({"handle": layer["name"], "geometry": {"type": "layer", "nums": [layer["features"], *reach]}})
        fields = [f.rsplit(" (", 1)[0] for f in layer["fields"]]
        if not fields:
            continue
        for row in ask("read_features", layer=layer["name"], limit=1000)["rows"]:
            for f in fields:
                if row.get(f) not in (None, ""):
                    value = {"type": "value", "row": row["_id"], "value": f"{layer['name']}: {f} = {row[f]}"}
                    out.append({"handle": f"{layer['name']} {row['_id']} {f}", "geometry": value})
    return out


class Headless:
    """The app's own server without a window, with a project in memory."""

    def __init__(self) -> None:
        os.makedirs("/tmp/headless", exist_ok=True)
        env = {"HOME": "/tmp/headless", "PATH": "/usr/bin:/bin"}
        self.p = subprocess.Popen([APP + "-cli", "mcp"], env=env, cwd="/tmp/headless", text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)  # fmt: skip
        self.n = 0
        hello = {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "gen", "version": "0"}}
        self.rpc("initialize", hello)
        self.write({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def write(self, message: dict[str, Any]) -> None:
        self.p.stdin.write(json.dumps(message) + "\n")
        self.p.stdin.flush()

    def rpc(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        self.n += 1
        self.write({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
        while True:
            reply = json.loads(self.p.stdout.readline())
            if reply.get("id") == self.n:
                return reply

    def ask(self, tool: str, **args: Any) -> Any:
        return answer(self.rpc("tools/call", {"name": tool, "arguments": args}))


def commands(step: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """A step is one command of the app, except that `fill` sets one value after another down a column."""
    params = {k: v for k, v in step.items() if k not in ("id", "cmd")}
    if step["cmd"] != "fill":
        return [(step["cmd"], params)]
    where = {"layer": step["layer"], "field": step["field"]}
    return [("edit.setValue", {**where, "row": step["row"] + k, "value": v}) for k, v in enumerate(step["values"])]


class GisEnv(MaterialEnv):
    def __init__(self, size: tuple[int, int], scale: float, project: str, fill: bool = True) -> None:
        if scale != 1:
            raise ValueError("RustGIS has only been checked without scaling")
        self.size, self.dir, self.ps, self.late = size, "/tmp/ep", [], 0
        shutil.rmtree(self.dir, ignore_errors=True)
        for d in ("run", "home/.config/openbox"):
            os.makedirs(f"{self.dir}/{d}", mode=0o700)
        self.env = {
            "DISPLAY": ":10", "HOME": f"{self.dir}/home", "XDG_RUNTIME_DIR": f"{self.dir}/run", "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8", "LIBGL_ALWAYS_SOFTWARE": "1", "RUSTGIS_MCP_HTTP_PORT": str(PORT),
        }  # fmt: skip
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        screen = ["Xvfb", ":10", "-screen", "0", f"{size[0]}x{size[1]}x24", "-ac", "+extension", "RANDR", "-nolisten", "tcp"]  # fmt: skip
        self.ps.append(subprocess.Popen(screen, **quiet))
        while not os.path.exists("/tmp/.X11-unix/X10"):
            time.sleep(0.05)
        self.ps.append(subprocess.Popen(["openbox", "--config-file", self.window_rules(fill)], env=self.env, **quiet))
        self.start(project)

    def start(self, project: str) -> None:
        for kept in (".config/rustgis", ".local", ".cache"):  # or it offers to restore what the last run left unsaved
            shutil.rmtree(f"{self.dir}/home/{kept}", ignore_errors=True)
        os.makedirs(f"{self.dir}/home/.config/rustgis", mode=0o700)
        with open(f"{self.dir}/home/.config/rustgis/prefs.json", "w") as f:
            json.dump({"agents_control": "on"}, f)  # what lets us read the project, on a port inside the container
        self.log = open(f"{self.dir}/app.log", "a")
        t = time.time()
        self.app = subprocess.Popen([APP, "--backend", "vulkan", project], env=self.env, stdout=self.log, stderr=self.log, cwd=self.dir)  # fmt: skip
        self.ps.append(self.app)
        while True:
            with contextlib.suppress(OSError):
                if self.ask("list_layers")["layers"]:
                    break
            if self.app.poll() is not None or time.time() - t > 60:
                raise RuntimeError("the app did not start: " + open(f"{self.dir}/app.log").read()[-1500:])
            time.sleep(0.1)
        self.rest()
        self.boot = time.time() - t

    def ask(self, tool: str, **args: Any) -> Any:
        with open(f"{self.dir}/home/.config/rustgis/mcp-http.token") as f:
            token = f.read().strip()
        call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}}
        return answer(reader(call, f"http://127.0.0.1:{PORT}/mcp", {"Authorization": f"Bearer {token}"}))

    def ticks(self) -> int:
        with open(f"/proc/{self.app.pid}/stat") as f:
            fields = f.read().split(")")[1].split()
        return int(fields[11]) + int(fields[12])

    def settle(self, before: int, limit: float = 8) -> None:
        """It only draws when something changes, so it is still once it stops using the processor. A blinking cursor takes
        a moment twice a second, which leaves enough quiet in between."""
        time.sleep(0.05)
        t, quiet, last = time.time(), 0, self.ticks()
        while time.time() - t < limit:
            time.sleep(0.06)
            now = self.ticks()
            quiet = quiet + 1 if now - last <= 1 else 0
            if quiet == 3:
                return
            last = now
        self.late += 1


class GisServer(SolidServer):
    def __init__(self) -> None:
        super().__init__()
        self.other: Headless | None = None

    def replay(self, parts: list[list[dict[str, Any]]]) -> dict[str, Any]:
        self.other = self.other or Headless()
        self.other.ask("run_command", command="project.new", params={"name": "Project"})
        states: list[Any] = []
        for part in parts:
            for step in part:
                for command, params in commands(step):
                    self.other.ask("run_command", command=command, params=params)
            states.append(read(self.other.ask))
        return {"states": states, "names": [{} for _ in parts]}

    def build(self, start: list[dict[str, Any]]) -> str:
        """The start project as a file."""
        path = tempfile.mkdtemp(dir="/tmp") + "/Project.rgis"
        todo = [c for step in start for c in commands(step)]
        args = [a for command, params in todo for a in ("--cmd", f"{command}={json.dumps(params)}")]
        env = {"HOME": "/tmp/headless", "PATH": "/usr/bin:/bin"}
        done = subprocess.run([APP + "-cli", "run", *args, "--save", path], env=env, capture_output=True, text=True)
        if done.returncode or not os.path.exists(path):
            raise RuntimeError("the start project was not made: " + done.stderr[-600:])
        return path

    def reset(self, size: list[int], scale: float, setup: list[list[Any]], start: list[dict[str, Any]] | None = None,
              window: list[int] | None = None, backdrop: str = "") -> dict[str, Any]:  # fmt: skip
        if window or backdrop:
            raise ValueError("RustGIS only fills the screen so far")
        self.box, self.scale = [0, 0, *size], scale
        self.e = GisEnv((size[0], size[1]), scale, self.build(start or [BLANK]))
        time.sleep(10)  # until the messages about our own connection are gone, which no user of the app would see
        return {"boot_s": round(self.e.boot, 2)}

    def fresh(self, setup: list[list[Any]], start: list[dict[str, Any]] | None = None) -> None:
        """The app asks a person before anything else may swap its project, so it is started again instead."""
        path = self.build(start or [BLANK])
        self.e.app.kill()
        self.e.app.wait()
        self.e.start(path)

    def entities(self) -> list[dict[str, Any]]:
        return read(self.e.ask)

    def state(self) -> dict[str, Any]:
        u = self.e.ask("list_layers")
        with open(self.e.dir + "/app.log", errors="replace") as f:
            f.seek(self.log_at)
            app_log = f.read()
            self.log_at = f.tell()
        return {
            "entities": self.entities(),
            "cmdline": {"prompt": "Command:", "buffer": "", "history": []},  # it has no typed commands
            "undo": int(u["unsaved"]),
            "selection": sum(layer["selected"] for layer in u["layers"]),
            "view": [u["center"], u["scale"]],
            "app_log": app_log[-4000:],
        }

    def spot(self, **where: Any) -> list[int]:
        """Where a layer in the list is, or a cell of the open table. For scripted solutions only."""
        if "layer" in where:
            names = [layer["name"] for layer in self.e.ask("list_layers")["layers"]]
            return [108, 326 + 31 * names.index(where["layer"])]
        row, column = where["cell"]  # the first column is the number of the row; the table is as high on every screen
        return [369 + 129 * column + 60, self.box[3] - 195 + 26 * row]


BLANK = {"cmd": "layer.addDataText", "fileName": "Empty.geojson", "name": "Empty", "text": json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": {"type": "Point", "coordinates": [0, 0]}}]})}  # fmt: skip

if __name__ == "__main__":
    env_server.main(GisServer())

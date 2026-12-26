"""The same server as env_server, for QGIS. The app runs our script qgis_inside.py, which answers questions from inside."""

import json
import os
import shutil
import subprocess
import tempfile
import time
from typing import Any

import env_server
from qcad_server import Asked
from solid_server import SolidEnv, SolidServer

HERE = os.path.dirname(os.path.abspath(__file__))
BLANK = {"cmd": "layer.addDataText", "name": "Empty", "text": json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": {"type": "Point", "coordinates": [0, 0]}}]})}  # fmt: skip


class QgisEnv(SolidEnv):
    def __init__(self, size: tuple[int, int], scale: float, project: str, fill: bool = True) -> None:
        if scale != 1:
            raise ValueError("QGIS has only been checked without scaling")
        self.size, self.dir, self.ps, self.late, self.runs = size, "/tmp/ep", [], 0, 0
        shutil.rmtree(self.dir, ignore_errors=True)
        for d in ("run", "tmp", "home/.config/openbox"):
            os.makedirs(f"{self.dir}/{d}", mode=0o700)
        self.env = {
            "DISPLAY": ":10", "HOME": f"{self.dir}/home", "XDG_RUNTIME_DIR": f"{self.dir}/run", "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8", "TMPDIR": f"{self.dir}/tmp", "SERVER_FOLDER": HERE,
        }  # fmt: skip
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        # At any other density than 96 the app scales its window by itself.
        screen = ["Xvfb", ":10", "-screen", "0", f"{size[0]}x{size[1]}x24", "-dpi", "96", "-ac", "+extension", "RANDR", "-nolisten", "tcp"]  # fmt: skip
        self.ps.append(subprocess.Popen(screen, **quiet))
        while not os.path.exists("/tmp/.X11-unix/X10"):
            time.sleep(0.05)
        self.ps.append(
            subprocess.Popen(
                ["openbox", "--config-file", self.window_rules(fill, 'title="*QGIS*"')], env=self.env, **quiet
            )
        )
        self.start(project)

    def start(self, project: str) -> None:
        t = time.time()
        self.runs += 1
        shutil.rmtree(
            f"{self.dir}/home/.local", ignore_errors=True
        )  # its settings and what it remembers of the last run
        folder = f"{self.dir}/q{self.runs}"
        command = [
            "/usr/bin/qgis.bin",
            "--nologo",
            "--noversioncheck",
            "--noplugins",
            "--code",
            f"{HERE}/qgis_inside.py",
            project,
        ]
        env = {**self.env, "ASK_FOLDER": f"{folder}/ask-here"}
        self.app = Asked(folder, command, env, self.dir)
        self.ps.append(self.app.process)
        if os.environ.get("CONTROLS_ONLY"):
            self.app.ask("no_scripts")
        self.settle(0)
        self.boot = time.time() - t

    def settle(self, before: int, limit: float = 8) -> None:
        t, last = time.time(), None
        while time.time() - t < limit:
            time.sleep(0.06)
            now = self.app.ask("look")
            if now == last and not now["busy"]:
                return
            last = now
        self.late += 1


class QgisServer(SolidServer):
    def __init__(self) -> None:
        super().__init__()
        self.maker: Any = None

    def make(self, what: str, *args: Any) -> Any:
        if not self.maker:
            os.makedirs("/tmp/maker", exist_ok=True)
            env = {"HOME": "/tmp/maker", "PATH": "/usr/bin:/bin", "QT_QPA_PLATFORM": "offscreen", "LANG": "C.UTF-8"}
            with open("/tmp/maker/log", "w") as log:
                self.maker = subprocess.Popen(["/usr/bin/python3", f"{HERE}/qgis_make.py"], env=env, cwd="/tmp/maker", text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log)  # fmt: skip
        self.maker.stdin.write(json.dumps([what, args]) + "\n")
        self.maker.stdin.flush()
        line = self.maker.stdout.readline()
        if not line:
            with open("/tmp/maker/log", errors="replace") as log:
                raise RuntimeError("the project maker stopped: " + log.read()[-800:])
        reply = json.loads(line)
        if not reply["ok"]:
            raise RuntimeError(f"{what}: {reply['error']}")
        return reply["result"]

    def replay(self, parts: list[list[dict[str, Any]]]) -> dict[str, Any]:
        return {"states": self.make("replay", parts, "/tmp/maker/work"), "names": [{} for _ in parts]}

    def build(self, start: list[dict[str, Any]]) -> str:
        path: str = self.make("build", start, tempfile.mkdtemp(dir="/tmp") + "/Maps")
        return path

    def reset(self, size: list[int], scale: float, setup: list[list[Any]], start: list[dict[str, Any]] | None = None,
              window: list[int] | None = None, backdrop: str = "") -> dict[str, Any]:  # fmt: skip
        if window or backdrop:
            raise ValueError("QGIS only fills the screen so far")
        self.box, self.scale = [0, 0, *size], scale
        self.e = QgisEnv((size[0], size[1]), scale, self.build(start or [BLANK]))
        return {"boot_s": round(self.e.boot, 2)}

    def fresh(self, setup: list[list[Any]], start: list[dict[str, Any]] | None = None) -> None:
        path = self.build(start or [BLANK])
        self.e.app.process.kill()
        self.e.app.process.wait()
        self.e.start(path)

    def entities(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = self.e.app.ask("drawn")
        return found

    def state(self) -> dict[str, Any]:
        u = self.e.app.ask("look")
        with open(self.e.app.dir + "/app.log", errors="replace") as f:
            app_log = f.read()
        return {
            "entities": self.entities(),
            # Named like CADCraft's: "Command:" means that nothing is going on. A table can stay open.
            "cmdline": {
                "prompt": f"{u['modal']}..." if u["modal"] else "Command:",
                "buffer": u["typed"],
                "history": u["windows"],
            },
            "undo": u["undo"],
            "selection": u["selected"],
            "editing": u["editing"],
            "focus": u["focus"],
            "python": u["python"],
            "view": u["view"],
            "app_log": app_log[-4000:],
        }

    def works_out(self, text: str) -> list[Any]:
        """For our own tests only: what the app makes of an expression."""
        found: list[Any] = self.e.app.ask("works_out", text)
        return found

    def button(self, label: str, max_width: float = 60, role: str = "button") -> list[int]:
        """Where a control is on screen, by the name the app gives it. For our own tests and scripted solutions only."""
        found: list[int] = self.e.app.ask("control", label)
        return found

    def spot(self, **where: Any) -> list[int]:
        """Where a layer in the list is, or a cell of the open table. For scripted solutions only."""
        found: list[int] = self.e.app.ask("layer", where["layer"]) if "layer" in where else self.e.app.ask("cell", *where["cell"])  # fmt: skip
        return found


if __name__ == "__main__":
    env_server.main(QgisServer())

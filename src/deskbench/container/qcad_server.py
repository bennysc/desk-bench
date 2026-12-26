"""The same server as env_server, for QCAD. The app runs our script qcad.js, which answers questions from inside."""

import json
import os
import shutil
import subprocess
import time
from typing import Any

import env_server
from solid_server import SolidEnv, SolidServer

APP = "/opt/qcad"
SCRIPT = os.path.dirname(os.path.abspath(__file__)) + "/qcad.js"


class Asked:
    """A running app with a script of ours inside, and a folder through which that script can be asked."""

    def __init__(self, folder: str, command: list[str], env: dict[str, str], cwd: str) -> None:
        self.dir = folder
        os.makedirs(f"{folder}/ask-here")
        self.log = open(f"{folder}/app.log", "w")
        self.process = subprocess.Popen(command, env=env, stdout=self.log, stderr=self.log, cwd=cwd)

    def ask(self, what: str, *args: Any, limit: float = 60) -> Any:
        ask, answer = f"{self.dir}/ask-here/ask", f"{self.dir}/ask-here/answer"
        with open(ask + ".new", "w") as f:
            json.dump([what, args], f)
        os.rename(ask + ".new", ask)
        t = time.time()
        while not os.path.exists(answer):
            if self.process.poll() is not None or time.time() - t > limit:
                with open(f"{self.dir}/app.log", errors="replace") as f:
                    raise RuntimeError(f"no answer to {what}: {f.read()[-800:]}")
            time.sleep(0.003)
        with open(answer) as f:
            reply = json.load(f)
        os.remove(answer)
        if not reply["ok"]:
            raise RuntimeError(f"{what}: {reply['error']}")
        return reply.get("result")

    def poll(self) -> int | None:
        return self.process.poll()


def qcad(folder: str, env: dict[str, str], *args: str) -> Asked:
    command = [f"{APP}/release/qcad-bin", "-allow-multiple-instances", "-locale", "en", *args, "-exec", SCRIPT]
    return Asked(folder, [*command, f"{folder}/ask-here"], {**env, "LD_LIBRARY_PATH": f"{APP}/release"}, APP)


class QcadEnv(SolidEnv):
    def __init__(self, size: tuple[int, int], scale: float, fill: bool = True) -> None:
        if scale != 1:
            raise ValueError("QCAD has only been checked without scaling")
        self.size, self.dir, self.ps, self.late = size, "/tmp/ep", [], 0
        shutil.rmtree(self.dir, ignore_errors=True)
        for d in ("run", "home/.config/openbox"):
            os.makedirs(f"{self.dir}/{d}", mode=0o700)
        self.env = {
            "DISPLAY": ":10", "HOME": f"{self.dir}/home", "XDG_RUNTIME_DIR": f"{self.dir}/run", "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8",
        }  # fmt: skip
        if os.environ.get("CADCRAFT_CONTROLS_ONLY") == "1":
            self.env["QCAD_CONTROLS_ONLY"] = "1"  # fields for numbers take sums, but no programs
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        screen = ["Xvfb", ":10", "-screen", "0", f"{size[0]}x{size[1]}x24", "-ac", "+extension", "RANDR", "-nolisten", "tcp"]  # fmt: skip
        self.ps.append(subprocess.Popen(screen, **quiet))
        while not os.path.exists("/tmp/.X11-unix/X10"):
            time.sleep(0.05)
        self.ps.append(subprocess.Popen(["openbox", "--config-file", self.window_rules(fill)], env=self.env, **quiet))
        t = time.time()
        self.app = qcad(self.dir, self.env)
        self.ps.append(self.app.process)
        self.app.ask("windows_ready")
        self.boot = time.time() - t

    def settle(self, before: int, limit: float = 8) -> None:
        t, last = time.time(), None
        while time.time() - t < limit:
            time.sleep(0.05)
            now = self.app.ask("look")
            if now == last:
                return
            last = now
        self.late += 1


class QcadServer(SolidServer):
    def __init__(self) -> None:
        super().__init__()
        self.other: Asked | None = None

    def replay(self, parts: list[list[dict[str, Any]]], save: str = "") -> dict[str, Any]:
        """In a second copy of the app that shows no window."""
        if not self.other:
            home = "/tmp/other/home"
            shutil.rmtree("/tmp/other", ignore_errors=True)
            os.makedirs(home)
            quiet = {"HOME": home, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "QT_QPA_PLATFORM": "offscreen"}
            self.other = qcad("/tmp/other", quiet, "-no-show")
        made: dict[str, Any] = self.other.ask("replay", parts, save)
        return made

    def start(self, size: list[int], scale: float, fill: bool = True) -> None:
        self.e = QcadEnv((size[0], size[1]), scale, fill)
        if os.environ.get("CADCRAFT_CONTROLS_ONLY") == "1":
            self.e.app.ask("noScripts")

    def open(self, start: list[dict[str, Any]]) -> None:
        path = "/tmp/ep/Drawing.dxf"
        self.replay([start], path)
        self.e.app.ask("open", path)

    def fresh(self, setup: list[list[Any]], start: list[dict[str, Any]] | None = None) -> None:
        self.open(start or [])
        self.e.settle(0)
        for method, params in setup:
            self.e.app.ask(method, *params["args"])
        self.e.settle(0)

    def entities(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = self.e.app.ask("drawn")
        return found

    def state(self) -> dict[str, Any]:
        u = self.e.app.ask("look")
        with open(self.e.dir + "/app.log", errors="replace") as f:
            f.seek(self.log_at)
            app_log = f.read()
            self.log_at = f.tell()
        doing = [*u["dialogs"], *([u["menu"]] if u.get("menu") else []), *([u["doing"]] if u["doing"] else [])]
        return {
            "entities": self.entities(),
            # Named like CADCraft's: "Command:" means that nothing is going on.
            "cmdline": {
                "prompt": f"{doing[0]}..." if doing else "Command:",
                "buffer": u.get("buffer", ""),
                "history": u.get("history", "").split("\n")[-12:],
            },  # fmt: skip
            "undo": u.get("undo", 0),
            "selection": u.get("selected", 0),
            "view": u.get("view"),
            "app_log": app_log[-4000:],
        }

    def button(self, label: str, max_width: float = 60, role: str = "button") -> list[int]:
        """Where a control is on screen, by the name the app gives it. For our own tests and scripted solutions only."""
        found: list[int] = self.e.app.ask("control", label)
        return found

    def pixel(self, x: float, y: float) -> list[int]:
        found: list[int] = self.e.app.ask("pixel", x, y)
        return found


if __name__ == "__main__":
    env_server.main(QcadServer())

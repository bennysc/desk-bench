"""Host side of one app container."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import threading
import uuid
from collections import deque
from pathlib import Path
from types import TracebackType
from typing import Any, Literal

ROOT = Path(__file__).resolve().parents[2]
APPS = {
    "cadcraft": (os.environ.get("DESKBENCH_IMAGE", "deskbench/cadcraft:app"), "env_server.py"),
    "solidcraft": ("deskbench/solidcraft:app", "solid_server.py"),
    "materialcraft": ("deskbench/materialcraft:app", "material_server.py"),
    "qcad": ("deskbench/qcad:app", "qcad_server.py"),
    "rustgis": ("deskbench/rustgis:app", "gis_server.py"),
    "qgis": ("deskbench/qgis:app", "qgis_server.py"),
}
# Two switches in the app itself, never in the prompt. Commands: whether command names, scripts and LISP can be typed.
# Positions: whether numbers can be typed and are shown. With positions off only the tools to draw, edit and look are on, and
# object snaps make the work exact. Each setup is one way to set the two. Tasks carry its name.
Setup = Literal["standard", "controls", "by-hand", "commands-by-hand"]
SETTINGS: dict[Setup, tuple[bool, bool]] = {  # commands, positions
    "standard": (True, True),
    "controls": (False, True),
    "by-hand": (False, False),
    "commands-by-hand": (True, False),
}
SWITCHES: dict[str, list[str]] = {
    "standard": [],
    "controls": ["-e", "CADCRAFT_CONTROLS_ONLY=1", "-e", "CONTROLS_ONLY=1"],
    "by-hand": ["-e", "CADCRAFT_CONTROLS_ONLY=1", "-e", "CADCRAFT_BY_HAND=1"],
    "commands-by-hand": ["-e", "CADCRAFT_BY_HAND=1"],
}
# SolidCraft has no switch for the command search, which runs commands by name. It runs one at a time and cannot compute,
# so it is no shortcut for tasks that need planning.
SETUPS: dict[str, tuple[Setup, ...]] = {
    "cadcraft": ("standard", "controls", "by-hand", "commands-by-hand"),
    "solidcraft": ("standard",),
    "materialcraft": ("standard",),  # it has no typed commands
    # controls: the script console and "Run Script" are off. The command line stays, since coordinates are typed there.
    "qcad": ("standard", "controls"),
    # Its command search runs one command at a time and cannot compute. SQL needs a program that is not installed.
    "rustgis": ("standard",),
    # controls: Python is off (the console, the function editor and macros), and so are layers made with SQL and the
    # functions of expressions that amount to a language. standard: all of it works. A script there could change what the
    # app reports about itself, but that is no shortcut: the goal is not in the container.
    "qgis": ("standard", "controls"),
}


# What can be typed in each app: names of commands, scripts in any language, and exact positions. "switch" follows SETTINGS,
# and scripts always go with commands. QCAD's command line also takes coordinates, so names stay on there.
TYPED: dict[str, dict[str, str]] = {
    "cadcraft": {"commands": "switch", "scripts": "switch", "positions": "switch"},
    "solidcraft": {"commands": "on", "scripts": "none", "positions": "on"},
    "materialcraft": {"commands": "none", "scripts": "on", "positions": "on"},
    "qcad": {"commands": "on", "scripts": "switch", "positions": "on"},
    "rustgis": {"commands": "on", "scripts": "none", "positions": "on"},
    "qgis": {"commands": "on", "scripts": "switch", "positions": "on"},
}


def typed(app: str, setup: Setup) -> dict[str, str]:
    """What can be typed in an app in this setup: on, off, or none where the app has no such thing."""
    commands, positions = SETTINGS[setup]
    on = {"commands": commands, "scripts": commands, "positions": positions}
    return {k: ("on" if on[k] else "off") if rule == "switch" else rule for k, rule in TYPED[app].items()}


def setup_of(commands: bool, positions: bool) -> Setup:
    return next(name for name, on in SETTINGS.items() if on == (commands, positions))


# Here letters are what goes into the cells of a table, so typing them does not mean that a command was typed.
NO_COMMAND_LINE = {"rustgis", "qgis"}


class EnvError(RuntimeError):
    """The harness or app failed. Never counted as a model failure without a person checking."""

    def __init__(self, message: str, app_dead: bool = False) -> None:
        super().__init__(message)
        self.app_dead = app_dead


class ContainerEnv:
    """The app on its own virtual screen, in a container with no network. Talks over stdin and stdout."""

    def __init__(
        self, setup: Setup = "standard", app: str = "cadcraft", cpus: float = 2, op_timeout: float = 150
    ) -> None:
        image, server = APPS[app]
        if setup not in SETUPS[app]:
            raise ValueError(f"{app} cannot run in the {setup} setup")
        self.name = f"deskbench-{uuid.uuid4().hex[:10]}"
        self.op_timeout = op_timeout
        container_dir = Path(__file__).parent / "container"
        self.proc = subprocess.Popen(
            ["docker", "run", "-i", "--rm", "--name", self.name, "--network", "none", "--shm-size", "1g"]
            + ["--cpus", str(cpus), "--memory", "4g", "--cap-drop", "ALL", "--security-opt", "no-new-privileges"]
            # LISP typed into the app can write files. So nothing but /tmp can be written, and the app is not root.
            + ["--read-only", "--tmpfs", "/tmp:exec,size=2g,mode=1777", "--user", "1000:1000", "-e", "HOME=/tmp"]
            + ["-v", f"{ROOT / 'slice'}:/bench:ro", "-v", f"{container_dir}:/server:ro"]
            + SWITCHES[setup]
            + ["-e", "PYTHONPATH=/bench", "-e", "PYTHONDONTWRITEBYTECODE=1", "-w", "/tmp"]
            + [image, "python3", f"/server/{server}"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self.stderr: deque[str] = deque(maxlen=60)
        threading.Thread(target=self._drain, daemon=True).start()

    def _drain(self) -> None:
        assert self.proc.stderr
        for line in self.proc.stderr:
            self.stderr.append(line)

    def call(self, op: str, **kw: Any) -> Any:
        assert self.proc.stdin and self.proc.stdout
        timer = threading.Timer(self.op_timeout, self.kill)
        timer.start()
        try:
            self.proc.stdin.write(json.dumps({"op": op, **kw}) + "\n")
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
        except OSError as ex:
            raise EnvError(f"container pipe closed during {op}: {''.join(self.stderr)[-800:]}") from ex
        finally:
            timer.cancel()
        if not line:
            raise EnvError(f"container gone during {op}: {''.join(self.stderr)[-800:]}")
        reply = json.loads(line)
        if not reply["ok"]:
            raise EnvError(f"{op}: {reply['error']}", reply.get("app_dead", False))
        return reply["result"]

    def reset(
        self,
        size: tuple[int, int],
        scale: float,
        setup: list[tuple[str, dict[str, Any]]],
        start: list[dict[str, Any]] | None = None,
        window: list[int] | None = None,
        backdrop: str = "",
    ) -> dict[str, Any]:
        steps = [list(s) for s in setup]
        result: dict[str, Any] = self.call(
            "reset", size=list(size), scale=scale, setup=steps, start=start, window=window, backdrop=backdrop
        )
        return result

    def replay(self, parts: list[list[dict[str, Any]]]) -> dict[str, Any]:
        result: dict[str, Any] = self.call("replay", parts=parts)
        return result

    def flat_entities(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = self.call("flat_entities")
        return result

    def act(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        result: dict[str, Any] = self.call("act", name=name, args=args)
        return result

    def screenshot(self) -> bytes:
        return base64.b64decode(self.call("screenshot")["png"])

    def state(self) -> dict[str, Any]:
        result: dict[str, Any] = self.call("state")
        return result

    def kill(self) -> None:
        subprocess.run(["docker", "kill", self.name], capture_output=True)

    def __enter__(self) -> ContainerEnv:
        return self

    def __exit__(self, t: type[BaseException] | None, v: BaseException | None, tb: TracebackType | None) -> None:
        try:
            self.call("close")
            self.proc.wait(20)
        except Exception:
            self.kill()

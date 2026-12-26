"""The same server as env_server, for SolidCraft: its own way to start, to be still, to be read and to be measured."""

import base64
import contextlib
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
from typing import Any

import env_server
from gui_env import Env

APP = "/opt/solidcraft/solidcraft-0.73.0-linux-x86_64/bin/solidcraft"
TOKEN = "ab" * 32  # only guards against other programs on the machine, and the container has none
# What an administrator can switch off: the parts that need a network, and the assistant, which would do the work itself.
POLICY = {"AiFeatures": 0, "CheckForUpdates": 0, "UsageStatistics": 0, "ShowDonateButton": 0, "ShowDiscordButton": 0}


class SolidEnv(Env):
    """One window of SolidCraft on its own screen, with its own empty profile."""

    app_path = APP

    def variables(self) -> dict[str, str]:
        with open(f"{self.dir}/policy.json", "w") as f:
            json.dump(POLICY, f)
        return {"SOLIDCRAFT_CONTROL_TOKEN": TOKEN, "SOLIDCRAFT_POLICY_FILE": f"{self.dir}/policy.json"}

    def __init__(self, size: tuple[int, int], scale: float, fill: bool = True) -> None:
        self.size, self.dir, self.port, self.i, self.ps = size, "/tmp/ep", 7900, 0, []
        shutil.rmtree(self.dir, ignore_errors=True)
        for d in ("run", "home/.config/openbox"):
            os.makedirs(f"{self.dir}/{d}", mode=0o700)
        self.env = {
            "DISPLAY": ":10", "HOME": f"{self.dir}/home", "XDG_RUNTIME_DIR": f"{self.dir}/run", "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8", "LIBGL_ALWAYS_SOFTWARE": "1", "WINIT_UNIX_BACKEND": "x11", "DO_NOT_TRACK": "1",
            "WINIT_X11_SCALE_FACTOR": str(scale), **self.variables(),
        }  # fmt: skip
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        screen = ["Xvfb", ":10", "-screen", "0", f"{size[0]}x{size[1]}x24", "-ac", "+extension", "RANDR", "-nolisten", "tcp"]  # fmt: skip
        self.ps.append(subprocess.Popen(screen, **quiet))
        while not os.path.exists("/tmp/.X11-unix/X10"):
            time.sleep(0.05)
        self.ps.append(subprocess.Popen(["openbox", "--config-file", self.window_rules(fill)], env=self.env, **quiet))
        self.log = open(f"{self.dir}/app.log", "w")
        t = time.time()
        self.app = subprocess.Popen([self.app_path, "--control", str(self.port)], env=self.env, stdout=self.log, stderr=self.log, cwd=self.dir)  # fmt: skip
        self.ps.append(self.app)
        while True:
            try:
                self.sock = socket.create_connection(("127.0.0.1", self.port), 2)
                break
            except OSError:
                if self.app.poll() is not None or time.time() - t > 60:
                    raise RuntimeError("the app did not start: " + open(f"{self.dir}/app.log").read()[-1500:]) from None
                time.sleep(0.1)
        self.sock.settimeout(60)
        self.f = self.sock.makefile("r")
        self.token, self.boot = TOKEN, time.time() - t

    def window_rules(self, fill: bool, which: str = 'class="*"') -> str:
        """The usual window manager, without shortcuts or menus that start other programs. `which` windows fill the screen."""
        with open("/etc/xdg/openbox/rc.xml") as f:
            rc = f.read()
        rule = f"<decor>{'no' if fill else 'yes'}</decor><maximized>{'yes' if fill else 'no'}</maximized>"
        rc = rc.replace("<applications>", f'<applications><application {which} type="normal">{rule}</application>', 1)
        rc = re.sub("<titleLayout>.*?</titleLayout>", "<titleLayout>NLMC</titleLayout>", rc)
        rc = re.sub('<action name="Iconify"/>', "", rc)
        rc = re.sub("<keyboard>.*?</keyboard>", "<keyboard></keyboard>", rc, flags=re.S)
        for c in ("Root", "Desktop"):
            rc = re.sub(rf'<context name="{c}">.*?</context>', "", rc, flags=re.S)
        path = f"{self.dir}/home/.config/openbox/rc.xml"
        with open(path, "w") as f:
            f.write(rc)
        return path

    def call(self, m: str, p: dict[str, Any] | None = None) -> Any:
        self.i += 1
        request = {"id": self.i, "method": m, "params": p or {}, "token": self.token}
        self.sock.sendall((json.dumps(request) + "\n").encode())
        while True:
            r = json.loads(self.f.readline())
            if r.get("id") == self.i:  # it may also send news of its own
                break
        if r.get("error"):
            raise RuntimeError(f"{m}: {str(r['error'])[:600]}")
        return r.get("result")

    def frames(self) -> int:
        return 0  # it does not count them; settle looks at what is on screen instead

    def settle(self, before: int, limit: float = 8) -> None:
        """Wait until nothing that shows is still changing: dialogs, the view, a preview, the design."""
        t, last = time.time(), None
        while time.time() - t < limit:
            time.sleep(0.06)
            u = self.call("ui.inspect")
            busy = u["preview"]["busy"] or u["file_busy"]
            sign = json.dumps([u[k] for k in ("tool", "dialog", "camera", "status", "windows", "hover", "viewport")])
            sign += str(self.call("document.revision")["revision"])
            if sign == last and not busy:
                return
            last = sign
        self.late = getattr(self, "late", 0) + 1

    def handles(self) -> dict[str, tuple[float, float]]:
        return {h["name"]: (h["x"], h["y"]) for h in self.call("ui.handles")}


def merged(faces: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One entry per plane, cylinder and so on, however many faces the app cut it into. So it does not matter in which
    steps the same solid was made."""
    groups: dict[Any, dict[str, Any]] = {}
    for f in faces:
        kind, area, mid = f["surface_type"], f["area"], f["centroid"]
        if kind == "plane":
            n = f["plane_normal"]
            shape = [*n, sum(a * b for a, b in zip(n, f["point"], strict=True))]
        elif kind == "cylinder":
            c = f["cylinder"]
            a = c["axis"]
            if next(x for x in a if abs(x) > 1e-6) < 0:  # an axis has no front and back
                a = [-x for x in a]
            along = sum(p * q for p, q in zip(c["origin"], a, strict=True))
            shape = [*a, *(p - along * q for p, q in zip(c["origin"], a, strict=True)), c["radius"]]
        else:
            shape = []
            kind = f"other {kind}"
        shape = [round(x, 6) + 0.0 for x in shape]
        key = (kind, *(round(x, 4) for x in shape), *([] if shape else [round(x, 3) for x in (area, *mid)]))
        g = groups.setdefault(key, {"type": kind, "shape": shape, "area": 0.0, "sum": [0.0, 0.0, 0.0]})
        g["area"] += area
        g["sum"] = [s + area * m for s, m in zip(g["sum"], mid, strict=True)]
    return [{"type": g["type"], "shape": g["shape"], "area": g["area"], "mid": [s / g["area"] for s in g["sum"]]} for g in groups.values()]  # fmt: skip


MEASURE = {"command": "inspect.measure", "params": {}}


def read_body(body: dict[str, Any], faces: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One body as what the grader compares: its volume and place, and its surfaces."""
    name, box = body["name"], body["bbox"]
    solid = {"type": "solid", "volume": body["volume_mm3"], "mid": body["center_of_mass"]}
    solid["box"] = [[round(x, 6) for x in box[end]] for end in ("min", "max")]
    return [
        {"handle": name, "geometry": solid},
        *({"handle": f"{name}/{i}", "geometry": g} for i, g in enumerate(merged(faces))),
    ]


def tagged(entities: list[dict[str, Any]], size: dict[str, str]) -> list[dict[str, Any]]:
    what = ", ".join(f"{k} {v}" for k, v in size.items())
    return [{**e, "handle": f"{e['handle']} at {what}", "at": what} for e in entities]


def as_command(step: dict[str, Any]) -> dict[str, Any]:
    """A step as the app wants it. A picture in it becomes a file. Hints on where to click are for the oracle only."""
    params = {k: v for k, v in step.items() if k not in ("cmd", "png", "spots", "group")}
    if "png" in step:
        data = base64.b64decode(step["png"])
        params["path"] = f"/tmp/scan-{hashlib.sha256(data).hexdigest()[:8]}.png"
        with open(params["path"], "wb") as f:
            f.write(data)
    return {"command": step["cmd"], "params": params}


def headless(
    commands: list[dict[str, Any]],
    start: str | None = None,
    save: str | None = None,
    sizes: dict[str, str] | None = None,
) -> list[Any]:
    """Run commands with the app's own tool for that, in a process without a window. Returns what each one answered."""
    run = (
        [APP + "-cli", "run", "-", "--results"]
        + ([] if save else ["--allow-errors"])  # a design with a broken feature is still read, as in the window
        + (["--in", start] if start else [])
        + (["--save", save] if save else [])
        + [x for k, v in (sizes or {}).items() for x in ("--param", f"{k}={v}")]
    )
    r = subprocess.run(run, input=json.dumps({"commands": commands}), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(f"the headless run failed: {(r.stderr or r.stdout)[-600:]}")
    answers: list[Any] = json.loads(r.stdout)
    return answers


class SolidServer(env_server.Server):
    def __init__(self) -> None:
        super().__init__()
        self.built: dict[str, str] = {}
        self.sizes: list[dict[str, str]] = []  # what the design is also rebuilt at, on a copy

    def replay(self, parts: list[list[dict[str, Any]]]) -> dict[str, Any]:
        """Run commands on a new design and read it after each part, all without a window. The names are of its bodies."""
        start = self.build(parts[0])
        states, names = self.tour(start, parts)
        for size in self.sizes:
            for state, there in zip(states, self.tour(start, parts, size)[0], strict=True):
                state += tagged(there, size)
        return {"states": states, "names": names}

    def tour(
        self, start: str, parts: list[list[dict[str, Any]]], size: dict[str, str] | None = None
    ) -> tuple[list[list[dict[str, Any]]], list[list[str]]]:
        """Do every part and read the design after each. Twice, as reading the surfaces needs the names of the bodies."""

        def ask(reads: list[list[dict[str, Any]]]) -> list[list[Any]]:
            script, at = [], []
            for part, read in zip([[], *parts[1:]], reads, strict=True):
                script += [as_command(s) for s in part]
                at.append((len(script), len(script) + len(read)))
                script += read
            answers = headless(script, start, None, size)
            return [answers[a:b] for a, b in at]

        bodies = [answer[0]["bodies"] for answer in ask([[MEASURE]] * len(parts))]
        faces = ask([[{"command": "model.faces", "params": {"body": b["name"]}} for b in now] for now in bodies])
        states = [
            [e for b, f in zip(now, found, strict=True) for e in read_body(b, f["faces"])]
            for now, found in zip(bodies, faces, strict=True)
        ]
        return states, [[b["name"] for b in now] for now in bodies]

    def build(self, start: list[dict[str, Any]]) -> str:
        """The start design as a file. Each is built once."""
        self.sizes = [size for s in start if s["cmd"] == "also_at" for size in s["sizes"]]
        start = [s for s in start if s["cmd"] != "also_at"]
        key = json.dumps(start)
        if key not in self.built:
            path = f"/tmp/start-{len(self.built) + 1}.sc"
            headless([as_command(s) for s in start], None, path)
            self.built[key] = path
        return self.built[key]

    def open(self, start: list[dict[str, Any]]) -> None:
        # A file that is already open is only shown again, with whatever was done to it. So clear the tab and open a new copy.
        self.e.ex("file.new")
        folder = tempfile.mkdtemp(dir="/tmp")
        shutil.copy(self.build(start), f"{folder}/Part.sc")
        self.e.ex("doc.open", {"path": f"{folder}/Part.sc"})

    def start(self, size: list[int], scale: float, fill: bool = True) -> None:
        self.e = SolidEnv((size[0], size[1]), scale, fill)
        t = time.time()
        while len(self.e.handles()) < 100:  # the window is drawn
            if time.time() - t > 20:
                raise RuntimeError("the window never drew its buttons")
            self.e.x("mousemove", size[0] // 2, size[1] * 3 // 4)
            time.sleep(0.2)

    def reset(self, size: list[int], scale: float, setup: list[list[Any]], start: list[dict[str, Any]] | None = None,
              window: list[int] | None = None, backdrop: str = "") -> dict[str, Any]:  # fmt: skip
        self.start(size, scale, fill=not window)
        self.box, self.scale = [0, 0, *size], scale
        if window or backdrop:
            raise ValueError("SolidCraft only fills the screen so far")
        self.fresh(setup, start)
        return {"boot_s": round(self.e.boot, 2)}

    def fresh(self, setup: list[list[Any]], start: list[dict[str, Any]] | None = None) -> None:
        """Open the start design. Its steps cannot be undone."""
        self.open(start or [])
        for method, params in setup:
            self.e.call(method, params)
        self.e.settle(0)

    def entities(self) -> list[dict[str, Any]]:
        out = []
        for body in self.e.call("document.inspect", {"timeline": False, "measure": True})["bodies"]:
            out += read_body(body, self.e.ex("model.faces", {"body": body["name"]})["faces"])
        if self.sizes:
            with tempfile.TemporaryDirectory(dir="/tmp") as folder:
                self.e.ex("file.package", {"path": f"{folder}/copy.sc"})
                for size in self.sizes:
                    # A design that cannot be rebuilt at this size has no part there, so nothing of it can be right.
                    with contextlib.suppress(RuntimeError):
                        out += tagged(self.tour(f"{folder}/copy.sc", [[]], size)[0][0], size)
        return out

    def flat_entities(self) -> list[dict[str, Any]]:
        return self.entities()

    def state(self) -> dict[str, Any]:
        u, d = self.e.call("ui.inspect"), self.e.call("document.inspect", {"timeline": "summary"})
        with open(self.e.dir + "/app.log", errors="replace") as f:
            f.seek(self.log_at)
            app_log = f.read()
            self.log_at = f.tell()
        doing = u["tool"] or (u["dialog"] or {}).get("command") or (u["windows"] or [""])[0]
        doing = doing or ("sketch" if d.get("active_sketch") else "")
        return {
            "entities": self.entities(),
            # Named like CADCraft's: "Command:" means that nothing is going on.
            "cmdline": {"prompt": f"{doing}..." if doing else "Command:", "buffer": "", "history": [u["status"] or {}]},
            "undo": d["undo"],
            "timeline": [[t["name"], t["type"], t.get("error")] for t in d["timeline"]],
            "sketches": d["sketches"],
            "params": {p["name"]: p["expression"] for p in d["params"]},
            "view": u["camera"],
            "dialog": u["dialog"],
            "app_log": app_log[-4000:],
        }

    def button(self, label: str, max_width: float = 60, role: str = "button") -> list[int]:
        """Where a control is on screen, by the name the app gives it. For our own tests and scripted solutions only."""
        found = self.e.handles()
        if label not in found:
            raise ValueError(f"no control named {label!r}")
        return [round(v * self.scale) for v in found[label]]

    def controls(self) -> list[str]:
        """The names of all controls on screen. For writing recipes."""
        return sorted(self.e.handles())

    def spot(self, **where: Any) -> list[int]:
        """Where a place in the design or in the open sketch is on screen. For scripted solutions only."""
        return [round(v * self.scale) for v in self.e.call("ui.at", where)]


if __name__ == "__main__":
    env_server.main(SolidServer())

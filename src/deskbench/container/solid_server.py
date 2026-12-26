"""The same server as env_server, for SolidCraft: its own way to start, to be still, to be read and to be measured."""

import json
import os
import re
import shutil
import socket
import subprocess
import time
from typing import Any

from gui_env import Env

APP = "/opt/solidcraft/solidcraft-0.73.0-linux-x86_64/bin/solidcraft"
TOKEN = "ab" * 32  # only guards against other programs on the machine, and the container has none
NAME = "SolidCraft"


class SolidEnv(Env):
    """One window of SolidCraft on its own screen, with its own empty profile."""

    def __init__(self, size: tuple[int, int], scale: float, fill: bool = True) -> None:
        self.size, self.dir, self.port, self.i, self.ps = size, "/tmp/ep", 7900, 0, []
        shutil.rmtree(self.dir, ignore_errors=True)
        for d in ("run", "home/.config/openbox"):
            os.makedirs(f"{self.dir}/{d}", mode=0o700)
        self.env = {
            "DISPLAY": ":10", "HOME": f"{self.dir}/home", "XDG_RUNTIME_DIR": f"{self.dir}/run", "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8", "LIBGL_ALWAYS_SOFTWARE": "1", "WINIT_UNIX_BACKEND": "x11", "DO_NOT_TRACK": "1",
            "WINIT_X11_SCALE_FACTOR": str(scale), "SOLIDCRAFT_CONTROL_TOKEN": TOKEN,
        }  # fmt: skip
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        screen = ["Xvfb", ":10", "-screen", "0", f"{size[0]}x{size[1]}x24", "-ac", "+extension", "RANDR", "-nolisten", "tcp"]  # fmt: skip
        self.ps.append(subprocess.Popen(screen, **quiet))
        while not os.path.exists("/tmp/.X11-unix/X10"):
            time.sleep(0.05)
        self.ps.append(subprocess.Popen(["openbox", "--config-file", self.window_rules(fill)], env=self.env, **quiet))
        self.log = open(f"{self.dir}/app.log", "w")
        t = time.time()
        self.app = subprocess.Popen([APP, "--control", str(self.port)], env=self.env, stdout=self.log, stderr=self.log, cwd=self.dir)  # fmt: skip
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

    def window_rules(self, fill: bool) -> str:
        """The usual window manager, without shortcuts or menus that start other programs."""
        with open("/etc/xdg/openbox/rc.xml") as f:
            rc = f.read()
        rule = f"<decor>{'no' if fill else 'yes'}</decor><maximized>{'yes' if fill else 'no'}</maximized>"
        rc = rc.replace("<applications>", f'<applications><application class="*" type="normal">{rule}</application>', 1)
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

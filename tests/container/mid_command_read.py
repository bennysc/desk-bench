"""Reading the drawing over the control port halfway through a command must not disturb the command.

The mid-task trigger depends on this. Compares screen, command line, and undo history before and after
a burst of reads, with a no-read control pair to show what changes by itself (a blinking caret).
"""

import re
import subprocess
import sys
import time

from facts import facts
from gui_env import Env
from run_slice import Hand


def pixels_changed(e: Env, a: str, b: str) -> int:
    r = subprocess.run(["compare", "-metric", "AE", a, b, "null:"], capture_output=True, text=True)
    return int(float(re.split(r"[\s(]", r.stderr.strip())[0]))


def snapshot(e: Env, path: str) -> dict:
    e.shot(path)
    q = e.call("cmdline.state")
    return {"cmdline": q, "undo": len(e.call("drawing.inspect")["undo"]), "view": e.call("ui.inspect")["view"]}


e = Env(60, (1920, 1080), 1)
bad = 0
try:
    e.check(1)
    h = Hand(e)
    h.tool("Circle")
    h.say("10,10")  # the command now waits for a radius
    time.sleep(1)
    s0 = snapshot(e, "/tmp/a.png")
    time.sleep(1)
    s1 = snapshot(e, "/tmp/b.png")
    for _ in range(25):
        n = len(e.ents())
        e.call("drawing.inspect", {"entities": True})
    time.sleep(1)
    s2 = snapshot(e, "/tmp/c.png")
    control, after = pixels_changed(e, "/tmp/a.png", "/tmp/b.png"), pixels_changed(e, "/tmp/b.png", "/tmp/c.png")
    h.say("3")
    got = facts(e.ents())
    undo = len(e.call("drawing.inspect")["undo"])
    for name, ok, detail in (
        (
            "command still waiting for a radius",
            bool(s2["cmdline"]["prompt"]) and s2["cmdline"]["prompt"] == s1["cmdline"]["prompt"],
            s2["cmdline"]["prompt"],
        ),
        ("command line unchanged", s1["cmdline"] == s2["cmdline"], ""),
        ("undo history and view unchanged", (s1["undo"], s1["view"]) == (s2["undo"], s2["view"]), s2["undo"]),
        (
            "screen unchanged beyond control pair",
            after <= max(control, 60),
            f"control {control}px, after reads {after}px",
        ),
        ("nothing drawn by reading", n == 0, n),
        ("command finishes normally", got == [("circle", 10.0, 10.0, 3.0)], got),
        ("one undo step for the circle", undo == s0["undo"] + 1, undo),
    ):
        bad += not ok
        print("ok " if ok else "BAD", name, detail, flush=True)
finally:
    e.close()
sys.exit(bad > 0)

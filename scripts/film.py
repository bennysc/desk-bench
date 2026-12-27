"""Turn a run into a short film: the pointer moves to every click, the keys that are sent are shown, the end is held.

uv run --with imageio-ffmpeg --with numpy --with scipy python scripts/film.py RUN_FOLDER OUT.mp4 [--width 1280] [--seconds 24]

Every picture is a screenshot that the run really made. Only the time between two of them is made up: a run with many
steps is shown faster, and the time a model spent thinking is cut to a caption. A panel shows every key press, typed text
and click as it is sent. For the oracle it also shows the command that these steps carry out. When a menu or a dialog
opens, the film waits a moment, so that it can be read. Stills of the
start and the end land next to the film, without the panel.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any

import imageio_ffmpeg  # type: ignore[import-not-found]
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from popups import opened, popups

FPS = 30
SLOWEST, FASTEST = 1.2, 0.3  # seconds per step
READ, READ_ALL = 1.1, 14  # seconds to read a menu that opens, and for all of them together
INK, PAPER, MARK = (24, 24, 27), (250, 250, 249), (225, 60, 40)
PANEL, PALE, CAP = (24, 24, 27, 225), (212, 212, 216), (250, 250, 249)
MARGIN = 16
Shot = Image.Image
Font = ImageFont.FreeTypeFont | ImageFont.ImageFont
Chip = tuple[str, str]  # what is done ("click", or nothing), and the key or text on the cap
Note = dict[str, Any]  # the command that a step belongs to, and the step as the oracle names it

# What the buttons say to a person, where our name for them is the one inside the app.
BUTTONS = {
    "TranslateButton": "Move", "RotateButton": "Rotate", "ModifyToolsPanelButton": "Modify", "CommandEdit": "Command line",
    "mActionToggleEditing": "Toggle editing", "mFieldCombo": "Field", "mUpdateExpressionText": "Expression",
    "mRunFieldCalc": "Update all", "button:solid.move": "Move/Copy", "button:solid.hole": "Hole",
    "button:parameters.change": "Parameters", "params:view:dimensions": "Dimensions", "dialog:ok": "OK",
}  # fmt: skip
KEYS = {"Escape": "Esc", "Return": "Enter", "Down": "↓", "Up": "↑", "Left": "←", "Right": "→"}


def font(size: int, mono: bool = False) -> Font:
    names = ("consola.ttf", "DejaVuSansMono.ttf") if mono else ("segoeui.ttf", "DejaVuSans.ttf", "Arial.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def short(v: object) -> str:
    """A value as it would stand in a command."""
    if isinstance(v, list):
        return ("," if all(isinstance(x, (int, float)) for x in v) else " ").join(short(x) for x in v)
    if isinstance(v, dict):
        return " ".join(f"{k}={short(x)}" for k, x in v.items())
    if isinstance(v, float):
        return f"{v:.4f}".rstrip("0").rstrip(".")
    return str(v)


def command_text(step: dict[str, Any]) -> str:
    """One command of the oracle on one line, without the helper data for finding things on screen."""
    left_out = {"cmd", "id", "spots", "references", "direction", "column", "row"}
    if step["cmd"].startswith("graph.node"):
        left_out -= {"id"}
    words = [f"{k}={short(v)}" for k, v in step.items() if k not in left_out and v not in (None, [], {})]
    return " ".join([step["cmd"], *words])


def notes(task_id: str) -> list[Note]:
    """For every step of the oracle, the command it belongs to. Compiles the task again, in a container."""
    from deskbench.build import solve
    from deskbench.env import SETUPS, ContainerEnv
    from deskbench.task import public_tasks

    task = public_tasks([task_id])[0]
    old = [*task.oracle, *(op for s in task.stages for op in s.oracle)]
    with ContainerEnv(task.mode or SETUPS[task.app][0], app=task.app) as env:
        made = solve(env, task)
    steps = [*task.steps, *(s for stage in task.stages for s in stage.steps)]
    out = [
        {"n": n, "of": len(steps), "command": command_text(step), "op": list(op)}
        for n, (step, ops) in enumerate(zip(steps, made["ops"], strict=True), 1)
        for op in ops
    ]
    if json.dumps([o["op"] for o in out]) != json.dumps([list(op) for op in old]):
        raise SystemExit(f"{task_id}: the compiled steps are not those in the task file")
    return out


def notes_of(run: Path, steps: list[dict[str, Any]]) -> list[Note]:
    """Kept beside the recording. A model's run has none: nobody knows which command it had in mind."""
    if json.loads((run / "meta.json").read_text(encoding="utf-8"))["short"] != "oracle":
        return []
    kept = run / "commands.json"
    if not kept.exists():
        kept.write_text(json.dumps(notes(run.name.split("_")[0])), encoding="utf-8")
    found: list[Note] = json.loads(kept.read_text(encoding="utf-8"))
    if len(found) != len(steps) - 1:  # the last step only says that it is finished
        raise SystemExit(f"{run.name}: {len(steps)} steps were recorded, the oracle has {len(found)}")
    return found


def chips(action: dict[str, Any] | None, op: list[Any], command: str = "") -> list[Chip]:
    """What a step sends, as key caps."""
    if not action:
        return []
    name, a = action["name"], action["args"]
    if name == "type":
        out: list[Chip] = []
        for part in re.split("([\n\t])", str(a["text"])):
            if part in ("\n", "\t"):
                out.append(("", "Enter" if part == "\n" else "Tab"))
            elif part:
                out.append(("" if out else "type", part[:46] + ("…" if len(part) > 46 else "")))
        return out
    if name == "key":
        return [("", "+".join(KEYS.get(k, k.capitalize()) for k in str(a["keys"]).split("+")))]
    named = re.search(r"handles=@(\w+)(?: \w+=|$)", command)
    part = named[1] if named else "drawing"
    on = {"tool": lambda: BUTTONS.get(op[1], str(op[1]).split(":")[-1]), "at": lambda: part, "on": lambda: "model",
          "clear": lambda: "model", "layer": lambda: str(op[1]), "cell": lambda: "cell", "node": lambda: f"node {op[1]}",
          "field": lambda: str(op[1])}  # fmt: skip
    place = on[op[0]]() if op and op[0] in on else ""
    if name == "drag" and op:
        place = f"node {op[1].get('node')} → node {op[2].get('node')}"
    if name == "scroll":
        place = str(a.get("direction", ""))
    if name in ("click", "double_click", "drag", "scroll"):
        return [(name.replace("_", "-"), place or "at the pointer")]
    return []


def places(action: dict[str, object] | None) -> list[tuple[float, float]]:
    a = (action or {}).get("args") or {}
    assert isinstance(a, dict)
    return [(a[x], a[y]) for x, y in (("x", "y"), ("x1", "y1"), ("x2", "y2")) if x in a]


def pointer(d: ImageDraw.ImageDraw, x: float, y: float, ring: float) -> None:
    if ring:
        r = 8 + 20 * ring
        d.ellipse((x - r, y - r, x + r, y + r), outline=MARK, width=4)
    arrow = [(0, 0), (0, 22), (5, 17), (9, 26), (13, 24), (9, 15), (16, 15)]
    d.polygon([(x + a, y + b) for a, b in arrow], fill=(255, 255, 255), outline=(0, 0, 0))


def panel(size: tuple[int, int], note: Note | None, sent: list[Chip]) -> Shot:
    """The command, if it is known, and below it the latest key presses that fit."""
    w, h = size
    im = Image.new("RGBA", size)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 12, fill=PANEL)
    words, caps, code = font(20), font(23, mono=True), font(20, mono=True)
    if note:
        count = f"Command {note['n']} of {note['of']}"
        d.text((MARGIN, 9), count, font=words, fill=PALE)
        x = MARGIN + d.textlength(count, font=words) + 14
        text = str(note["command"])
        while d.textlength(text, font=code) > w - MARGIN - x:
            text = text.rstrip("…")[:-1] + "…"
        d.text((x, 11), text, font=code, fill=CAP)
    y, row = h - 50, []
    room = w - 2 * MARGIN
    for verb, cap in reversed(sent):
        a = d.textlength(verb, font=words) + 7 if verb else 0
        b = d.textlength(cap, font=caps) + 20
        if room < a + b:
            break
        room -= a + b + 12
        row.append((verb, cap, a, b))
    x = MARGIN
    for i, (verb, cap, a, b) in enumerate(reversed(row)):
        new = i == len(row) - 1
        if verb:
            d.text((x, y + 5), verb, font=words, fill=PALE)
        d.rounded_rectangle((x + a, y, x + a + b, y + 38), 7, fill=MARK if new else CAP)
        d.text((x + a + 10, y + 6), cap, font=caps, fill=CAP if new else INK)
        x += a + b + 12
    return im


def quiet_spot(shots: list[Shot], clicks: list[tuple[float, float]], size: tuple[int, int]) -> tuple[int, int]:
    """Where the panel hides least: no clicks under it, little that changes, and little to see at all."""
    (w, h), (pw, ph) = shots[0].size, size
    changed = Image.new("L", (w, h))
    for a, b in zip(shots, shots[1:], strict=False):
        moved = ImageChops.difference(a, b).convert("L").point(lambda v: 6 if v > 24 else 0)
        changed = ImageChops.add(changed, moved)
    lines = shots[-1].convert("L").filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > 30 else 0)
    best, where = float("inf"), (0, 0)
    for y in range(h - ph - 12, 0, -18):
        for x in (round((w - pw) / 2), 12, w - pw - 12):
            box = (x, y, x + pw, y + ph)
            hist = changed.crop(box).histogram()
            cost = sum(v * n for v, n in enumerate(hist)) / (pw * ph)
            cost += 12 * lines.crop(box).histogram()[255] / (pw * ph)
            cost += 40 * sum(x - 10 < cx < x + pw + 10 and y - 10 < cy < y + ph + 10 for cx, cy in clicks)
            if cost < best - 0.01:  # among equals, the lowest place in the middle
                best, where = cost, (x, y)
    return where


def film(run: Path, out: Path, width: int, seconds: float) -> None:
    result = json.loads((run / "result.json").read_text(encoding="utf-8"))
    steps = [json.loads(line) for line in (run / "agent.jsonl").read_text(encoding="utf-8").splitlines()]
    known = notes_of(run, steps)
    w, h = result["size"]
    k = width / w
    height, bar = round(h * k / 2) * 2, 44
    small = font(20)

    def load(n: int) -> Shot:
        with Image.open(run / "shots" / f"{n:03}.png") as im:
            return im.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)

    size = (round(width * 0.62), 98 if known else 62)
    every = [load(n) for n in sorted({s["step"] for s in steps})]
    spot = quiet_spot(every, [(x * k, y * k) for s in steps for x, y in places(s.get("action"))], size)
    del every

    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{width}x{height + bar}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "26",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out),
    ]  # fmt: skip
    pipe = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert pipe.stdin

    def put(shot: Shot, caption: str, share: float, at: tuple[float, float], ring: float, over: Shot | None) -> Shot:
        im = Image.new("RGB", (width, height + bar), PAPER)
        im.paste(shot)
        if over:
            im.paste(over, spot, over)
        d = ImageDraw.Draw(im)
        if at[0] >= 0:
            pointer(d, *at, ring)
        d.rectangle((0, height, width, height + bar), fill=PAPER)
        d.rectangle((0, height, width * share, height + 3), fill=MARK)
        d.text((14, height + 10), caption, font=small, fill=INK)
        assert pipe.stdin
        pipe.stdin.write(im.tobytes())
        return im

    order = [s["step"] for s in steps]
    menus = opened(popups(run, order), order)
    read = round(min(READ, READ_ALL / max(1, len(menus))) * FPS)
    pace = min(SLOWEST, max(FASTEST, seconds / max(1, len(steps))))
    each = round(pace * FPS)  # pictures per step
    at, n = (width / 2, height / 2), len(steps)
    sent: list[Chip] = []
    now = 0
    for i, step in enumerate(steps, 1):
        shot, action = load(step["step"]), step.get("action")
        note = known[i - 1] if i <= len(known) else None
        if note and note["n"] != now:
            now, sent = note["n"], []
        before = panel(size, note, sent) if note or sent else None
        thinking = step.get("model_s") or 0
        if thinking > 20:
            words = f"Thinks for {thinking / 60:.0f} min" if thinking >= 90 else f"Thinks for {thinking:.0f} s"
            for _ in range(round(1.6 * FPS)):
                put(shot, words, i / n, at, 0, before)
        for _ in range(read if step["step"] in menus else 0):
            put(shot, f"Step {i} of {n}", i / n, at, 0, before)
        new = chips(action, note["op"], note["command"]) if note else chips(action, [])
        sent = [*sent, *new][-12:]
        after = panel(size, note, sent) if new else before
        spots = [(x * k, y * k) for x, y in places(action)]
        label = f"Step {i} of {n}"
        for j in range(each):
            t = (j + 1) / each
            if spots:
                go = min(1.0, t / 0.6)
                go = go * go * (3 - 2 * go)
                a, b = (at, spots[0]) if len(spots) == 1 or t < 0.3 else (spots[0], spots[-1])
                here = (a[0] + (b[0] - a[0]) * go, a[1] + (b[1] - a[1]) * go)
                put(shot, label, i / n, here, max(0.0, (t - 0.6) / 0.4), after if t >= 0.6 else before)
            else:
                put(shot, label, i / n, at, 0, after)
        at = spots[-1] if spots else at
    last = max(int(p.stem) for p in (run / "shots").glob("*.png"))
    end = load(last)
    passed = result["grade"]["passed"]
    for _ in range(round(2.5 * FPS)):
        still = put(end, "The result is right" if passed else "The result is wrong", 1, (-1, -1), 0, None)
    pipe.stdin.close()
    if pipe.wait():
        raise SystemExit("ffmpeg failed")
    still.crop((0, 0, width, height)).save(out.with_suffix(".end.png"))
    load(1).save(out.with_suffix(".start.png"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("run", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--seconds", type=float, default=24)
    a = p.parse_args()
    film(a.run, a.out, a.width, a.seconds)

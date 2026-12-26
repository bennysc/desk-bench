"""Turn a run into a short film: the pointer moves to every click, the screen changes, and the end is held.

uv run --with imageio-ffmpeg python scripts/film.py RUN_FOLDER OUT.mp4 [--width 1280] [--seconds 24]

Every picture is a screenshot that the run really made. Only the time between two of them is made up: a run with many
steps is shown faster, and the time a model spent thinking is cut to a caption. A still of the end lands next to it.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import imageio_ffmpeg  # type: ignore[import-not-found]
from PIL import Image, ImageDraw, ImageFont

FPS = 30
INK, PAPER, MARK = (24, 24, 27), (250, 250, 249), (225, 60, 40)
Shot = Image.Image


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("segoeui.ttf", "DejaVuSans.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def says(action: dict[str, object] | None) -> str:
    """The step in a few words."""
    if not action:
        return ""
    name, a = str(action["name"]), action["args"]
    assert isinstance(a, dict)
    if name == "type":
        text = str(a["text"]).replace("\n", " [Enter] ").strip()
        return f"types {text[:60]}{'…' if len(text) > 60 else ''}"
    if name == "key":
        return f"presses {a['keys']}"
    return {"click": "clicks", "double_click": "double-clicks", "drag": "drags", "scroll": "scrolls", "wait": "waits"}.get(name, name)  # fmt: skip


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


def film(run: Path, out: Path, width: int, seconds: float) -> None:
    result = json.loads((run / "result.json").read_text(encoding="utf-8"))
    steps = [json.loads(line) for line in (run / "agent.jsonl").read_text(encoding="utf-8").splitlines()]
    w, h = result["size"]
    k = width / w
    height, bar = round(h * k / 2) * 2, 44
    small = font(20)
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{width}x{height + bar}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "26",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out),
    ]  # fmt: skip
    pipe = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert pipe.stdin

    def load(n: int) -> Shot:
        with Image.open(run / "shots" / f"{n:03}.png") as im:
            return im.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)

    def put(shot: Shot, caption: str, share: float, at: tuple[float, float], ring: float = 0) -> Shot:
        im = Image.new("RGB", (width, height + bar), PAPER)
        im.paste(shot)
        d = ImageDraw.Draw(im)
        if at[0] >= 0:
            pointer(d, *at, ring)
        d.rectangle((0, height, width, height + bar), fill=PAPER)
        d.rectangle((0, height, width * share, height + 3), fill=MARK)
        d.text((14, height + 10), caption, font=small, fill=INK)
        assert pipe.stdin
        pipe.stdin.write(im.tobytes())
        return im

    each = max(3, round(seconds * FPS / max(1, len(steps))))  # pictures per step
    at, n = (width / 2, height / 2), len(steps)
    for i, step in enumerate(steps, 1):
        shot, action = load(step["step"]), step.get("action")
        label = f"Step {i} of {n}   {says(action)}"
        thinking = step.get("model_s") or 0
        if thinking > 20:
            for _ in range(round(1.6 * FPS)):
                put(
                    shot,
                    f"Thinks for {thinking / 60:.0f} min" if thinking >= 90 else f"Thinks for {thinking:.0f} s",
                    i / n,
                    at,
                )
        spots = [(x * k, y * k) for x, y in places(action)]
        for j in range(each):
            t = (j + 1) / each
            if spots:
                go = min(1.0, t / 0.6)
                go = go * go * (3 - 2 * go)
                a, b = (at, spots[0]) if len(spots) == 1 or t < 0.3 else (spots[0], spots[-1])
                here = (a[0] + (b[0] - a[0]) * go, a[1] + (b[1] - a[1]) * go)
                put(shot, label, i / n, here, max(0.0, (t - 0.6) / 0.4))
            else:
                put(shot, label, i / n, at)
        at = spots[-1] if spots else at
    last = max(int(p.stem) for p in (run / "shots").glob("*.png"))
    end = load(last)
    passed = result["grade"]["passed"]
    for _ in range(round(2.5 * FPS)):
        still = put(end, "The result is right" if passed else "The result is wrong", 1, (-1, -1))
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

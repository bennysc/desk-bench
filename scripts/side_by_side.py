"""Several runs of one task next to each other in a film, lined up by how much of the work is done.

uv run --with imageio-ffmpeg --with numpy --with scipy python scripts/side_by_side.py OUT.mp4 "Oracle=RUN" "Opus 5.6=RUN" "DeepSeek Flash=RUN"

The first run sets the milestones: how much is done after each of its commands. Between two milestones all runs play at the
same pace, a step at a time. Whoever gets there first waits for the slowest. A run that does the work in another order
passes a milestone when it has done as much of the work, and a jump over several milestones is spread between them. A
run that never gets to a milestone has its remaining steps spread evenly over the rest of the film. The time shown for a run
is its real time, thinking included. A menu or a dialog is shown as large as it was on the screen, and the run
pauses for a moment when it opens, so that it can be read.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import imageio_ffmpeg  # type: ignore[import-not-found]
from film import CAP, FPS, INK, MARK, PALE, Chip, chips, font, notes_of, places, pointer
from PIL import Image, ImageDraw
from popups import enlarged, opened, popups

DONE = 0.3  # what a run earns on the way when all the work is done; see deskbench.reward
W, H = 1920, 1200
PANE, SHOT = (W // 2, H // 2), (W // 2 - 16, (W // 2 - 16) * 9 // 16)
READ, READ_ALL = 1.0, 16  # seconds to read a menu that opens, and for all menus of a run together
BACK, WAIT = (24, 24, 27), (110, 110, 118)
COLOURS = [(212, 212, 216), (96, 165, 250), (251, 146, 60)]


@dataclass
class Run:
    name: str
    folder: Path
    steps: list[dict[str, Any]]
    share: list[float]  # how much of the work was ever done, before the first step and after each one
    now: list[float]  # how much is done at that point
    passed: bool
    ending: str
    commands: list[dict[str, Any]]

    @staticmethod
    def read(name: str, folder: Path) -> Run:
        r = json.loads((folder / "result.json").read_text(encoding="utf-8"))
        steps = [json.loads(line) for line in (folder / "agent.jsonl").read_text(encoding="utf-8").splitlines()]
        steps = [s for s in steps if s.get("action")]
        now = [0.0]
        for x in r["reward"]["steps"][: len(steps)]:
            now.append(now[-1] + x / DONE)
        now += [now[-1]] * (len(steps) + 1 - len(now))
        share = [max(0.0, *now[: i + 1]) if i else 0.0 for i in range(len(now))]
        nothing = r["grade"]["progress"] == 0 and r["end"] == "done"
        ending = "Solved" if r["grade"]["passed"] else "Gave up" if nothing else "Wrong result" if r["end"] == "done" else "Ran out of turns"  # fmt: skip
        return Run(name, folder, steps, share, now, r["grade"]["passed"], ending, notes_of(folder, steps))

    def reaches(self, level: float) -> float | None:
        """After how many steps this much was done. In a jump over several levels, part of the way into the step."""
        for i in range(1, len(self.share)):
            a, b = self.share[i - 1], self.share[i]
            if b >= level - 1e-6:
                return i - 1 + (level - a) / (b - a) if b - a > 1e-9 else float(i - 1)
        return None


def levels(first: Run) -> list[float]:
    """The milestones: how much is done when a command is finished."""
    ends = [i for i, c in enumerate(first.commands, 1) if i == len(first.commands) or first.commands[i]["n"] != c["n"]]
    if len(ends) < 3:  # one long command, such as filling a table: every step that gets work done counts
        ends = list(range(1, len(first.share)))
    out: list[float] = []
    for i in ends:
        if first.share[i] > (out[-1] if out else 0) + 1e-3:
            out.append(first.share[i])
    return out


def schedule(runs: list[Run], marks: list[float]) -> list[list[float]]:
    """For every run, how many of its steps are done at the start, at each milestone and at the end."""
    out = []
    for run in runs:
        at = [0.0]
        for level in marks:
            there = run.reaches(level)
            if there is None:
                break
            at.append(max(at[-1], there))
        left, rest = len(marks) + 2 - len(at), len(run.steps) - at[-1]
        out.append(at + [at[-1] + rest * (i + 1) / left for i in range(left)])
    return out


class Pane:
    """One run. Remembers what was drawn last, since most pictures of the film repeat most of it."""

    def __init__(self, run: Run) -> None:
        self.run, self.loaded = run, (-1, Image.new("RGB", SHOT))
        w, h = json.loads((run.folder / "result.json").read_text(encoding="utf-8"))["size"]
        self.k = (SHOT[0] / w, SHOT[1] / h)
        order = [s["step"] for s in run.steps]
        self.menus = popups(run.folder, order)
        self.new = opened(self.menus, order)
        self.sent: list[list[Chip]] = [[]]
        for i, s in enumerate(run.steps):
            note = run.commands[i] if i < len(run.commands) else None
            new = chips(s["action"], note["op"], note["command"]) if note else chips(s["action"], [])
            new = [("", verb) if cap == "at the pointer" else (verb, cap) for verb, cap in new]
            fresh = note and i and run.commands[i - 1]["n"] != note["n"]
            self.sent.append([*([] if fresh else self.sent[-1]), *new][-10:])

    def timed(self, pace: float) -> None:
        """When each step begins, counted in steps. One that shows a new menu waits before it goes on."""
        self.read = min(READ, READ_ALL / max(1, len(self.new))) / pace
        self.begins = [0.0]
        for s in self.run.steps:
            self.begins.append(self.begins[-1] + 1 + self.read * (s["step"] in self.new))

    def when(self, at: float) -> float:
        i = min(int(at), len(self.run.steps))
        return self.begins[i] + (at - i and self.begins[i + 1] - self.begins[i] - 1 + at - i)

    def step(self, time: float) -> float:
        """The opposite: how many steps are done by then."""
        i = min(bisect_right(self.begins, time + 1e-6), len(self.begins)) - 1
        if i >= len(self.run.steps):
            return float(len(self.run.steps))
        return i + min(0.999, max(0.0, time - self.begins[i] - (self.begins[i + 1] - self.begins[i] - 1)))

    def shot(self, n: int) -> Image.Image:
        if self.loaded[0] != n:
            path = self.run.folder / "shots" / f"{n:03}.png"
            with Image.open(path) as im:
                full = im.convert("RGB")
            self.loaded = (n, full.resize(SHOT, Image.Resampling.LANCZOS))
            self.inset = None
            if n in self.menus:
                room = (8, 38, 8 + SHOT[0], 38 + SHOT[1])
                self.inset = enlarged(full, self.menus[n], room, self.k[0])
        return self.loaded[1]

    def draw(self, at: float, waits: bool, over: bool) -> Image.Image:
        run, n = self.run, len(self.run.steps)
        i = min(int(at + 1e-6), n)  # finished steps
        t = 0.0 if i == n else at - i
        im = Image.new("RGB", PANE, BACK)
        ended = over and i == n
        last = max(int(p.stem) for p in (run.folder / "shots").glob("*.png")) if i == n else 0
        im.paste(self.shot(last if i == n else run.steps[i]["step"]), (8, 38))
        d = ImageDraw.Draw(im)
        if i < n:
            here = [(8 + x * self.k[0], 38 + y * self.k[1]) for x, y in places(run.steps[i]["action"])]
            if self.inset:
                picture, (left, top, right, bottom), k = self.inset
                im.paste(picture, (left, top))
                d.rectangle((left - 2, top - 2, right + 1, bottom + 1), outline=CAP, width=2)
                x0, y0, x1, y1 = self.menus[run.steps[i]["step"]]
                here = [
                    (left + (x - x0) * k, top + (y - y0) * k) if x0 <= x < x1 and y0 <= y < y1 else p
                    for p, (x, y) in zip(here, places(run.steps[i]["action"]), strict=True)
                ]
            before = [p for s in run.steps[max(0, i - 12) : i] for p in places(s["action"])]
            old = (
                (8 + before[-1][0] * self.k[0], 38 + before[-1][1] * self.k[1])
                if before
                else (PANE[0] / 2, PANE[1] / 2)
            )
            if here:
                go = min(1.0, t / 0.6)
                x, y = old[0] + (here[-1][0] - old[0]) * go, old[1] + (here[-1][1] - old[1]) * go
                pointer(d, x, y, max(0.0, (t - 0.6) / 0.4))
            else:
                pointer(d, *old, 0)
        head, small, mono = font(24), font(20), font(19, mono=True)
        d.text((12, 1), run.name, font=head, fill=CAP)
        state = run.ending if ended else "waits" if waits else f"step {min(i + 1, n)} of {n}"
        colour = ((74, 222, 128) if run.passed else (248, 113, 113)) if ended else PALE
        d.text((PANE[0] - 12 - d.textlength(state, font=small), 5), state, font=small, fill=colour)
        x, y = 12.0, 38 + SHOT[1] + 5
        row, room = [], PANE[0] - 24.0
        for verb, cap in reversed(self.sent[min(n, i + (t >= 0.6))]):
            cap = cap[:30]
            a = d.textlength(verb, font=small) + 5 if verb else 0
            b = d.textlength(cap, font=mono) + 14
            if room < a + b:
                break
            room -= a + b + 8
            row.append((verb, cap, a, b))
        for j, (verb, cap, a, b) in enumerate(reversed(row)):
            new = j == len(row) - 1 and not waits and not ended
            if verb:
                d.text((x, y - 1), verb, font=small, fill=PALE)
            d.rounded_rectangle((x + a, y, x + a + b, y + 25), 5, fill=MARK if new else CAP)
            d.text((x + a + 7, y + 3), cap, font=mono, fill=CAP if new else INK)
            x += a + b + 8
        return im


def clock(run: Run, at: float) -> str:
    i = min(int(at + 1e-6), len(run.steps) - 1)
    a = run.steps[i - 1]["t"] if i else 0.0
    s = round(a + (run.steps[i]["t"] - a) * min(1.0, at - i))
    return f"{s // 60}:{s % 60:02}"


def board(runs: list[Run], at: list[float], marks: list[float]) -> Image.Image:
    """The fourth quarter: how far everybody is."""
    im = Image.new("RGB", PANE, BACK)
    d = ImageDraw.Draw(im)
    big, small = font(28), font(22)
    d.text((48, 36), "Work done", font=big, fill=CAP)
    d.text((48, 74), "Lines mark the milestones of the oracle.", font=small, fill=WAIT)
    left, right = 48, PANE[0] - 48
    for j, (run, a) in enumerate(zip(runs, at, strict=True)):
        y = 150 + j * 130
        i = min(int(a + 1e-6), len(run.steps))
        done = min(1.0, max(0.0, run.now[i]))
        d.text((left, y), run.name, font=big, fill=CAP)
        said = f"{done:.0%} after {clock(run, a)} min"
        d.text((right - d.textlength(said, font=small), y + 6), said, font=small, fill=PALE)
        d.rectangle((left, y + 46, right, y + 72), fill=(52, 52, 58))
        if done:
            d.rectangle((left, y + 46, left + (right - left) * done, y + 72), fill=COLOURS[j % 3])
        for m in marks:
            x = left + (right - left) * m
            d.line((x, y + 42, x, y + 76), fill=BACK if m <= done else WAIT, width=2)
    return im


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("runs", nargs=3, help="NAME=FOLDER, the oracle first")
    p.add_argument("--seconds", type=float, default=45)
    a = p.parse_args()
    runs = [Run.read(name, Path(folder)) for name, _, folder in (r.partition("=") for r in a.runs)]
    marks = levels(runs[0])
    plan = schedule(runs, marks)
    longest = [max(b[i + 1] - b[i] for b in plan) for i in range(len(marks) + 1)]
    pace = min(0.9, max(0.12, a.seconds / sum(longest)))  # seconds per step, the same for all
    panes = [Pane(r) for r in runs]
    for pane in panes:
        pane.timed(pace)
    plan = [[pane.when(x) for x in b] for pane, b in zip(panes, plan, strict=True)]
    longest = [max(b[i + 1] - b[i] for b in plan) for i in range(len(marks) + 1)]
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS // 2), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "27", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(a.out),
    ]  # fmt: skip
    pipe = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert pipe.stdin

    def put(at: list[float], waits: list[bool], over: bool) -> Image.Image:
        im = Image.new("RGB", (W, H), BACK)
        for j, pane in enumerate(panes):
            im.paste(pane.draw(at[j], waits[j], over), (j % 2 * PANE[0], j // 2 * PANE[1]))
        im.paste(board(runs, at, marks), PANE)
        assert pipe.stdin
        pipe.stdin.write(im.tobytes())
        return im

    for i, most in enumerate(longest):
        frames = max(1, round(most * pace * FPS / 2))
        for f in range(1, frames + 1):
            gone = most * f / frames
            at = [pane.step(min(b[i + 1], b[i] + gone)) for pane, b in zip(panes, plan, strict=True)]
            put(at, [b[i] + gone > b[i + 1] + 0.5 for b in plan], i == len(longest) - 1)
    for _ in range(2 * FPS):  # four seconds
        still = put([float(len(r.steps)) for r in runs], [False] * 3, True)
    pipe.stdin.close()
    if pipe.wait():
        raise SystemExit("ffmpeg failed")
    still.save(a.out.with_suffix(".jpg"), quality=84, optimize=True)
    print(a.out.name, f"{sum(longest) * pace + 4:.0f} s, {pace:.2f} s per step, {len(marks)} milestones")


if __name__ == "__main__":
    main()

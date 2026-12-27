"""The page docs/tasks.md: the first task of every template with pictures, a film of the oracle, and all trials.

uv run --with imageio-ffmpeg --with numpy --with scipy python scripts/gallery.py RECORDINGS TRIALS.json

RECORDINGS is a folder with runs of the oracle, TRIALS.json comes from scripts/export_trials.py.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from environments import APPS, EVERY, chosen
from film import film
from PIL import Image

from deskbench.task import public_tasks
from deskbench.tries import OUTCOMES

HERE = Path(__file__).parent.parent
TAKES = {
    "nest": "Plan how irregular parts fit on a plate",
    "backplane": "Lay out odd shapes under several rules at once",
    "workshop": "Lay out odd shapes under several rules at once",
    "wires": "Follow one line through a sheet too dense to read at once",
    "approved": "Find every difference between two large layouts",
    "stack": "Turn loose blocks in 3D so that they close up",
    "machine": "Work on a part from every side, from a drawing",
    "resize": "Build the rule by which a part grows, not just its size",
    "atlas": "Fit shapes together, then work out the turns and shifts",
    "relink": "Undo a chain of picture operations in the mind",
    "mitred": "Cut parts with slanted edges from a sheet",
    "rust": "Cut parts from a sheet with bad spots",
    "index": "Put turned map sheets back in order",
    "runoff": "See from contours where the rain runs",
    "masts": "See from contours which sites have a clear line of sight",
    "estate": "Discover the one shape that splits a region evenly",
}
MODELS = {"cc-sonnet": "Sonnet 5.6", "cc-sonnet-max": "Sonnet 5.6 at maximum effort", "cc-opus": "Opus 5.6",
          "agy-helium": "Gemini Helium", "agy-neon": "Gemini 4 Neon", "deepseek-flash": "DeepSeek V4.1 Flash"}  # fmt: skip


def tried(trials: list[dict[str, Any]], template: str) -> list[str]:
    out = []
    for scored in (True, False):
        for short, name in MODELS.items():
            runs = [
                t for t in trials
                if t["model"] == short and t["task"].rsplit("-", 1)[0] == template and t["scored"] == scored
            ]  # fmt: skip
            if not runs and scored:
                out.append(f"- {name}: not run")
            elif runs:
                n = Counter(t["outcome"] for t in runs)
                lost = ", ".join(f"{k} {n[k]}" for k in OUTCOMES if k != "pass" and n[k])
                note = (
                    "" if scored else ", in the other setup, with typed commands or scripts on. Not part of the score"
                )
                out.append(f"- {name}{note}: {n['pass']} of {len(runs)} passed" + (f" ({lost})" if lost else ""))
    return out


def main() -> None:
    recordings, trials = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    films = HERE / "docs" / "films"
    films.mkdir(exist_ok=True)
    tasks = {t.template: t for t in public_tasks(["v0.1"]) if t.id.endswith("-1")}
    page = [
        "# The tasks of v0.1", "",
        "One of the two tasks of every template. The films show the oracle, a scripted run that sits the same test as a model. Every",
        "picture is a screenshot the run really made; only the pace is ours.", "",
        "**What a model can use.** " + EVERY + " The oracle has the same and passes with it.",
        "[The six apps](apps.md) says what each one offers, what is switched off and what can be varied.", "",
        "**How a run can end.** *Pass*: the finished work is right. *Fail*: it is wrong. *Gave up*: the model said done and had changed",
        "nothing. *Out of time*: it hit the limit of turns or minutes, or the longest answer its maker allows. *Not run*: we have not",
        "tried it. Both tasks of a template are counted together. There are few runs, and a command-line agent brings its own instructions.",
    ]  # fmt: skip
    for template, takes in TAKES.items():
        task = tasks[template]
        done = [p.parent for p in recordings.glob(f"{task.id}_*/result.json")]
        if not done:
            print(template, "has no recording")
            continue
        out = films / f"{template}.mp4"
        if not out.exists():
            film(done[-1], out, 1280, 24)
            for end in ("start", "end"):
                png = out.with_suffix(f".{end}.png")
                with Image.open(png) as im:
                    im.save(films / f"{template}-{end}.jpg", quality=82, optimize=True)
                png.unlink()
        page += [
            "", f"## `{template}`: {takes[0].lower() + takes[1:]}", "",
            f"{APPS[task.app]['name']}. [Film of the oracle](films/{template}.mp4), {len(task.oracle)} steps.", "",
            "| Before | After |", "|---|---|",
            f"| ![The start of {template}](films/{template}-start.jpg) | ![The finished {template}](films/{template}-end.jpg) |", "",
            "**Can be typed:** " + ", ".join(f"{k} {v}" for k, v in chosen([task])[0][1].items()) + ".", "",
            "> " + task.prompt.strip().replace("\n", "\n> "), "", *tried(trials, template),
        ]  # fmt: skip
    (HERE / "docs" / "tasks.md").write_text("\n".join(page) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

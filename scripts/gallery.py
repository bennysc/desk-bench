"""The page docs/tasks.md: the first task of every template with pictures, a film of the oracle, and all trials.

uv run --with imageio-ffmpeg --with numpy --with scipy python scripts/gallery.py RECORDINGS TRIALS.json

RECORDINGS is a folder with runs of the oracle, TRIALS.json comes from scripts/export_trials.py --late.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from film import film
from PIL import Image

from deskbench.task import public_tasks

HERE = Path(__file__).parent.parent
APPS = {"cadcraft": "CADCraft", "solidcraft": "SolidCraft", "materialcraft": "MaterialCraft", "qcad": "QCAD",
        "rustgis": "RustGIS", "qgis": "QGIS"}  # fmt: skip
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
          "agy-neon": "Gemini 4 Neon", "deepseek-flash": "DeepSeek V4.1 Flash"}  # fmt: skip


def tried(trials: list[dict[str, str]], template: str) -> list[str]:
    out = []
    for setup in ("", "standard"):
        for short, name in MODELS.items():
            runs = [t for t in trials if t["model"] == short and t["task"].rsplit("-", 1)[0] == template]
            # Only the QGIS tasks were tried in both setups.
            opened = [t for t in runs if template in ("masts", "estate") and t["setup"] == "standard"]
            runs = opened if setup else [t for t in runs if t not in opened]
            n = Counter(t["outcome"] for t in runs)
            cut = n.pop("did not finish", 0)
            if cut and not n:
                out.append(f"- {name}: no counted run, {cut} did not finish")
            elif runs:
                lost = ", ".join(f"{k} {v}" for k, v in n.items() if k != "solved")
                note = ", with the app's own scripting on" if setup else ""
                out.append(
                    f"- {name}{note}: solved {n['solved']} of {n.total()}"
                    + (f" ({lost})" if lost else "")
                    + (f", and {cut} more did not finish" if cut else "")
                )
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
        "The trials ran on subscriptions or cheap models and served to choose tasks. They are not scores: there are few of them, both",
        "tasks of a template are counted together, and a command-line agent brings its own instructions. A run that did not finish hit",
        "our time limit or the longest answer its maker allows. It is not counted.",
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
            f"{APPS[task.app]}. [Film of the oracle](films/{template}.mp4), {len(task.oracle)} steps.", "",
            "| Before | After |", "|---|---|",
            f"| ![The start of {template}](films/{template}-start.jpg) | ![The finished {template}](films/{template}-end.jpg) |", "",
            "> " + task.prompt.strip().replace("\n", "\n> "), "", *tried(trials, template),
        ]  # fmt: skip
    (HERE / "docs" / "tasks.md").write_text("\n".join(page) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

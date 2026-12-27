"""What each app is, what a model can use in it, and what can be varied. The one source for docs/apps.md and for the website.

uv run python scripts/environments.py        writes docs/apps.md
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

from deskbench.env import Setup, typed
from deskbench.task import Task, public_tasks

HERE = Path(__file__).parent.parent
EVERY = (
    "Screenshots, a mouse and a keyboard: click, double-click, move, drag, scroll, type, press keys, wait. No files, no web, and no "
    "other view into the app."
)
ORACLE = (
    "The oracle works under the same switches, with the same actions. It never types the name of a command. Unlike a model, it knows "
    "the answer and where every button is."
)
ALWAYS, NEVER, SWITCH = "Always on", "Not in this app", "On or off"
APPS: dict[str, dict[str, Any]] = {
    "cadcraft": {
        "name": "CADCraft",
        "kind": "2D drawing",
        "about": "A drawing program in the style of AutoCAD, with toolbars, a properties panel and a command line.",
        "build": "Built from source at commit 541382b. Our two switches are the only changes, and both are off by default.",
        "picture": "nest",
        "has": "Toolbars, menus, dialogs, layers, the properties panel, copy and paste, zoom, and snapping to corners and centres.",
        "commands": (
            SWITCH,
            "Command names on the command line. Off, the line only takes answers to a tool's questions.",
        ),
        "scripts": ("Goes with commands", "LISP, script files and formulas. Models write whole solvers in LISP."),
        "positions": (
            SWITCH,
            "Coordinates, distances and angles as numbers. Off, they can't be typed and aren't shown anywhere, and only the tools to "
            "draw, edit and look are on. Parts are picked up, turned and snapped into place.",
        ),
        "graded": "Every shape in the drawing, to 0.01 mm unless the request says otherwise.",
        "oracle": "Clicks shapes and toolbar buttons and types distances. With positions off it has a second table: it picks up a "
        "corner and clicks the corner it belongs on, and types no number at all.",
        "varies": [
            "sizes, shapes and counts",
            "where the work lies in the drawing",
            "how places and sizes are put into words",
            "the zoom at the start",
            "six screen sizes, and 100, 125 or 150% scaling",
            "the size and place of the window",
            "new requests while the work goes on",
            "typed commands and typed positions, on or off",
        ],
    },
    "solidcraft": {
        "name": "SolidCraft",
        "kind": "3D modelling",
        "about": "A program for solid parts in the style of Fusion, with sketches, features, a history and parameters.",
        "build": "Version 0.73.0 as released. The assistant, update checks and usage statistics are off, by the app's own settings.",
        "picture": "resize",
        "has": "The ribbon, dialogs, sketches, named parameters with formulas, the list of parts, the history and a view that turns.",
        "commands": (ALWAYS, "A search that runs one command by its name. It can't compute, so it is no shortcut."),
        "scripts": (NEVER, "Parameters take formulas, which some tasks ask for."),
        "positions": (ALWAYS, "Distances and angles are typed into dialogs."),
        "graded": "Each solid: volume, centre, faces and place. Parts with a parameter are rebuilt at sizes the model never saw.",
        "oracle": "Picks parts from the list and buttons from the ribbon, and types values into the dialogs.",
        "varies": ["shapes, sizes and the arrangement of parts"],
    },
    "materialcraft": {
        "name": "MaterialCraft",
        "kind": "Image and material graphs",
        "about": "A node editor for textures in the style of Substance Designer. Pictures flow through nodes that shift, turn and blend.",
        "build": "Version 0.5.0 as released.",
        "picture": "relink",
        "has": "The node graph, the settings of every node, the library, and the 2D and 3D previews.",
        "commands": (NEVER, "Everything is a button, a menu or a node."),
        "scripts": ("Always on", "Function nodes work as in the app. There is no text to program in."),
        "positions": (ALWAYS, "Shifts and angles are typed into a node's settings or set with sliders."),
        "graded": "The picture that comes out, compared with the goal field by field. How the graph looks doesn't matter.",
        "oracle": "Drags wires from node to node and types values into a node's settings.",
        "varies": ["shapes, the order of the steps and the layout of the graph"],
    },
    "qcad": {
        "name": "QCAD",
        "kind": "2D drawing",
        "about": "The open-source edition of a long-lived drawing program, with its own way to select, move and turn.",
        "build": "Version 3.33.1, built from source. Our one change is the switch for scripts.",
        "picture": "rust",
        "has": "Tool panels, menus, dialogs, snaps, the property editor and the command line.",
        "commands": (
            ALWAYS,
            "The command line takes names as well as coordinates. The oracle uses it for coordinates only.",
        ),
        "scripts": (
            SWITCH,
            "The script console, and programs typed into number fields. Off in every benchmark task; sums still work.",
        ),
        "positions": (ALWAYS, "Coordinates on the command line, values in fields."),
        "graded": "Every shape in the drawing, to 0.01 mm.",
        "oracle": "Clicks a part, a tool and the command line, and types the distance or the angle.",
        "varies": ["shapes, sizes and the sheet", "scripts, on or off"],
    },
    "rustgis": {
        "name": "RustGIS",
        "kind": "Maps",
        "about": "A map program in the style of ArcGIS Pro, with layers, attribute tables and a ribbon.",
        "build": "Version 0.12.0 as released.",
        "picture": "index",
        "has": "The map, the list of layers, the attribute table, selection tools and zoom.",
        "commands": (ALWAYS, "A search that runs one command by its name. It can't compute."),
        "scripts": (NEVER, "Its SQL needs a program that isn't installed here."),
        "positions": (ALWAYS, "The tasks ask for entries in a table, not for places."),
        "graded": "Every value in every table, and that nothing else on the map was changed.",
        "oracle": "Opens the table of a layer and types each value into its cell.",
        "varies": ["the landscape, the sheets and the names"],
    },
    "qgis": {
        "name": "QGIS",
        "kind": "Maps",
        "about": "The best-known open-source map program.",
        "build": "Version 3.34 from Ubuntu. A small library of ours switches off the functions that amount to a programming language.",
        "picture": "masts",
        "has": "The map, the list of layers, the attribute table, selection tools, zoom, and field expressions with sums, text and CASE.",
        "commands": (ALWAYS, "A search that finds menu entries, layers and settings."),
        "scripts": (
            SWITCH,
            "Python, layers made with SQL, and expression functions that loop or work out geometry. Off in every benchmark task: with "
            "them on, a model wrote a line of sight solver in the field calculator.",
        ),
        "positions": (ALWAYS, "The tasks ask for entries in a table, not for places."),
        "graded": "Every value in every table, and that nothing else on the map was changed.",
        "oracle": "Opens the table of a layer and fills the column with one CASE expression.",
        "varies": ["the landscape, the places and the shapes", "scripts, on or off"],
    },
}
SCREENS = "Every task is proven at 1920 x 1080 and at 1280 x 720. DeepSeek works on the smaller screen, all other models on the larger."


def chosen(tasks: Iterable[Task]) -> list[tuple[str, dict[str, str]]]:
    """Every template once, with what can be typed in it."""
    return list({t.template: (t.template, typed(t.app, cast(Setup, t.mode or "controls"))) for t in tasks}.values())


def main() -> None:
    frozen = public_tasks(["v0.1"])
    ids = {t.id for t in frozen}
    hand = [t for t in public_tasks() if t.id not in ids and t.mode.endswith("by-hand")]
    page = [
        "# The six apps", "",
        "What a model can use in each app, what is switched off, and what can be varied. Switches are in the app itself. The prompt never",
        "mentions them.", "",
        f"**Everywhere the same.** {EVERY} {SCREENS}", "",
        f"**The oracle.** {ORACLE}", "",
        "**Three things that can be typed.** *Commands*: starting a tool by its name. *Scripts*: any programming language in the app.",
        "*Positions*: exact coordinates, distances and angles.", "",
        "| Task | App | Commands | Scripts | Positions |", "|---|---|---|---|---|",
        *(f"| `{n}` | {APPS[t.app]['name']} | {s['commands']} | {s['scripts']} | {s['positions']} |"
          for t in {t.template: t for t in frozen}.values() for n, s in chosen([t])), "",
        "Outside v0.1 there are tasks with positions off, all in CADCraft: "
        + ", ".join(f"`{n}`" for n, _ in chosen(hand)) + ". `uv run deskbench tasks` lists every task with its switches.",
    ]  # fmt: skip
    for key, a in APPS.items():
        page += [
            "", f"## {a['name']}", "", f"{a['kind']}. {a['about']} {a['build']}", "",
            f"![{a['name']} at the start of a task](films/{a['picture']}-start.jpg)", "",
            f"- **On screen:** {a['has']}",
            *(f"- **{what.capitalize()}:** {a[what][0].lower()}. {a[what][1]}" for what in ("commands", "scripts", "positions")),
            f"- **What is graded:** {a['graded']}", f"- **The oracle's way:** {a['oracle']}",
            f"- **Can be varied for training:** {'; '.join(a['varies'])}.",
            "- **Tasks in v0.1:** " + ", ".join(f"`{n}`" for n, _ in chosen(t for t in frozen if t.app == key)),
        ]  # fmt: skip
    (HERE / "docs" / "apps.md").write_text("\n".join(page) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

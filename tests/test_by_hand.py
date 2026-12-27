"""Work by hand: the same puzzle as the typed one, and an app in which no number can be typed or read."""

import io
import json
import math

import pytest
from PIL import Image

from deskbench.apps import NoRoute, module
from deskbench.env import ROOT, SETTINGS, SETUPS, SWITCHES, TYPED, ContainerEnv, setup_of
from deskbench.placing import PUBLIC as PLACING
from deskbench.templates import PUBLIC, make

BOX = {"id": "a", "cmd": "rectang", "p1": [20, 20], "p2": [60, 50]}
POST = {"id": "b", "cmd": "line", "points": [[80, 30], [100, 60]]}


@pytest.fixture(scope="module")
def tasks():
    return {name: make(PUBLIC[name], 1, 1) for name in PLACING}


def test_the_same_puzzle_as_the_typed_one(tasks):
    typed = json.loads((ROOT / "tasks" / "nest-1.json").read_text(encoding="utf-8"))
    hand = tasks["nest_by_hand"]
    assert (hand.start, hand.prompt) == (typed["start"], typed["prompt"])
    made = json.loads((ROOT / "tasks" / "nest-by-hand-1.json").read_text(encoding="utf-8"))
    assert sorted(map(str, made["goal"])) == sorted(map(str, typed["goal"]))


def test_every_one_always_runs_by_hand(tasks):
    assert {t.mode for t in tasks.values()} == {"by-hand"}


def test_no_oracle_types_a_number():
    for name in PLACING:
        for path in (ROOT / "tasks").glob(f"{name.replace('_', '-')}-*.json"):
            ops = json.loads(path.read_text(encoding="utf-8"))["oracle"]
            said = [op[1] for op in ops if op[0] in ("say", "type")]
            assert ops and not any(c.isdigit() for text in said for c in text), path.name


def look(*start):
    """What the table is given: here only the outlines, with their own names as handles."""
    m = module("cadcraft", "by-hand")
    box = [[20, 20], [60, 20], [60, 50], [20, 50]]
    shapes = {"a": box, "b": [[80, 30], [100, 60]]}
    entities = [
        {"handle": k, "geometry": {"type": "lwPolyline", "closed": k == "a", "vertices": [{"p": {"x": x, "y": y}, "bulge": 0} for x, y in v]}}
        for k, v in shapes.items()
    ]  # fmt: skip
    return m, m.Look(entities, {k: [k] for k in shapes}, m.CASE_VIEW)


def test_only_places_to_snap_to_have_a_route():
    m, here = look()
    ops = m.recipe({"cmd": "move", "handles": ["@a"], "delta": [60, 10]}, here)
    assert [op[0] for op in ops] == ["key", "at", "tool", "at", "at"]
    for step in (
        {"cmd": "move", "handles": ["@a"], "delta": [61, 10]},
        {"cmd": "rotate", "handles": ["@a"], "base": [40, 35], "angle": 90},
        {"cmd": "rotate", "handles": ["@a"], "base": [20, 20], "angle": 33},
        {"cmd": "circle", "center": [5, 5], "radius": 3},
        {"cmd": "offset", "handle": "@a", "distance": 3, "side": [0, 0]},
    ):
        with pytest.raises(NoRoute):
            m.recipe(step, here)


@pytest.mark.container
def test_no_number_goes_in_or_out():
    m = module("cadcraft", "by-hand")
    with ContainerEnv("by-hand") as env:
        env.reset((1280, 720), 1, m.setup(m.CASE_VIEW, [BOX]), [BOX, POST])

        def button(name):
            x, y = env.call("button", label=name)
            env.act("click", {"x": x, "y": y})

        def said():
            s = env.state()["cmdline"]
            return s["prompt"], s["history"][-1]

        before = env.state()["entities"]
        for text in ("LIST\n", "(+ 1 2)\n", "MOVE\n"):
            env.act("type", {"text": text})
            assert said()[0].strip() == "Command:"
        button("Line")
        for text in ("1,1\n", "@5<30\n", "#7,7\n"):
            env.act("type", {"text": text})
            assert "Numbers can't be typed here" in said()[1]
        x, y = env.call("pixel", x=80, y=30)
        env.act("click", {"x": x, "y": y})
        env.act("type", {"text": "25\n"})  # a length in the direction of the pointer
        assert "Numbers can't be typed here" in said()[1]
        env.act("key", {"keys": "Escape"})
        assert env.state()["entities"] == before

        # What tells positions is off in the menus and the toolbars too. The control channel can still do everything.
        for name in ("Hatch", "Create Block"):
            button(name)
            assert "That is off here" in said()[1]
        assert env.call("execute", command="dist", params={"p1": [0, 0], "p2": [3, 4]})


@pytest.mark.container
def test_commands_and_positions_are_two_switches():
    """With commands on and positions off, a typed name starts a tool, and nothing that takes or tells a number works."""
    m = module("cadcraft", "commands-by-hand")
    with ContainerEnv("commands-by-hand") as env:
        env.reset((1280, 720), 1, m.setup(m.CASE_VIEW, [BOX]), [BOX, POST])

        def typed(text):
            env.act("type", {"text": text})
            s = env.state()["cmdline"]
            return s["prompt"], s["history"][-1]

        before = env.state()["entities"]
        assert typed("LINE\n")[0].strip() != "Command:"
        assert "Numbers can't be typed here" in typed("1,1\n")[1]
        env.act("key", {"keys": "Escape"})
        for text in ("LIST\n", "DIST\n", "(+ 1 2)\n", "SCRIPT\n"):
            assert typed(text)[0].strip() == "Command:", text
        assert env.state()["entities"] == before


def test_no_switch_is_promised_that_an_app_does_not_have():
    for app, rules in TYPED.items():
        kinds = {(rules["commands"], rules["scripts"]) == ("switch", "switch"), rules["scripts"] == "switch"}
        assert ("controls" in SETUPS[app] and "standard" in SETUPS[app]) == (True in kinds), app
        assert ("by-hand" in SETUPS[app]) == (rules["positions"] == "switch"), app


def test_each_setup_is_one_way_to_set_the_two_switches():
    assert setup_of(False, True) == "controls" and setup_of(True, False) == "commands-by-hand"
    assert set(SETTINGS) == set(SWITCHES) and len(set(SETTINGS.values())) == 4


@pytest.mark.container
def test_the_window_looks_the_same_whatever_the_size_and_place():
    """Two boxes of different sizes are picked in turn. The panel and the status bar may not tell them apart."""
    m = module("cadcraft", "by-hand")
    other = {"id": "b", "cmd": "rectang", "p1": [75, 25], "p2": [95, 60]}

    def seen(setup):
        shots = []
        with ContainerEnv(setup) as env:
            env.reset((1920, 1080), 1, m.setup(m.CASE_VIEW, [BOX]), [BOX, other])
            for spot in ((40, 20), (85, 25)):
                env.act("key", {"keys": "Escape"})
                x, y = env.call("pixel", x=spot[0], y=spot[1])
                env.act("click", {"x": x, "y": y})
                shots.append(Image.open(io.BytesIO(env.screenshot())).convert("RGB"))
        return [[s.crop(part).tobytes() for s in shots] for part in ((1625, 80, 1920, 1050), (0, 1056, 1920, 1080))]

    panel, bar = seen("by-hand")
    assert panel[0] == panel[1] and bar[0] == bar[1]
    panel, bar = seen("controls")  # and this test can tell
    assert panel[0] != panel[1] and bar[0] != bar[1]


@pytest.mark.container
def test_a_corner_snaps_exactly_and_right_angles_are_locked():
    m = module("cadcraft", "by-hand")
    with ContainerEnv("by-hand") as env:
        env.reset((1280, 720), 1, m.setup(m.CASE_VIEW, [BOX]), [BOX, POST])
        x, y = env.call("button", label="Line")
        env.act("click", {"x": x, "y": y})
        x, y = env.call("pixel", x=80, y=30)
        env.act("click", {"x": x + 4, "y": y - 3})  # a little beside the corner
        env.act("click", {"x": x + 90, "y": y + 25})  # and a slanted pull
        env.act("key", {"keys": "Return"})
        new = env.state()["entities"][-1]["geometry"]
        a, b = new["a"], new["b"]
        assert math.dist((a["x"], a["y"]), (80, 30)) < 1e-9
        assert b["y"] == a["y"] and b["x"] > a["x"]

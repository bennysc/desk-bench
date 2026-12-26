"""Needs Docker and the app image. Run with: pytest -m container"""

import pytest

from deskbench.env import ContainerEnv

SETUP = [("new", {"metric": True}), ("zoom", {"mode": "window", "p1": [-20, -60], "p2": [140, 80]})]
pytestmark = pytest.mark.container


def test_line_breaks_in_typed_text_press_enter_and_the_box_is_offline():
    with ContainerEnv() as env:
        env.reset((1920, 1080), 1, SETUP)
        env.act("type", {"text": "RECTANG\n0,0\n100,60\n"})
        state = env.state()
        assert len(state["entities"]) == 1, state["cmdline"]
        env.act("type", {"text": "CIRCLE\n10,10\n-3\n"})  # a leading minus must not be read as an option
        assert len(env.state()["entities"]) == 1
        env.act("key", {"keys": "Escape"})
        env.act("key", {"keys": "ctrl+z"})
        assert env.state()["entities"] == []
        assert env.screenshot()[:4] == b"\x89PNG"


def test_controls_only_blocks_command_names_but_not_buttons_or_values():
    with ContainerEnv("controls") as env:
        env.reset((1920, 1080), 1, SETUP)
        for line in (
            "CIRCLE 10,10 3\n",
            "c\n",
            '(command "CIRCLE" "10,10" 3)\n',
            'circle {"center":[1,1],"radius":2}\n',
        ):
            env.act("type", {"text": line})
            state = env.state()
            assert state["entities"] == [], line
            assert state["cmdline"]["prompt"].strip() == "Command:", line
        assert any("Typed commands are off" in h for h in state["cmdline"]["history"])
        x, y = env.call("button", label="Circle")
        env.act("click", {"x": x, "y": y})
        env.act("type", {"text": "10,10\n"})
        env.act("type", {"text": "'zoom\n"})  # a command inside a command
        env.act("type", {"text": "D\n"})  # an option of the running command
        env.act("type", {"text": "6\n"})
        circles = [e["geometry"] for e in env.state()["entities"]]
        assert [(c["type"], c["radius"]) for c in circles] == [("circle", 3.0)]


def test_controls_only_blocks_autocomplete_clicks():
    with ContainerEnv("controls") as env:
        env.reset((1920, 1080), 1, SETUP)
        env.act("type", {"text": "circ"})
        for y in (1006, 985, 965):  # where the suggestions open, just above the command line
            env.act("click", {"x": 900, "y": y})
            assert env.state()["cmdline"]["prompt"].strip() == "Command:"


def test_controls_only_blocks_the_calculators_paste_button():
    with ContainerEnv("controls") as env:
        env.reset((1920, 1080), 1, SETUP)
        env.call("execute", command="ui.panel.quickcalc", params={})
        env.act("wait", {"seconds": 1})
        env.act("click", {"x": 1450, "y": 169})
        env.act("type", {"text": "CIRCLE 10,10 3 "})
        env.act("click", {"x": 1462, "y": 195})
        state = env.state()
        assert state["entities"] == []
        assert any("Typed commands are off" in h for h in state["cmdline"]["history"])  # the click did land


def test_controls_only_blocks_scripts_and_lisp_from_the_menu():
    with ContainerEnv("controls") as env:
        env.reset((1920, 1080), 1, SETUP)
        for n, y in enumerate((335, 215), 1):  # Tools > Run Script..., Tools > Load Application...
            env.act("click", {"x": 228, "y": 44})
            env.act("click", {"x": 265, "y": y})
            state = env.state()
            assert state["cmdline"]["prompt"].strip() == "Command:"
            assert sum("Scripts and LISP are off" in h for h in state["cmdline"]["history"]) == n, y

"""QCAD in its container: reading the drawing, the recipes, and what the recipe test catches."""

import time
from random import Random

import pytest

from deskbench.apps import qcad
from deskbench.env import ContainerEnv
from deskbench.geometry import Fact, compare, facts
from deskbench.recipes import check_case

pytestmark = pytest.mark.container
PLATE = {"id": "a", "cmd": "rectang", "p1": [0, 0], "p2": [40, 20]}


@pytest.fixture(scope="module")
def env():
    with ContainerEnv("controls", "qcad") as e:
        e.reset((1280, 720), 1, [])
        yield e


def test_the_same_shape_drawn_two_ways_reads_the_same(env):
    lines = [{"cmd": "line", "points": [[0, 0], [40, 0], [40, 20], [0, 20], [0, 0]]}]
    longer = [{**PLATE, "p2": [40, 21]}]
    one, two, three = (facts(env.replay([s])["states"][0]) for s in ([PLATE], lines, longer))
    assert compare(one, two, 1e-6)["passed"]
    assert not compare(one, three)["passed"]


def test_a_turn_goes_to_the_left(env):
    turn = {"cmd": "rotate", "handles": ["@a"], "base": [0, 0], "angle": 90}
    made = facts(env.replay([[PLATE, turn]])["states"][0])
    assert compare(made, facts(env.replay([[{**PLATE, "p1": [-20, 0], "p2": [0, 40]}]])["states"][0]), 1e-6)["passed"]


def test_the_window_shows_what_was_built_without_one(env):
    start = [PLATE, {"cmd": "circle", "center": [60, 10], "radius": 6}]
    env.call("fresh", start=start, setup=qcad.setup(qcad.CASE_VIEW, start))
    shown = facts(env.state()["entities"])
    assert compare(shown, facts(env.replay([start])["states"][0]), 1e-6)["passed"]
    assert Fact("circle", (60.0, 10.0, 6.0)).kind in {f.kind for f in shown}


def test_mouse_recipes_match_the_command_and_wrong_ones_do_not(env):
    for cmd in ("move", "rotate"):
        *start, step = qcad.cases(cmd, Random(3))[0]
        assert check_case(env, start, step, app="qcad") == []

        def other(ops, last=[None]):  # noqa: B006
            return [["say", op[1] + "5"] if op[0] == "say" else op for op in ops]

        assert "different result" in check_case(env, start, step, other, app="qcad")[0]


def test_unsaved_changes_do_not_stop_the_next_drawing(env):
    for _ in range(2):
        *start, step = qcad.cases("erase", Random(1))[0]
        assert check_case(env, start, step, app="qcad") == []


def typed(e, text):
    x, y = e.call("button", label="CommandEdit")
    e.act("click", {"x": x, "y": y})
    e.act("key", {"keys": "ctrl+a"})
    e.act("type", {"text": text + "\n"})
    time.sleep(0.5)
    line = e.state()["cmdline"]
    return line["prompt"], line["history"]


@pytest.mark.parametrize("setup", ["standard", "controls"])
def test_programs_run_only_in_the_standard_setup(setup):
    """A model could write a solver in them, so in the controls setup nothing takes more than a sum."""
    allowed = setup == "standard"
    with ContainerEnv(setup, "qcad") as e:
        e.reset((1280, 720), 1, [])
        assert any("42.5" in h for h in typed(e, "=2*(20+sqrt(1.5625))")[1])
        program = typed(e, "=(function(){var k=0;for(var i=0;i<78;i++){k+=1};return k})()")[1]
        assert any(h.strip().endswith("78") for h in program) is allowed
        before = e.screenshot()
        assert (typed(e, "runscript")[0] != "Command:") is allowed
        if not allowed:
            typed(e, "ge")
            assert len(e.screenshot()) == pytest.approx(len(before), rel=0.2)  # no console has opened

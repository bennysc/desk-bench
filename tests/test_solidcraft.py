"""SolidCraft in its container: reading solids, the recipes, and what the recipe test catches."""

from random import Random

import pytest

from deskbench.apps import solidcraft
from deskbench.env import ContainerEnv
from deskbench.geometry import compare, facts
from deskbench.recipes import check_case

pytestmark = pytest.mark.container


def box(x0, x1, **more):
    size = {"length": x1 - x0, "width": 40, "height": 10}
    return {"cmd": "solid.box", "corner": [x0, 0, 0], **size, **more}


def test_one_solid_made_two_ways_reads_the_same():
    whole = [box(0, 60, operation="new", body_name="A")]
    halves = [box(0, 25, operation="new", body_name="A"), box(25, 60, operation="join", targets=["A"])]
    apart = [box(0, 25, operation="new", body_name="A"), box(25, 60, operation="new", body_name="B")]
    with ContainerEnv(app="solidcraft") as env:
        one, two, three = (facts(env.replay([s])["states"][0]) for s in (whole, halves, apart))
    assert compare(one, two, 1e-6)["passed"]
    assert not compare(one, three)["passed"]


def test_moves_by_mouse_match_the_command_and_wrong_ones_do_not():
    cases = solidcraft.cases("solid.move", Random(7))
    with ContainerEnv(app="solidcraft") as env:
        env.reset((1280, 720), 1, [])
        *start, step = cases[4]
        assert check_case(env, start, step, app="solidcraft") == []

        def other_angle(ops):
            return [["say", op[1] + "5"] if op[0] == "say" else op for op in ops]

        assert "different result" in check_case(env, start, step, other_angle, app="solidcraft")[0]


def test_solidcraft_refuses_a_setup_it_cannot_lock():
    with pytest.raises(ValueError, match="controls"):
        ContainerEnv("controls", "solidcraft")

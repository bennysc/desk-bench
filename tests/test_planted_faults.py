"""The checks are only worth something if they fail when they should. Each test breaks one thing on purpose."""

import copy
from random import Random

import pytest

from deskbench.apps import cadcraft
from deskbench.build import check_headless, check_steps, exam
from deskbench.env import ContainerEnv
from deskbench.recipes import check_case
from deskbench.task import Task
from deskbench.templates import PUBLIC, make

pytestmark = pytest.mark.container
SCREEN = ("controls", (1280, 720))


@pytest.fixture(scope="module")
def built():
    out = {}
    with ContainerEnv() as env:
        for name in ("plate", "adjust"):
            task = make(PUBLIC[name], 7, 1)
            bad, made = check_headless(env, task)
            assert not bad
            out[name] = (task, made)
    return out


def broken_steps(built, name, change) -> list[str]:
    task, made = copy.deepcopy(built[name])
    change(made["ops"])
    return check_steps(task, made, *SCREEN)


def broken_exam(built, name, change) -> list[str]:
    task: Task = copy.deepcopy(built[name][0])
    change(task)
    return exam(task, *SCREEN)


def test_steps_catch_a_value_that_is_slightly_off(built):
    def nudge(ops):
        assert ops[1][3][0] == "say"
        ops[1][3][1] = str(float(ops[1][3][1]) + 0.0001)

    assert "after command 2 (circle)" in broken_steps(built, "plate", nudge)[0]


def test_steps_catch_a_click_on_the_wrong_object(built):
    def swap(ops):  # move the object that should be resized, and the other way round
        ops[0][1], ops[1][1] = ops[1][1], ops[0][1]

    assert "after command 1 (move)" in broken_steps(built, "adjust", swap)[0]


def test_steps_catch_a_command_left_open(built):
    assert "after command 1 (rectang)" in broken_steps(built, "plate", lambda ops: ops[0].pop())[0]


def test_exam_fails_an_oracle_that_ignores_the_change(built):
    assert broken_exam(built, "plate", lambda t: t.stages[0].oracle.clear())


def test_exam_fails_an_oracle_that_does_something_extra(built):
    extra = [["key", "Escape"], ["tool", "Circle"], ["say", "20,20"], ["say", "1"]]
    assert broken_exam(built, "adjust", lambda t: t.oracle.extend(extra))


def test_exam_fails_when_the_goal_is_wrong(built):
    def shift(t):
        t.goal[0][1] += 0.001  # well inside what a model is allowed

    assert broken_exam(built, "adjust", shift)


def test_exam_fails_an_oracle_that_types_a_command_name(built):
    def typed(t):
        t.oracle[:0] = [["say", "ZOOM"]]

    assert broken_exam(built, "adjust", typed)


def test_builder_rejects_commands_that_are_wasted_or_wander():
    hole = {"id": "h", "cmd": "circle", "center": [30, 30], "radius": 5}

    def wrong_with(*steps) -> str:
        task = Task("t", "t", "short", "", [[-20, -20], [90, 90]], list(steps))
        return " ".join(check_headless(env, task)[0])

    with ContainerEnv() as env:
        assert wrong_with(hole) == ""
        nothing = {"cmd": "move", "handles": ["@h"], "delta": [0, 0]}
        assert "is not needed" in wrong_with(hole, nothing)
        away = {"cmd": "move", "handles": ["@h"], "delta": [9, 0]}
        back = {"cmd": "move", "handles": ["@h"], "delta": [-9, 0]}
        assert "undoes earlier progress" in wrong_with(hole, away, back)


def test_builder_catches_a_prompt_with_two_answers():
    square = {"id": "s", "cmd": "rectang", "p1": [10, 10], "p2": [40, 40]}
    lines = {"cmd": "line", "points": [[10, 10], [40, 10], [40, 40], [10, 40]], "closed": True}
    off = {**lines, "points": [[10, 10], [40, 10], [40, 40.5], [10, 40]]}
    with ContainerEnv() as env:
        for way, says in ((lines, ""), (off, "two answers"), (square, "proves nothing")):
            task = Task("t", "t", "short", "", [[-20, -20], [90, 90]], [square], other_ways=[[way]])
            bad = " ".join(check_headless(env, task)[0])
            assert says in bad if says else bad == ""


def test_recipe_checker_catches_broken_recipes():
    with ContainerEnv("controls") as env:
        env.reset((1280, 720), 1, [])
        for cmd, op in (("circle", -1), ("copy", -1), ("mirror", -1), ("fillet", 3)):
            *start, step = cadcraft.cases(cmd, Random(f"{cmd}:0"))[0]
            assert check_case(env, start, step) == []
            assert check_case(env, start, step, sabotage=lambda ops, op=op: [o for o in ops if o is not ops[op]])

"""Big, labelled drawings where the work can only be seen after changing the view."""

import time

import pytest

from deskbench.build import check_headless, check_steps, exam
from deskbench.env import ContainerEnv
from deskbench.task import Task

pytestmark = pytest.mark.container


def panel(view, needs_view=True) -> Task:
    """A 900 x 600 panel: 300 holes, labels, a dimension, and one tiny connector with a hole that is out of line."""
    start = [{"cmd": "rectang", "p1": [0, 0], "p2": [900, 600]}]
    start += [{"cmd": "circle", "center": [40 + 41 * (i % 20), 60 + 34 * (i // 20)], "radius": 6} for i in range(260)]
    start += [{"cmd": "circle", "center": [700 + 4 * (i % 10), 540 + 4 * (i // 10)], "radius": 1} for i in range(39)]
    start += [
        {"id": "bad", "cmd": "circle", "center": [736.5, 552], "radius": 1},
        {"cmd": "text", "at": [695, 575], "height": 8, "text": "X14"},
        {"cmd": "mtext", "at": [100, 570], "height": 8, "text": "FRONT PANEL"},
        {"cmd": "dimlinear", "p1": [0, 0], "p2": [900, 0], "at": [450, -25]},
        {"cmd": "dimaligned", "p1": [0, 0], "p2": [0, 600], "at": [-25, 300]},
    ]
    look = [{"cmd": "view", "p1": [685, 530], "p2": [775, 590]}] if needs_view else []
    steps = [*look, {"cmd": "move", "handles": ["@bad"], "delta": [-0.5, 0]}]
    prompt = "In connector X14 one pin hole is out of line with the rest of the grid. Put it in its place."
    return Task("panel", "panel", "short", prompt, view, steps, start=start, needs_view=needs_view)


WHOLE, CORNER = [[-60, -60], [1120, 800]], [[0, 0], [300, 200]]


@pytest.fixture(scope="module")
def env():
    with ContainerEnv() as e:
        yield e


def test_a_big_drawing_is_checked_quickly(env):
    t = time.time()
    bad, _ = check_headless(env, panel(WHOLE))
    assert not bad and time.time() - t < 45


def test_a_task_that_needs_no_zoom_may_not_claim_it(env):
    easy = panel(CORNER)
    easy.steps = [{"cmd": "view", "p1": [20, 20], "p2": [200, 150]}, {"cmd": "circle", "center": [20, 30], "radius": 4}]
    assert "from the first view" in " ".join(check_headless(env, easy)[0])


def test_without_a_zoom_the_small_hole_cannot_be_reached(env):
    with pytest.raises(ValueError, match="no clear place to click"):
        check_headless(env, panel(WHOLE, needs_view=False))


@pytest.mark.parametrize("view", [WHOLE, CORNER], ids=["too small to click", "out of sight"])
def test_the_oracle_looks_closer_and_then_solves_it(env, view):
    task = panel(view)
    bad, made = check_headless(env, task)
    assert not bad
    assert ["tool", "Zoom Window"] in task.oracle
    assert check_steps(task, made, "controls", (1920, 1080)) == []
    assert exam(task, "standard", (1280, 720)) == []


def test_one_wheel_notch_zooms_like_a_real_mouse(env):
    env.reset((1280, 720), 1, panel(WHOLE).setup)
    x, y = env.call("pixel", x=500, y=300)
    before = env.state()["view"]["height"]
    env.act("scroll", {"x": x, "y": y, "direction": "up", "amount": 1})
    assert abs(before / env.state()["view"]["height"] - 1.6) < 0.02

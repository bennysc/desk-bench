"""MaterialCraft: the graph gives what the puzzle was worked out for, and the reference picture is no way around it."""

import time
from random import Random

import pytest

from deskbench import relinking
from deskbench.apps import materialcraft
from deskbench.env import ContainerEnv
from deskbench.geometry import compare, facts
from deskbench.recipes import check_case
from deskbench.task import public_tasks


def test_every_move_can_be_taken_back():
    tile = Random(1).getrandbits(64)
    for k in range(len(relinking.MOVES)):
        assert relinking.moved(relinking.moved(tile, k), k, True) == tile


def test_a_puzzle_has_one_order_and_is_not_found_at_once():
    source, tools, goal = relinking.puzzle(Random(5), 4, 4, 1000)
    assert relinking.orders(source, tools, goal) == 1
    assert relinking.tries(source, tools, goal) >= 1000


@pytest.mark.container
def test_the_reference_shows_the_goal_but_cannot_be_used():
    [task] = public_tasks(["relink-1"])
    nodes = [s for s in task.start if s["cmd"] == "graph.node.add"]
    reference = next(n for n, s in enumerate(nodes, 1) if s["params"].get("resource") == "Reference")
    output = task.steps[-1]["to"]
    wire = {"cmd": "graph.connect", "from": reference, "to": output, "toPort": "input"}
    with ContainerEnv(app="materialcraft") as env:
        shown = env.replay([task.start, [wire]])["states"][1]  # here the reference is left as it is
        assert compare(facts(shown), task.final, 1)["passed"]
        env.reset((1280, 720), 1, task.setup, [*task.start, wire])
        time.sleep(32)  # the app hangs up on silence, which must not end a run
        assert not compare(facts(env.state()["entities"]), task.final, 1)["passed"]


@pytest.mark.container
def test_wires_pulled_by_mouse():
    with ContainerEnv(app="materialcraft") as env:
        env.reset((1280, 720), 1, [])
        for *start, step in materialcraft.cases("graph.connect", Random(3)):
            assert check_case(env, start, step, app="materialcraft") == []

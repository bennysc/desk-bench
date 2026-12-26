"""MaterialCraft: the graph gives what the puzzle was worked out for, and the reference picture is no way around it."""

import base64
import io
import time
from collections import Counter
from random import Random

import pytest
from PIL import Image

from deskbench import relinking
from deskbench.apps import materialcraft
from deskbench.env import ContainerEnv
from deskbench.geometry import compare, facts
from deskbench.recipes import check_case
from deskbench.task import public_tasks
from deskbench.templates import PUBLIC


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


@pytest.mark.container
@pytest.mark.parametrize("size", [(1280, 720), (1920, 1080)])
def test_numbers_typed_into_a_node(size):
    with ContainerEnv(app="materialcraft") as env:
        env.reset(size, 1, [])
        for *start, step in materialcraft.cases("graph.node.param", Random(size[0])):
            assert check_case(env, start, step, app="materialcraft") == []


@pytest.mark.container
def test_the_decals_fill_the_atlas_without_overlapping():
    """The app itself works out the finished picture, so this also checks our idea of what its numbers mean."""
    task = PUBLIC["atlas"](Random(3), 3)
    with ContainerEnv(app="materialcraft") as env:
        [_, done] = env.replay([task.start, task.steps])["states"]
    fields = done[0]["geometry"]["fields"]
    assert not any(fields[1::2])  # every field has one color all over
    means = fields[::2]
    n = len(means) // 3
    colors = Counter(zip(means[:n], means[n : 2 * n], means[2 * n :], strict=True))
    decals = [s for s in task.start if s.get("name", "").startswith("Decal")]
    assert (0, 0, 0) not in colors
    # The app makes all colors lighter in the same way, so compare how much each one covers.
    sizes = [
        sum(p != (0, 0, 0) for p in Image.open(io.BytesIO(base64.b64decode(d["png"]))).get_flattened_data())
        for d in decals
    ]
    locked = 256 - sum(sizes) // 256
    assert sorted(colors.values()) == sorted([s // 256 for s in sizes] + [locked])

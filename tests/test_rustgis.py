"""RustGIS in its container, and the search that proves a set of map sheets fits together in one way."""

import json
from random import Random

import pytest

from deskbench import sheets
from deskbench.apps import rustgis
from deskbench.env import ContainerEnv
from deskbench.geometry import compare, facts, progress
from deskbench.recipes import check_case


def test_a_sheet_turned_four_times_is_the_same():
    s = ((1, 0, 0), (0, 2, 0), (0, 0, 1), (2, 0, 0))
    assert sheets.turned(s, 4) == s
    assert sheets.turned(sheets.turned(s, 1), 3) == s
    assert sheets.turned(s, 1)[1] == s[0]  # what was on the right is at the top


def test_the_search_finds_every_order_and_only_those():
    # Two sheets in a row. A mark near the start of one border is near the end of the other.
    a = ((1, 0, 0), (0, 2, 0), (0, 2, 0), (0, 2, 0))
    fits, not_quite = ((0, 2, 0), (0, 2, 0), (0, 0, 1), (0, 2, 0)), ((0, 2, 0), (0, 2, 0), (1, 0, 0), (0, 2, 0))
    assert sheets.orders([a, fits], 2, 1)[0] == [[0, 1]]
    assert sheets.orders([a, sheets.turned(fits, 1)], 2, 1)[0] == [[0, 1]]
    assert sheets.orders([a, not_quite], 2, 1)[0] == []


def test_filling_in_wrong_letters_earns_nothing():
    def index(*letters):
        cells = [{"type": "value", "row": k, "value": f"Index: sheet = {v}"} for k, v in enumerate(letters) if v]
        return facts([{"handle": str(k), "geometry": g} for k, g in enumerate(cells)])

    begin, goal = index("A", "", ""), index("A", "B", "C")
    assert progress(index("A", "C", "B"), begin, goal) == 0
    assert progress(index("A", "B", ""), begin, goal) == 0.5


@pytest.fixture(scope="module")
def env():
    with ContainerEnv(app="rustgis") as e:
        e.reset((1280, 720), 1, [])
        yield e


@pytest.mark.container
def test_typing_down_a_column_matches_the_command_and_a_wrong_letter_does_not(env):
    *start, step = rustgis.cases("fill", Random(5))[1]
    assert check_case(env, start, step, app="rustgis") == []

    def slip(ops):
        return [["type", "\nI\n"] if op == ops[3] else op for op in ops]

    assert "different result" in check_case(env, start, step, slip, app="rustgis")[0]


@pytest.mark.container
def test_moving_or_deleting_a_shape_is_noticed(env):
    *start, _ = rustgis.cases("fill", Random(5))[0]
    moved, fewer = json.loads(start[0]["text"]), json.loads(start[0]["text"])
    moved["features"][3]["geometry"]["coordinates"][1] = 0.01
    del fewer["features"][4]
    whole = facts(env.replay([start])["states"][0])
    for other in (moved, fewer):
        changed = facts(env.replay([[{**start[0], "text": json.dumps(other)}]])["states"][0])
        assert not compare(changed, whole)["passed"]

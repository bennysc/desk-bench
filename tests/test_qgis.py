"""QGIS in its container: the recipe, what counts as a change, and that programs and SQL work only in the
standard setup."""

import json
import subprocess
import time
from random import Random

import pytest

from deskbench.apps import qgis
from deskbench.env import ContainerEnv
from deskbench.geometry import compare, facts
from deskbench.recipes import check_case

pytestmark = pytest.mark.container


@pytest.fixture(scope="module")
def env():
    with ContainerEnv("controls", app="qgis") as e:
        e.reset((1280, 720), 1, [])
        yield e


def test_filling_a_column_matches_the_command_and_a_wrong_letter_does_not(env):
    *start, step = qgis.cases("fill", Random(5))[1]
    assert check_case(env, start, step, app="qgis") == []

    def slip(ops):
        value = f"'{step['values'][1]}'"
        return [["type", op[1].replace(value, "'wrong'")] if op[0] == "type" else op for op in ops]

    assert "different result" in check_case(env, start, step, slip, app="qgis")[0]


def test_moving_or_deleting_a_shape_is_noticed(env):
    *start, _ = qgis.cases("fill", Random(5))[0]
    moved, fewer = json.loads(start[0]["text"]), json.loads(start[0]["text"])
    moved["features"][3]["geometry"]["coordinates"][1] = 0.01
    del fewer["features"][4]
    whole = facts(env.replay([start])["states"][0])
    for other in (moved, fewer):
        changed = facts(env.replay([[{**start[0], "text": json.dumps(other)}]])["states"][0])
        assert not compare(changed, whole)["passed"]


def test_no_way_to_write_programs():
    *start, _ = qgis.cases("fill", Random(5))[0]
    with ContainerEnv("controls", app="qgis") as env:
        env.reset((1280, 720), 1, [], start)
        assert env.state()["python"] is False  # the function editor, macros and form scripts all need it
        for text, value in (("1 + 2 * 3", "7"), ("round(2.6)", "3"), ("case when 1 = 1 then 'a' else 'b' end", "a")):
            assert env.call("works_out", text=text)[0] == value
        for text in (
            "array(1, 2)",
            "aggregate('Plots', 'count', 1)",
            "$geometry",
            "eval('1')",
            "with_variable('a', 1, @a)",
        ):
            assert "switched off" in env.call("works_out", text=text)[1], text
        env.act("key", {"keys": "ctrl+alt+p"})  # the Python console
        env.act("key", {"keys": "ctrl+l"})
        time.sleep(1.5)
        env.act("click", {"x": 205, "y": 434})  # Virtual Layer
        assert "Virtual Layer" in str(env.state()["cmdline"]["history"])
        for _ in range(2):  # into the field for the query: the first click is what switches the page off
            env.act("click", {"x": 800, "y": 460})
        env.act("type", {"text": "select 1"})
        assert "QgsVirtualLayerSourceSelectBase" not in env.state()["focus"]
        assert "select" not in env.state()["cmdline"]["buffer"]


def test_the_standard_setup_leaves_python_and_expressions_on():
    *start, _ = qgis.cases("fill", Random(5))[0]
    with ContainerEnv("standard", app="qgis") as env:
        env.reset((1280, 720), 1, [], start)
        assert env.state()["python"] is True
        assert env.call("works_out", text="array_length(array(1, 2))")[0] == "2"
        env.act("key", {"keys": "ctrl+alt+p"})
        time.sleep(4)
        env.act("type", {"text": "iface.mainWindow().setWindowTitle('QGIS '+str(6*7))\n"})
        time.sleep(1)
        assert "42" in subprocess.run(
            ["docker", "exec", env.name, "sh", "-c", "DISPLAY=:10 xdotool search --name 'QGIS 42' getwindowname"],
            capture_output=True, text=True,
        ).stdout  # fmt: skip

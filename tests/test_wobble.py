from random import Random

import pytest

from deskbench import hand
from deskbench.apps import cadcraft
from deskbench.env import ContainerEnv
from deskbench.oracle import to_call
from deskbench.recipes import check_case

pytestmark = pytest.mark.container


@pytest.mark.parametrize("commands", [("trim", "fillet", "offset"), ("move", "extend", "arraypolar")])
def test_a_click_only_chooses_and_never_sets_a_position(monkeypatch, commands):
    """Every click lands up to 3 pixels off, and the drawing is still the same to 0.000001 mm."""
    rng = Random(str(commands))

    def shaky(op, env):
        name, args = to_call(op, env)
        if name == "click":
            args = {"x": args["x"] + rng.randint(-3, 3), "y": args["y"] + rng.randint(-3, 3)}
        return name, args

    monkeypatch.setattr(hand, "to_call", shaky)
    with ContainerEnv("controls") as env:
        env.reset((1280, 720), 1, [])
        for cmd in commands:
            *start, step = cadcraft.cases(cmd, Random(f"{cmd}:0"))[0]
            assert check_case(env, start, step) == []

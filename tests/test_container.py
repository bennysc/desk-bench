"""Needs Docker and the app image. Run with: pytest -m container"""

import pytest

from deskbench import plate
from deskbench.env import ContainerEnv

pytestmark = pytest.mark.container


def test_line_breaks_in_typed_text_press_enter_and_the_box_is_offline():
    with ContainerEnv() as env:
        env.reset((1920, 1080), 1, plate.SETUP)
        env.act("type", {"text": "RECTANG\n0,0\n100,60\n"})
        state = env.state()
        assert len(state["entities"]) == 1, state["cmdline"]
        env.act("type", {"text": "CIRCLE\n10,10\n-3\n"})  # a leading minus must not be read as an option
        assert len(env.state()["entities"]) == 1
        env.act("key", {"keys": "Escape"})
        env.act("key", {"keys": "ctrl+z"})
        assert env.state()["entities"] == []
        assert env.screenshot()[:4] == b"\x89PNG"

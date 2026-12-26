import pytest

from deskbench.actions import BadAction, normalize_keys, parse
from deskbench.method import typed_commands
from deskbench.plate import GOAL, score
from deskbench.runlog import diff
from deskbench.runner import trimmed

SIZE = (1920, 1080)


def circle(x: float, y: float, r: float, handle: str = "1") -> dict:
    return {"handle": handle, "geometry": {"type": "circle", "center": {"x": x, "y": y}, "radius": r}}


def test_positions_in_both_coordinate_systems():
    assert parse("click", {"x": 960, "y": 540}, SIZE, "pixels").args["x"] == 960
    a = parse("click", {"x": 500, "y": 500}, SIZE, "norm1000").args
    assert (a["x"], a["y"]) == (960, 540)
    with pytest.raises(BadAction):
        parse("click", {"x": 1921, "y": 0}, SIZE, "pixels")
    with pytest.raises(BadAction):
        parse("click", {"x": 5}, SIZE, "pixels")


def test_keys():
    assert normalize_keys("Ctrl+Z") == "ctrl+z"
    assert normalize_keys("enter") == "Return"
    assert normalize_keys("f8") == "F8"
    with pytest.raises(BadAction):
        normalize_keys("Return; rm")


def test_state_diff_tracks_objects_by_handle():
    a = {"entities": [circle(0, 0, 1, "a"), circle(5, 5, 1, "b")], "undo": 1}
    b = {"entities": [circle(0, 0, 2, "a"), circle(9, 9, 1, "c")], "undo": 2}
    d = diff(a, b)
    assert [len(d[k]) for k in ("added", "removed", "changed")] == [1, 1, 1]
    assert d["moved"] == ["undo"]


def test_empty_drawing_fails_and_goal_has_six_facts():
    assert len(GOAL) == 6
    assert score([])["passed"] is False


def test_old_screenshots_are_dropped_in_batches():
    def shown(turns: int) -> list[bool]:
        shot = {
            "role": "user",
            "content": [{"type": "text", "text": "t"}, {"type": "image_url", "image_url": {}}],
            "_shot": True,
        }
        out = trimmed([dict(shot) for _ in range(turns)], 3, 12)
        assert all("_shot" not in m for m in out)
        return [any(p["type"] == "image_url" for p in m["content"]) for m in out]

    assert [sum(shown(n)) for n in (1, 3, 12, 13, 22, 23)] == [1, 3, 12, 3, 12, 3]
    for n in range(1, 40):
        now, after = shown(n), shown(n + 1)
        assert now[-1] and now == sorted(now)  # always the newest ones
        assert after[:n] == now or sum(after) == 3  # the start only changes when a batch is dropped


def test_typed_command_names_are_counted_but_answers_are_not():
    def typed(step: int, text: str) -> dict:
        return {"step": step, "action": {"name": "type", "args": {"text": text}}}

    def prompt(step: int, p: str) -> dict:
        return {"step": step, "state": {"cmdline": {"prompt": p}}}

    env = [prompt(0, "Command: "), prompt(1, "CIRCLE Specify radius of circle or [Diameter]:"), prompt(2, "Command: ")]
    assert [x["step"] for x in typed_commands([typed(1, "CIRCLE 0,0"), typed(2, "3")], env)] == [1]
    assert typed_commands([typed(1, "10,10"), typed(2, "D")], env) == []

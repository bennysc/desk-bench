import pytest

from deskbench.actions import BadAction, normalize_keys, parse
from deskbench.geometry import Fact, compare, facts, merged, progress
from deskbench.geometry import line as ln
from deskbench.method import reached_out, typed_commands
from deskbench.runlog import diff
from deskbench.runner import trimmed
from deskbench.task import Stage, Task, ready, score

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


def line(x1: float, y1: float, x2: float, y2: float) -> dict:
    return {"handle": "9", "geometry": {"type": "line", "a": {"x": x1, "y": y1}, "b": {"x": x2, "y": y2}}}


def poly(*points: tuple[float, float, float], closed: bool = True) -> dict:
    vertices = [{"p": {"x": x, "y": y}, "bulge": b} for x, y, b in points]
    return {"handle": "8", "geometry": {"type": "lwPolyline", "closed": closed, "vertices": vertices}}


def test_a_shape_counts_the_same_however_it_was_drawn():
    box = facts([poly((0, 0, 0), (10, 0, 0), (10, 5, 0), (0, 5, 0))])
    assert box == facts([line(10, 5, 10, 0), line(0, 0, 10, 0), line(0, 5, 0, 0), line(4, 5, 0, 5), line(4, 5, 10, 5)])
    assert box == facts([poly((10, 5, 0), (10, 0, 0), (3, 0, 0), (0, 0, 0), (0, 5, 0), (10, 5, 0), closed=False)])
    slot = facts([poly((0, 0, 0), (10, 0, 1), (10, 4, 0), (0, 4, 1))])
    turned = facts([poly((0, 4, 0), (10, 4, -1), (10, 0, 0), (0, 0, -1))])  # clockwise
    assert [f.kind for f in slot] == ["arc", "arc", "line", "line"]
    assert compare(turned, slot)["passed"]
    assert facts([poly((0, 0, 1), (6, 0, 1))])[0].to_json() == ["circle", 3.0, 0.0, 3.0]


def test_copies_and_corners_are_not_merged_away():
    assert len(merged([ln(0, 0, 10, 0), ln(0, 0, 10, 0)])) == 2
    assert len(merged([ln(0, 0, 10, 0), ln(5, 0, 15, 0)])) == 2
    assert len(merged([ln(0, 0, 10, 0), ln(10, 0, 10, 5)])) == 2


def test_progress_counts_only_the_work_asked_for():
    keep, stray, new = Fact("circle", (0, 0, 9)), Fact("circle", (50, 0, 3)), Fact("circle", (90, 0, 3))
    begin, goal = [keep, stray], [keep, new]
    assert progress(begin, begin, goal) == 0
    assert progress([keep], begin, goal) == 0.5  # removed the stray one
    assert progress([keep, stray, new], begin, goal) == 0.5  # added the new one
    assert progress(goal, begin, goal) == 1
    assert progress([], [], goal) == 0
    assert compare([stray, new], goal, begin=begin)["passed"] is False  # breaking what was right still fails


def changed_task() -> Task:
    stage = Stage("Lower it by 9", [], [["circle", 10, 10, 3], ["circle", 50, 21, 8]])
    return Task("t", "t", "short", "", [[0, 0], [1, 1]], [], stages=[stage],
                goal=[["circle", 10, 10, 3], ["circle", 50, 30, 8]])  # fmt: skip


def test_scores_say_how_far_off_a_miss_is():
    task = changed_task()
    task.stages = []
    assert score(task, [])["passed"] is False
    r = score(task, [circle(10, 10, 3), circle(50, 32, 8)])
    assert (r["passed"], r["progress"], r["unexpected"], r["misses"][0]["off_by"]) == (False, 0.5, 1, 2)
    assert score(task, [circle(50, 30, 8), circle(10, 10, 3)])["passed"]


def test_change_is_judged_from_where_the_object_really_was():
    task = changed_task()
    good, off = [circle(10, 10, 3), circle(50, 30, 8)], [circle(10, 10, 3), circle(51, 30, 8)]
    r = score(task, [circle(10, 10, 3), circle(50, 21, 8)], 1, good)
    assert r["passed"] and r["change"] == {"sent": 1, "applied": True, "old_gone": True}
    r = score(task, [circle(10, 10, 3), circle(51, 21, 8)], 1, off)  # 1 mm off before, moved exactly right
    assert not r["passed"] and r["change"]["applied"]
    r = score(task, good, 1, good)  # ignored
    assert not r["passed"] and not r["change"]["applied"]
    r = score(task, [*good, circle(50, 21, 8)], 1, good)  # copied, original left behind
    assert not r["passed"] and not r["change"]["old_gone"]
    r = score(task, good)  # finished before the change could be sent
    assert not r["passed"] and r["progress"] == 1 and r["change"] == {"sent": 0}


def test_requests_come_one_at_a_time():
    a, b = ["circle", 10, 10, 3], ["circle", 50, 30, 8]
    a2, b2, a3 = ["circle", 10, 10, 5], ["circle", 50, 39, 8], ["circle", 10, 10, 3]
    stages = [Stage("a", [], [a2, b]), Stage("b", [], [a2, b2]), Stage("a again", [], [a3, b2])]
    task = Task("t", "t", "short", "", [[0, 0], [1, 1]], [], stages=stages, goal=[a, b])

    def sends(sent, *circles, prompt="Command: ") -> bool:
        return ready(task, sent, [circle(*c) for c in circles], prompt)

    assert sends(0, a[1:], (51, 30, 8))  # 1 mm off is close enough
    assert not sends(0, a[1:], prompt="CIRCLE Specify radius") and not sends(0, b[1:])
    assert not sends(1, a[1:], b[1:])  # the first change is not made yet
    assert not sends(1, a2[1:]) and sends(1, a2[1:], b[1:])  # what the second is about must exist
    assert not sends(1, a[1:], a2[1:], b[1:])  # old hole left behind
    assert not sends(2, a2[1:], b[1:]) and sends(2, a2[1:], b2[1:])
    assert not sends(3, a3[1:], b2[1:])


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


def test_leaving_the_app_is_noticed_and_ordinary_lisp_is_not() -> None:
    def typed(text: str) -> dict:
        return {"step": 1, "action": {"name": "type", "args": {"text": text}}}

    for text in ('(startapp "sh" "-c ls")', '(setq f (open "a.txt" "w"))', "_.SHELL\n", "/tmp/start.dxf"):
        assert reached_out([typed(text)]), text
    for text in ("CIRCLE 0,0 5", '(ssget "X")', '(command "_.ZOOM" "_E")', "PLINE 0,0 10,0 C", "3/4"):
        assert not reached_out([typed(text)]), text

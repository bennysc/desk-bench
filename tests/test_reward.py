from deskbench.reward import Reward, Weights, nearness, value
from deskbench.task import Stage, Task

A, B, C, D = ["circle", 10, 10, 3], ["circle", 50, 30, 8], ["circle", 90, 10, 3], ["circle", 50, 21, 8]


def ents(*facts):
    return [{"handle": str(i), "geometry": {"type": "circle", "center": {"x": x, "y": y}, "radius": r}}
            for i, (_, x, y, r) in enumerate(facts)]  # fmt: skip


def task(begin, *goals):
    first, *later = goals
    stages = [Stage(str(i), [], goal=g) for i, g in enumerate(later)]
    return Task("t", "t", "short", "", [[0, 0], [1, 1]], [], begin=begin, goal=first, stages=stages)


def play(t, *states, weights=None):
    r = Reward(t, weights)
    return r, [r.step(ents(*s), k) for s, k in states]


def test_a_perfect_run_earns_exactly_one_however_it_is_split():
    t = task([], [A, B, C])
    slow, _ = play(t, ([A], 0), ([A, B], 0), ([A, B, C], 0))
    fast, _ = play(t, ([C, B, A], 0))
    assert slow.finish(True)["total"] == fast.finish(True)["total"] == 1
    assert slow.finish(False)["total"] == 0.3


def test_undoing_gives_it_back():
    r, earned = play(task([], [A, B]), ([A], 0), ([], 0), ([A], 0), ([], 0))
    assert earned[0] > 0 and earned[1] == -earned[0] and abs(sum(earned)) < 1e-9


def test_damage_and_clutter_cost_something():
    t = task([A, B], [A, B, C])
    _, good = play(t, ([A, B, C], 0))
    _, clutter = play(t, ([A, B, C, ["circle", 200, 200, 1]], 0))
    _, damage = play(t, ([A, C], 0))
    assert good[0] == 0.3 and 0 < clutter[0] < good[0] and damage[0] == 0


def test_a_request_never_costs_anything():
    t = task([], [A, B], [A, D])
    r, earned = play(t, ([A], 0), ([A, B], 0), ([A, B], 1), ([A, D], 1))
    assert earned[2] == 0 and min(earned) >= 0
    assert abs(r.finish(True)["total"] - 1) < 1e-4
    early, _ = play(t, ([B], 0), ([D], 1), ([D, A], 1))  # asked to move it before everything was drawn
    assert abs(early.finish(True)["total"] - 1) < 1e-4


def test_nearly_right_earns_part_and_can_be_turned_off():
    assert nearness(0.001) == nearness(0.01) == 1 and nearness(5) == 0 and nearness(0.05) > nearness(0.5) > nearness(2)
    t = task([], [B])
    near = ["circle", 50.05, 30, 8]
    _, part = play(t, ([near], 0))
    _, none = play(t, ([near], 0), weights=Weights(near=0))
    assert 0 < part[0] < 0.3 * 0.5 and none[0] < 0
    w = Weights()
    shape = play(t, ([near], 0))[0].now
    assert value(shape, [], shape, w) == 1


def test_leaving_the_old_shape_alone_is_no_near_miss():
    moved = ["circle", 50, 31, 8]
    _, earned = play(task([B], [moved]), ([B], 0))
    assert earned == [0]

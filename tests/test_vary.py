import math
import re
from random import Random

from deskbench import where
from deskbench.geometry import Fact
from deskbench.task import public_tasks
from deskbench.vary import clone, movable, place, sheet
from deskbench.world import SMALLEST, TITLE, random_world

BIG, SMALL = Fact("circle", (30, 40, 10)), Fact("circle", (80, 40, 3))
RECT = ("the rectangle", 10.0, 20.0, 110.0, 70.0)


def test_a_circle_is_only_named_when_the_name_fits_no_other():
    assert "the largest circle" in where.names([BIG, SMALL], 0) and "the smallest circle" in where.names(
        [BIG, SMALL], 1
    )
    twin = Fact("circle", (30, 40.5, 10))
    assert where.names([BIG, twin], 0) == []


def test_the_words_give_the_place():
    """Work the place out again from the sentence alone."""
    for seed in range(300):
        text, (x, y) = where.inside(Random(seed), RECT)
        across, up = re.search(r"([\d.]+)(% of the way across| mm) from the rectangle's (left|right)", text), re.search(
            r"and ([\d.]+)(% of the way (?:up|down)| mm) from the rectangle's (bottom|top)", text)  # fmt: skip
        assert across and up, text
        a = float(across[1])
        b = float(up[1]) * (1 if up[2] == " mm" else 0.5)
        assert math.isclose(x, 10 + a if across[3] == "left" else 110 - a, abs_tol=1e-6), text
        assert math.isclose(y, 20 + b if up[3] == "bottom" else 70 - b, abs_tol=1e-6), text


def test_between_and_around():
    for seed in range(50):
        text, (x, y) = where.between(Random(seed), ("A", BIG), ("B", SMALL))
        share = 0.5 if "halfway" in text else float(re.match(r"(\d+)%", text)[1]) / 100
        assert math.isclose(x, 30 + 50 * share) and y == 40
        text, (x, y) = where.around(Random(seed), "A", BIG)
        assert math.isclose(math.dist((x, y), (30, 40)), float(text.split(" mm")[0]))
        assert (x > 30) == ("right" in text) and (y > 40) == ("above" in text)


def test_moving_a_task_moves_the_words_and_the_steps_alike():
    [plate] = public_tasks(["plate-1"])
    moved = clone(plate)
    assert place(moved, Random(1)) and " 0,0" not in moved.prompt
    dx, dy = map(float, re.search(r"at (-?[\d.]+),(-?[\d.]+)", moved.prompt).groups())
    first, old = moved.steps[0], plate.steps[0]
    assert [first["p1"][0] - old["p1"][0], first["p1"][1] - old["p1"][1]] == [dx, dy]
    assert moved.view[0][0] == plate.view[0][0] + dx


def test_every_public_template_that_moves_is_reworded():
    moved = 0
    for t in public_tasks():
        for change in (lambda q: place(q, Random(2)), lambda q: sheet(q, Random(2), [Fact.of(f) for f in q.goal])):
            q = clone(t)
            if change(q) and " 0,0" in t.prompt:
                moved += 1
                assert " 0,0" not in q.prompt, q.prompt
    assert moved >= 10


def test_a_prompt_that_names_other_places_is_left_alone():
    [plate] = public_tasks(["plate-1"])
    for text in ("Draw a circle at 0,0 and one at 5,7.", "Start at the origin.", "Draw a circle."):
        t = clone(plate)
        t.prompt = text
        assert not movable(t)


def test_worlds_fit_the_screen_and_leave_the_app_enough_room():
    for seed in range(500):
        w = random_world(Random(seed))
        x, y, wide, high = w.window or [0, 0, *w.screen]
        assert wide / w.scale >= SMALLEST[0] - 1 and high / w.scale >= SMALLEST[1] - 1
        assert x >= 0 and x + wide <= w.screen[0] and y + high <= w.screen[1] and (not w.window or y >= TITLE)

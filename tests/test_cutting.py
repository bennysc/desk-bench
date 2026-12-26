"""The shapes behind the QCAD templates, and the counts that prove there is one arrangement."""

from random import Random

import pytest

from deskbench import cutting as c


def test_four_quarter_turns_bring_a_part_back():
    part = frozenset({(0, 0, 0), (0, 0, 1), (1, 0, 0), (1, 0, 1), (1, 0, 2), (1, 0, 3)})
    assert c.turn(part, 1) != part
    assert c.turn(c.turn(part, 1), 3) == part


def test_the_edge_of_a_square_with_half_cut_away_is_a_triangle():
    half = frozenset({(0, 0, 3), (0, 0, 0)})  # below and to the right of the diagonal from 0,0 to 1,1
    assert sorted(c.edge(half) or []) == [(0, 0), (1, 0), (1, 1)]


def test_parts_that_touch_only_at_a_point_have_no_edge():
    assert c.edge(c.quarters(((0, 0), (1, 1)))) is None


@pytest.mark.parametrize("full", [True, False])
def test_counting_arrangements(full):
    two = c.quarters(((0, 0), (1, 0)))
    square = c.quarters(((0, 0), (1, 0), (0, 1), (1, 1)))
    # Two equal bars fill a 2 x 2 square lying or standing. Which bar is which makes no difference.
    assert c.ways(square, [two, two], full, limit=9)[0] == 2
    # One bar in a row of three has two places, and leaves a gap.
    row = c.quarters(((0, 0), (1, 0), (2, 0)))
    assert c.ways(row, [two], full, limit=9)[0] == (0 if full else 2)


def test_equal_parts_count_once_when_they_leave_gaps():
    one = c.quarters(((0, 0),))
    assert c.ways(c.quarters(((0, 0), (1, 0), (2, 0))), [one, one], full=False, limit=9)[0] == 3


@pytest.mark.parametrize("name", sorted(c.PUBLIC))
def test_no_two_parts_lie_on_each_other_at_the_start(name):
    task = c.PUBLIC[name](Random(5), 5)
    boxes = []
    for s in task.start:
        if s.get("id"):
            xs, ys = zip(*s["vertices"], strict=True)
            boxes.append((min(xs), min(ys), max(xs), max(ys)))
    for i, a in enumerate(boxes):
        for b in boxes[:i]:
            assert a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]

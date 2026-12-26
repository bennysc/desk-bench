from random import Random

from deskbench.estates import forms, plan, splits


def test_a_shape_has_each_way_to_lie_once():
    assert len(forms(((0, 0), (1, 0), (0, 1), (1, 1)))) == 1  # square
    assert len(forms(((0, 0), (1, 0), (2, 0)))) == 2  # bar
    assert len(forms(((0, 0), (0, 1), (0, 2), (1, 0)))) == 8  # L


def test_every_split_is_found_and_houses_decide_between_them():
    field = {(x, y) for x in range(2) for y in range(4)}
    # Two lots of four: squares above each other, bars side by side, or two Ls, which lie in two ways.
    assert len(splits(field, [(0, 0), (1, 3)], 4, limit=99)[0]) == 4
    assert len(splits(field, [(0, 0), (0, 3)], 4, limit=99)[0]) == 3
    assert len(splits(field, [(0, 0), (1, 0)], 4, limit=99)[0]) == 1


def test_a_planned_estate_has_equal_lots_with_one_house_each():
    lots, houses, _ = plan(Random(4), 6, 5, 0.7, 0)
    assert sum(map(len, lots)) == len(set().union(*lots)) == 30
    assert all(home in lot for home, lot in zip(houses, lots, strict=True))
    assert len({forms(tuple((x, y) for x, y in lot))[0] for lot in lots}) == 1

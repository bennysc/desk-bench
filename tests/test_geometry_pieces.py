from random import Random

from deskbench.geometry import compare, line, merged


def shuffled(pieces, seed):
    return merged(Random(seed).sample(pieces, len(pieces)))


def test_the_same_ink_gives_the_same_facts_in_any_order_and_pieces():
    """A frame edge with the edges of two jigsaw pieces along it, and one longer edge that starts where they meet."""
    pieces = [line(0, 0, 90, 30), line(0, 0, 30, 10), line(30, 10, 90, 30), line(30, 10, 60, 20)]
    first = merged(pieces)
    assert len(first) == 3
    for seed in range(50):
        assert shuffled(pieces, seed) == first


def test_pieces_within_tolerance_of_one_line_are_one_line():
    """Sonnet put a jigsaw together to 0.00003 mm and was failed, because this join asked for far more."""
    got = merged([line(20.000012, 19.999991, 25.557368, 54.199298), line(25.557531, 54.199306, 33.000032, 100.000022)])
    assert compare(got, [line(20, 20, 33, 100)])["passed"]


def test_a_visible_bend_a_gap_and_a_copy_are_still_caught():
    whole = [line(0, 0, 100, 0)]
    assert not compare(merged([line(0, 0, 50, 0.03), line(50, 0.03, 100, 0)]), whole)["passed"]
    assert not compare(merged([line(0, 0, 50, 0), line(50.02, 0, 100, 0)]), whole)["passed"]
    assert not compare(merged([line(0, 0, 100, 0), line(0, 0, 100, 0)]), whole)["passed"]
    assert not compare(merged([line(0, 0, 60, 0), line(40, 0, 100, 0)]), whole)["passed"]
    assert len(merged([line(0, 0, 100, 0), line(100, 0, 100, 50), line(0, 5, 100, 5)])) == 3

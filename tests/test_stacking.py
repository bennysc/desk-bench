from random import Random

from deskbench.apps.solidcraft import after, angles_of, axis_angle, in_steps, turn
from deskbench.stacking import TURNS, extent, home, puzzle, solve, turned, ways


def test_there_are_24_ways_to_lie_and_none_is_a_mirror_image():
    assert len(TURNS) == 24
    screw = home([(0, 0, 0), (1, 0, 0), (1, 1, 0), (1, 1, 1)])
    mirrored = home([(-x, y, z) for x, y, z in screw])
    assert mirrored not in ways(screw)


def test_the_angles_we_type_give_the_turn_we_mean():
    for angles in TURNS.values():
        m = in_steps(angles)
        same = in_steps(angles_of(turn(*axis_angle(m))))
        assert max(abs(a - b) for r, s in zip(m, same, strict=True) for a, b in zip(r, s, strict=True)) < 1e-6
    # X first, then Y: what the app's own dialog made of 90, 90, 0.
    assert after(turn([0, 1, 0], 90), turn([1, 0, 0], 90)) == in_steps((90, 90, 0))
    axis, angle = axis_angle(in_steps((90, 90, 0)))
    assert angle == 120 and [round(a, 6) for a in axis] == [0.57735, 0.57735, -0.57735]


def test_a_puzzle_has_one_answer_and_the_solver_counts_right():
    cube = [(x, y, z) for x in range(2) for y in range(2) for z in range(2)]
    slab = home([c for c in cube if c[2] == 0])
    assert solve([slab, slab], frozenset(cube), limit=99)[0] == 6  # three ways to cut, two ways to hand out the halves
    fixed, loose = puzzle(Random(5), (4, 3, 3), 6, 150)
    everything = [c for p in fixed + loose for c in p]
    assert len(everything) == len(set(everything)) == 36
    assert (
        solve([turned(home(p), m) for p, m in zip(loose, TURNS, strict=False)], frozenset(c for p in loose for c in p))[
            0
        ]
        == 1
    )
    assert all(max(extent(home(p))) <= 4 for p in loose)

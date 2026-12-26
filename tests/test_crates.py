from deskbench.templates import ROOMS, plan


def test_every_room_in_the_table_is_proven_by_the_search():
    for moves, crates, end in ROOMS:
        assert plan(list(crates)) == (moves, {end[1:]})

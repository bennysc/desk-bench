"""QCAD templates about cutting parts from what is left of a sheet: parts with mitred corners, and a sheet with rust on it."""

from __future__ import annotations

from collections import Counter
from random import Random

from .nesting import SIDES, Cell, Shape, home, kind, outline, split
from .task import Step, Task

# A quarter of a square, cut along both diagonals: its square and which side it is on (0 right, 1 top, 2 left, 3 bottom).
Bit = tuple[int, int, int]
Part = frozenset[Bit]
Corner = tuple[float, float]
UNIT = 20
ENOUGH = 10_000  # places our own search has to try before it is sure. A draft that needs fewer gives too much away
SIDE = [(1, 0), (0, 1), (-1, 0), (0, -1)]  # where each of the four looks


def quarters(cells: Shape) -> Part:
    return frozenset((x, y, k) for x, y in cells for k in range(4))


def turn(part: Part, times: int) -> Part:
    """Turned to the left, and moved back so that it starts at 0, 0."""
    for _ in range(times % 4):
        part = frozenset((-y, x, (k + 1) % 4) for x, y, k in part)
    x0, y0 = min(b[0] for b in part), min(b[1] for b in part)
    return frozenset((x - x0, y - y0, k) for x, y, k in part)


def edge(part: Part) -> list[Corner] | None:
    """The corners of a part in order, or None if it has a hole or touches itself at a point."""
    ways: dict[Corner, Corner] = {}
    sides: set[tuple[Corner, Corner]] = set()
    for x, y, k in part:
        ring: list[Corner] = [(x + 1, y), (x + 1, y + 1), (x, y + 1), (x, y)]
        a, b = ring[k], ring[(k + 1) % 4]
        middle = (x + 0.5, y + 0.5)
        for side in ((a, b), (b, middle), (middle, a)):
            if side[::-1] in sides:
                sides.remove(side[::-1])
            else:
                sides.add(side)
    for a, b in sides:
        if a in ways:
            return None
        ways[a] = b
    start = min(ways)
    path = [start]
    while ways[path[-1]] != start:
        path.append(ways[path[-1]])
    if len(path) < len(ways):
        return None
    out = []
    for before, here, after in zip([path[-1], *path], path, [*path[1:], path[0]], strict=False):
        cross = (here[0] - before[0]) * (after[1] - here[1]) - (here[1] - before[1]) * (after[0] - here[0])
        if abs(cross) > 1e-9:
            out.append(here)
    return out


def ways(free: Part, parts: list[Part], full: bool = True, limit: int = 2, most: int = 400_000) -> tuple[int, int]:
    """In how many ways the parts go into the free space, up to `limit`, and how many places were tried. With `full` they
    must use all of it. Parts that look the same count once."""
    order = sorted(free)
    bit = {b: 1 << i for i, b in enumerate(order)}
    xs, ys = [b[0] for b in order], [b[1] for b in order]
    kinds = Counter(min((turn(p, q) for q in range(4)), key=sorted) for p in parts)
    places: list[list[int]] = []
    for part in kinds:
        found = set()
        for shape in {turn(part, q) for q in range(4)}:
            for dx in range(min(xs), max(xs) + 1):
                for dy in range(min(ys), max(ys) + 1):
                    put = [(x + dx, y + dy, k) for x, y, k in shape]
                    if free.issuperset(put):
                        found.add(sum(bit[b] for b in put))
        places.append(sorted(found))
    everything = (1 << len(order)) - 1
    tried = count = 0

    def go(used: int, left: list[tuple[int, list[int]]]) -> None:
        """`left` holds how many of each kind are still to come and where they can still go."""
        nonlocal tried, count
        tried += 1
        if tried > most:
            raise OverflowError("too many ways to try")
        if not left:
            count += not full or used == everything
            return
        if full:  # whatever covers the first free bit
            rest = everything & ~used
            first = rest & -rest
            options = [(i, m) for i, (_, spots) in enumerate(left) for m in spots if m & first]
        else:  # the kind with the fewest places
            i = min(range(len(left)), key=lambda j: len(left[j][1]) / left[j][0])
            options = [(i, m) for m in left[i][1]]
        for i, m in options:
            n, spots = left[i]
            after = []
            for j, (more, where) in enumerate(left):
                # Two of a kind are placed in order, or every pair would count twice.
                keep = [w for w in where if not w & m and (j != i or full or w > m)]
                if j == i:
                    more = n - 1
                if more:
                    after.append((more, keep))
            if all(len(where) >= more for more, where in after):
                go(used | m, after)
                if count >= limit:
                    return

    go(0, list(zip(kinds.values(), places, strict=True)))
    return count, tried


def offcut(rng: Random, wide: int, high: int) -> frozenset[Cell]:
    """A rectangle with a bite out of two of its corners, so it has no symmetry of its own."""
    a, b, c, d = rng.randint(1, 2), rng.randint(1, 2), rng.randint(2, 3), 1
    gone = {(x, high - 1 - y) for x in range(a) for y in range(b)} | {(wide - 1 - x, y) for x in range(c) for y in range(d)}  # fmt: skip
    return frozenset((x, y) for x in range(wide) for y in range(high)) - gone


def tray(rng: Random, parts: list[Part], lies_right: int, left: float, top: float, room: float, across: int) -> tuple[list[Step], list[Step]]:  # fmt: skip
    """The parts side by side and turned at random, and the steps that bring them home."""
    start: list[Step] = []
    steps: list[Step] = []
    order = rng.sample(range(len(parts)), len(parts))
    right = set(rng.sample(range(len(parts)), lies_right))
    for spot, k in enumerate(order):
        x0, y0 = min(b[0] for b in parts[k]), min(b[1] for b in parts[k])
        shape = turn(parts[k], 0)
        lying = shape if k in right else turn(shape, rng.randint(1, 3))
        ox, oy = left + (spot % across) * room, top - (spot // across) * room
        corners = [[ox + x * UNIT, oy + y * UNIT] for x, y in edge(lying) or []]
        start.append({"id": f"part{k}", "cmd": "pline", "closed": True, "vertices": corners})
        back = next(q for q in range(4) if turn(lying, q) == shape)
        if back:
            # About a point that keeps the part's lower-left corner in place, so it never swings over a neighbour.
            w, h = (max(b[a] for b in lying) + 1 for a in (0, 1))
            about = {1: (h / 2, h / 2), 2: (w / 2, h / 2), 3: (w / 2, w / 2)}[back]
            base = [ox + about[0] * UNIT, oy + about[1] * UNIT]
            steps.append({"cmd": "rotate", "handles": [f"@part{k}"], "base": base, "angle": (0, 90, 180, -90)[back]})
        steps.append({"cmd": "move", "handles": [f"@part{k}"], "delta": [x0 * UNIT - ox, y0 * UNIT - oy]})
    return start, steps


def mitred_parts(rng: Random, plate: frozenset[Cell], sizes: list[int], cuts: int) -> list[Part] | None:
    """Cut the plate into parts, then move halves of squares from one part to its neighbour, which gives slanted edges."""
    whole = split(rng, plate, sizes)
    if not whole:
        return None
    parts = [quarters(p) for p in whole]
    done = 0
    for _ in range(300):
        i = rng.randrange(len(parts))
        x, y, _k = rng.choice(sorted(parts[i]))
        if not all((x, y, k) in parts[i] for k in range(4)):
            continue
        k = rng.randrange(4)
        half = {(x, y, k), (x, y, (k + 1) % 4)}
        # The two squares beside this half. One neighbour must own both sides, so that its new edge is straight.
        beside = [(x + SIDE[s][0], y + SIDE[s][1], (s + 2) % 4) for s in (k, (k + 1) % 4)]
        owner = {next((j for j, p in enumerate(parts) if b in p), None) for b in beside}
        if len(owner) != 1 or None in owner or i in owner:
            continue
        j = next(iter(owner))
        assert j is not None
        mine, theirs = parts[i] - half, parts[j] | half
        if edge(mine) and edge(theirs):
            parts[i], parts[j] = mine, theirs
            done += 1
            if done == cuts:
                return parts
    return None


def mitred(rng: Random, i: int) -> Task:
    """Ability: plan how parts with slanted edges fit together, turned the right way, before moving any of them."""
    wide, high, count = 10, 6, 11
    while True:
        plate = offcut(rng, wide, high)
        sizes = [len(plate) // count + (k < len(plate) % count) for k in range(count)]
        parts = mitred_parts(rng, plate, rng.sample(sizes, count), 4)  # each mitre says which parts belong together
        if not parts:
            continue
        shapes = {min(tuple(sorted(turn(p, q))) for q in range(4)) for p in parts}
        slanted = sum(any(a[0] != b[0] and a[1] != b[1] for a, b in zip(c, [*c[1:], c[0]], strict=True)) for c in map(edge, parts) if c)  # fmt: skip
        if len(shapes) < count or slanted < 5:
            continue
        try:
            n, tried = ways(quarters(tuple(plate)), parts)
            if n == 1 and tried >= ENOUGH:
                break
        except OverflowError:
            continue
    room = 6 * UNIT
    start, steps = tray(rng, parts, 5, wide * UNIT + 50, room - 40, room, 6)
    sheet: Step = {"cmd": "pline", "closed": True, "vertices": [[x * UNIT, y * UNIT] for x, y in outline(tuple(sorted(plate)))]}  # fmt: skip
    return Task(
        id=f"mitred-{i}", template="mitred", kind="long", app="qcad", mode="controls", max_steps=220,
        prompt=(
            f"On the left is an offcut of steel plate. On the right are the {count} parts we want to cut from it, at full "
            "size. Some have mitred corners. Arrange all the parts on the plate so that none of them overlap or stick out "
            "over its edge. They use up the whole plate, and there is only one arrangement that works. You may turn the "
            "parts, but not flip them over: the plate is painted on one side. Leave the outline of the plate where it is."
        ),
        view=[[-30.0, -70.0], [wide * UNIT + 50.0 + 6 * room, 2 * room - 30.0]], start=[sheet, *start], steps=steps,
    )  # fmt: skip


def rusty(rng: Random, wide: int, high: int, count: int) -> tuple[list[Shape], set[Cell], int] | None:
    """Parts on a sheet and as few rust spots as it takes to leave only this arrangement."""
    left = {(x, y) for x in range(wide) for y in range(high)}
    parts: list[Shape] = []
    for k in range(count):
        size, tries = 5 if k < count - 2 else 4, 0
        while True:
            tries += 1
            if tries > 60:
                return None
            part = {rng.choice(sorted(left))}
            while len(part) < size:
                more = sorted({(x + a, y + b) for x, y in part for a, b in SIDES} & left - part)
                if not more:
                    break
                part.add(rng.choice(more))
            shape = home(list(part))
            plain = len({x for x, _ in shape}) == 1 or len({y for _, y in shape}) == 1
            if len(part) == size and not plain and edge(quarters(tuple(part))):
                break
        parts.append(tuple(sorted(part)))
        left -= part
    if len({kind(home(list(p))) for p in parts}) < count:
        return None
    sheet = quarters(tuple((x, y) for x in range(wide) for y in range(high)))
    rust = set(left)

    def only_one(spots: set[Cell]) -> int:
        try:
            free = frozenset(b for b in sheet if b[:2] not in spots)
            n, tried = ways(free, [quarters(p) for p in parts], full=False)
        except OverflowError:
            return 0
        return tried if n == 1 else 0

    best = only_one(rust)
    if not best:
        return None
    for spot in rng.sample(sorted(left), len(left)):
        if tried := only_one(rust - {spot}):
            rust, best = rust - {spot}, tried
    return parts, rust, best


def rust(rng: Random, i: int) -> Task:
    """Ability: the same planning when the parts leave gaps, so that a gap says nothing about a mistake."""
    wide, high, count = 9, 7, 9
    while not (found := rusty(rng, wide, high, count)) or found[2] < ENOUGH:
        pass
    parts, spots, _ = found
    room = 6 * UNIT
    start, steps = tray(rng, [quarters(p) for p in parts], 3, wide * UNIT + 50, room - 40, room, 5)
    sheet: list[Step] = [{"cmd": "rectang", "p1": [0, 0], "p2": [wide * UNIT, high * UNIT]}]
    sheet += [{"cmd": "line", "points": [[x * UNIT, 0], [x * UNIT, high * UNIT]]} for x in range(1, wide)]
    sheet += [{"cmd": "line", "points": [[0, y * UNIT], [wide * UNIT, y * UNIT]]} for y in range(1, high)]
    sheet += [{"cmd": "circle", "center": [(x + 0.5) * UNIT, (y + 0.5) * UNIT], "radius": 6} for x, y in sorted(spots)]
    return Task(
        id=f"rust-{i}", template="rust", kind="long", app="qcad", mode="controls", max_steps=220,
        prompt=(
            f"On the left is a sheet of steel with a grid of {UNIT} mm squares drawn on it. Every circle marks a square that "
            f"has rusted through. On the right are the {count} parts we want to cut from the sheet, at full size. Arrange "
            "all the parts on the sheet so that their edges run along the grid lines, none of them overlap or stick out "
            "over the edge, and none of them covers a rusted square. Some good squares stay empty, but there is only one "
            "arrangement that works. You may turn the parts, but not flip them over: the sheet is painted on one side. "
            "Leave the sheet, its grid and the circles where they are."
        ),
        view=[[-30.0, -70.0], [wide * UNIT + 50.0 + 5 * room, 2 * room - 30.0]], start=[*sheet, *start], steps=steps,
    )  # fmt: skip


PUBLIC = {"mitred": mitred, "rust": rust}

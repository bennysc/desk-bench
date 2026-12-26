"""Templates where the hard part is planning: parts that go together in one way only."""

from __future__ import annotations

from collections import Counter
from random import Random

from .task import Step, Task

Cell = tuple[int, int]
Shape = tuple[Cell, ...]
SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))


def home(cells: list[Cell]) -> Shape:
    """The same shape with its lower-left corner at 0,0."""
    x0, y0 = min(x for x, _ in cells), min(y for _, y in cells)
    return tuple(sorted((x - x0, y - y0) for x, y in cells))


def turned(cells: Shape, quarters: int) -> Shape:
    """Turned counterclockwise. Never flipped."""
    out = list(cells)
    for _ in range(quarters):
        out = [(-y, x) for x, y in out]
    return home(out)


def kind(cells: Shape) -> Shape:
    return min(turned(cells, q) for q in range(4))


def fits(free: frozenset[Cell], parts: Counter[Shape], limit: int = 2) -> int:
    """In how many ways the parts fill the free cells, counted up to `limit`."""
    order = sorted(free)
    bit = {c: 1 << i for i, c in enumerate(order)}
    kinds = list(parts)
    # For each kind and each cell: the places where that cell is the first one the part covers.
    by: list[list[list[int]]] = [[[] for _ in order] for _ in kinds]
    for places, part in zip(by, kinds, strict=True):
        for shape in {turned(part, q) for q in range(4)}:
            for i, (x, y) in enumerate(order):
                put = [(x + a - shape[0][0], y + b - shape[0][1]) for a, b in shape]
                if free.issuperset(put):
                    places[i].append(sum(bit[c] for c in put))
    full, left, found = (1 << len(order)) - 1, [parts[k] for k in kinds], 0

    def go(used: int) -> None:
        nonlocal found
        if used == full:
            found += 1
            return
        first = (~used & -~used).bit_length() - 1
        for k, places in enumerate(by):
            if left[k]:
                left[k] -= 1
                for mask in places[first]:
                    if not mask & used:
                        go(used | mask)
                        if found >= limit:
                            break
                left[k] += 1
                if found >= limit:
                    return

    go(0)
    return found


def split(rng: Random, plate: frozenset[Cell], sizes: list[int]) -> list[Shape] | None:
    """Cut the plate at random into connected parts of these sizes, or None if it came out wrong."""
    left, out = set(plate), []
    for size in sizes:

        def open_sides(c: Cell) -> list[Cell]:
            return [n for a, b in SIDES if (n := (c[0] + a, c[1] + b)) in left]  # noqa: B023

        # Start in the tightest corner, so no scraps are left over.
        cell = min(sorted(left), key=lambda c: (len(open_sides(c)), rng.random()))
        part = [cell]
        left.remove(cell)
        while len(part) < size:
            around = sorted({n for c in part for n in open_sides(c)})
            if not around:
                return None
            cell = min(around, key=lambda c: (len(open_sides(c)), rng.random())) if rng.random() < 0.6 else rng.choice(around)  # fmt: skip
            part.append(cell)
            left.remove(cell)
        out.append(tuple(sorted(part)))
    return out


def outline(cells: Shape) -> list[Cell]:
    """The corners of a shape without holes, counterclockwise."""
    own = set(cells)
    after: dict[Cell, Cell] = {}
    for x, y in cells:
        ring = [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]
        beyond = [(x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)]
        for k in range(4):
            if beyond[k] not in own:
                after[ring[k]] = ring[(k + 1) % 4]
    path = [min(after)]
    while after[path[-1]] != path[0]:
        path.append(after[path[-1]])
    n = len(path)
    return [
        p
        for k, p in enumerate(path)
        if not (path[k - 1][0] == p[0] == path[(k + 1) % n][0] or path[k - 1][1] == p[1] == path[(k + 1) % n][1])
    ]


def nest(rng: Random, i: int) -> Task:
    """Ability: plan how irregular parts fit together before moving any of them. Only with typed commands off: LISP is a
    programming language, and DeepSeek wrote a packing solver in it instead of planning."""
    unit, wide, high, count = 20, 9, 6, 10
    while True:
        # An offcut: a rectangle with a bite out of two of its corners, so it has no symmetry of its own.
        a, b, c, d = rng.randint(1, 2), rng.randint(1, 2), rng.randint(2, 3), 1
        gone = {(x, high - 1 - y) for x in range(a) for y in range(b)} | {(wide - 1 - x, y) for x in range(c) for y in range(d)}  # fmt: skip
        plate = frozenset((x, y) for x in range(wide) for y in range(high)) - gone
        sizes = [len(plate) // count + (k < len(plate) % count) for k in range(count)]
        parts = split(rng, plate, rng.sample(sizes, count))
        if not parts:
            continue
        shapes = [home(list(p)) for p in parts]
        plain = any(len({x for x, _ in s}) == 1 or len({y for _, y in s}) == 1 for s in shapes)
        if not plain and fits(plate, Counter(kind(s) for s in shapes)) == 1:
            break
    start: list[Step] = [{"cmd": "pline", "closed": True, "vertices": [[x * unit, y * unit] for x, y in outline(tuple(sorted(plate)))]}]  # fmt: skip
    steps: list[Step] = []
    room = 6 * unit  # a part is at most 5 long, so two never touch
    order = rng.sample(range(count), count)
    lies_right = set(rng.sample(range(count), 4))  # keeps the work short; the prompt does not say so
    for spot, k in enumerate(order):
        quarters = 0 if k in lies_right else rng.randint(1, 3)
        lying = turned(shapes[k], quarters)
        ox, oy = wide * unit + 50 + (spot % 5) * room, (1 - spot // 5) * room - 40
        corners = [[ox + x * unit, oy + y * unit] for x, y in outline(lying)]
        start.append({"id": f"part{k}", "cmd": "pline", "closed": True, "vertices": corners})
        back = next(q for q in range(4) if turned(lying, q) == shapes[k])  # none for a part that looks the same turned
        if back:
            # About a point that keeps the part's lower-left corner in place, so it never swings over a neighbour.
            w, h = (max(c[a] for c in lying) + 1 for a in (0, 1))
            about = {1: (h / 2, h / 2), 2: (w / 2, h / 2), 3: (w / 2, w / 2)}[back]
            base = [ox + about[0] * unit, oy + about[1] * unit]
            steps.append({"cmd": "rotate", "handles": [f"@part{k}"], "base": base, "angle": (0, 90, 180, -90)[back]})
        px, py = min(x for x, _ in parts[k]), min(y for _, y in parts[k])
        delta = [px * unit - ox, py * unit - oy]
        steps.append({"cmd": "move", "handles": [f"@part{k}"], "delta": delta})
    prompt = (
        f"On the left is an offcut of steel plate. On the right are the {count} parts we want to cut from it, at full "
        "size. Arrange all the parts on the plate so that none of them overlap or stick out over its edge. They use up "
        "the whole plate, and there is only one arrangement that works. You may turn the parts, but not flip them over: "
        "the plate is painted on one side. Leave the outline of the plate where it is."
    )
    from .templates import around

    view = around(0, -40, wide * unit + 50 + 5 * room - unit, 2 * room - 60)
    return Task(f"nest-{i}", "nest", "long", prompt, view, steps, start=start, mode="controls", max_steps=140)


PUBLIC = {"nest": nest}

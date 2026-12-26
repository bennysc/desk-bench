"""A SolidCraft template where the hard part is planning in 3D: parts that stack into one block in one way only."""

from __future__ import annotations

from collections.abc import Iterable
from itertools import product
from random import Random

from .apps.solidcraft import Matrix, axis_angle, in_steps
from .task import Step, Task

Cell = tuple[int, int, int]
Shape = tuple[Cell, ...]
SIDES = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
# Every way a part can lie, with the angles that get it there, the simplest first. Two sets of angles can do the same.
ANGLES = sorted(product((0, 90, 180, 270), repeat=3), key=lambda a: (sum(map(bool, a)), a))
TURNS: dict[tuple[tuple[int, ...], ...], tuple[int, ...]] = {}
for _a in ANGLES:
    TURNS.setdefault(tuple(tuple(round(x) for x in row) for row in in_steps(_a)), _a)


def home(cells: Iterable[Cell]) -> Shape:
    """The same shape pushed into the corner at 0,0,0."""
    cells = list(cells)
    low = [min(c[i] for c in cells) for i in range(3)]
    return tuple(sorted((x - low[0], y - low[1], z - low[2]) for x, y, z in cells))


def turned(cells: Iterable[Cell], m: Matrix) -> Shape:
    return home(tuple(round(sum(row[i] * c[i] for i in range(3))) for row in m) for c in cells)  # type: ignore[misc]


def ways(cells: Shape) -> list[Shape]:
    """All the ways it can lie. Never mirrored."""
    return sorted({turned(cells, m) for m in TURNS})


def extent(cells: Shape) -> list[int]:
    return [max(c[i] for c in cells) + 1 for i in range(3)]


def solve(parts: list[Shape], free: frozenset[Cell], limit: int = 2) -> tuple[int, int]:
    """How many ways the parts fill the free cells, counted up to `limit`, and how many tries that took."""
    order = sorted(free)
    bit = {c: 1 << i for i, c in enumerate(order)}
    size = [max(c[i] for c in order) + 1 for i in range(3)]
    # For each part and each cell: the places where that cell is the first one the part covers.
    by: list[list[list[int]]] = [[[] for _ in order] for _ in parts]
    for k, part in enumerate(parts):
        for way in ways(part):
            room = [range(size[i] - extent(way)[i] + 1) for i in range(3)]
            for dx, dy, dz in product(*room):
                put = [(x + dx, y + dy, z + dz) for x, y, z in way]
                if free.issuperset(put):
                    mask = sum(bit[c] for c in put)
                    by[k][(mask & -mask).bit_length() - 1].append(mask)
    full, found, tries = (1 << len(order)) - 1, 0, 0

    def go(used: int, left: list[int]) -> bool:
        nonlocal found, tries
        tries += 1
        if used == full:
            found += 1
            return found >= limit
        first = (~used & -~used).bit_length() - 1
        return any(
            not mask & used and go(used | mask, [j for j in left if j != k]) for k in left for mask in by[k][first]
        )

    go(0, list(range(len(parts))))
    return found, tries


def split(rng: Random, block: list[Cell], low: int, high: int) -> list[Shape] | None:
    """Cut a block at random into connected parts of `low` to `high` cells, or None if scraps were left."""
    left, out = set(block), []

    def beside(c: Cell) -> list[Cell]:
        return [n for a, b, d in SIDES if (n := (c[0] + a, c[1] + b, c[2] + d)) in left]

    while left:
        part = [min(sorted(left), key=lambda c: (len(beside(c)), rng.random()))]
        left.discard(part[0])
        size = rng.randint(low, high)
        while len(part) < size and (more := [n for c in part for n in beside(c)]):
            part.append(rng.choice(more))
            left.discard(part[-1])
        if len(part) < low:
            return None
        out.append(tuple(sorted(part)))
    return out


def puzzle(rng: Random, block: tuple[int, int, int], loose: int, least: int) -> tuple[list[Shape], list[Shape]]:
    """Parts already in place and loose ones, all where they belong. The loose ones fit in one way, found only by trying
    at least `least` times."""
    cells: list[Cell] = [(x, y, z) for x in range(block[0]) for y in range(block[1]) for z in range(block[2])]
    while True:
        parts = split(rng, cells, 4, 5)
        # No two alike, and none that is a plain bar.
        if not parts or len(parts) <= loose or len({ways(home(p))[0] for p in parts}) < len(parts):
            continue
        if any(sum(n > 1 for n in extent(home(p))) < 2 for p in parts):
            continue
        rng.shuffle(parts)
        fixed, rest = parts[loose:], parts[:loose]
        found, tries = solve([home(p) for p in rest], frozenset(c for p in rest for c in p))
        if found == 1 and tries >= least:
            return fixed, rest


def body(name: str, cells: Iterable[Cell], unit: float, at: Iterable[float], color: str) -> list[Step]:
    """A solid made of cubes, as a plain body without a history. `at` is where cell 0,0,0 has its corner."""
    x0, y0, z0 = at
    left, done = sorted(cells), set[Cell]()
    steps: list[Step] = []
    while left:
        # The next bar must touch what is there. A block that touches nothing would become a body of its own.
        x, y, z = next(
            c for c in left if not done or any(tuple(p + q for p, q in zip(c, s, strict=True)) in done for s in SIDES)
        )
        while (x - 1, y, z) in left:
            x -= 1
        n = next(n for n in range(1, 99) if (x + n, y, z) not in left)
        bar = {(x + k, y, z) for k in range(n)}
        left = [c for c in left if c not in bar]
        done |= bar
        corner = [x0 + x * unit, y0 + y * unit, z0 + z * unit]
        how = {"operation": "join", "targets": [name]} if steps else {"operation": "new", "body_name": name}
        steps.append({"cmd": "solid.box", "corner": corner, "length": n * unit, "width": unit, "height": unit, **how})
    look = {"cmd": "appearance.assign", "bodies": [name], "color": color}
    return [*steps, {"cmd": "body.remove_history", "body": name}, look]


# Blocks of 4 x 4 x 3 with eight loose parts that fit in one way only. Hardly any random cut is like that, so these were
# searched for. The second number is how many tries a careful solver needs, one that always fills the cell with the fewest
# choices. With six loose parts it needs 100 to 200 tries, and then Sonnet solved every one.
FOUND = [(536179547, 3856), (476086365, 3648), (661420424, 2664), (676872845, 2554), (284864021, 2397),
         (789659652, 2349), (948380188, 2310), (773032206, 2022)]  # fmt: skip


def found(seed: int) -> tuple[list[Shape], list[Shape]]:
    rng = Random(seed)
    parts = split(rng, [(x, y, z) for x in range(4) for y in range(4) for z in range(3)], 4, 5)
    assert parts
    rng.shuffle(parts)
    return parts[8:], parts[:8]


COLORS = ["#d9822b", "#3b7dd8", "#4fa35a", "#b0509e", "#c9b037", "#4aa8a8", "#c0504d", "#7a6fd0"]


def stack(rng: Random, i: int) -> Task:
    """Finish a half-stacked load: turn and place the loose castings so that everything becomes one block."""
    unit, block, loose = 20.0, (4, 4, 3), 8
    if i <= len(FOUND):
        fixed, parts = found(FOUND[i - 1][0])
    else:  # for training there must be as many as anyone wants, so smaller ones that are quick to find
        block, loose = (4, 3, 3), 6
        fixed, parts = puzzle(rng, block, loose, 100)
    start: list[Step] = [
        {"cmd": "solid.box", "corner": [0, 0, -10], "length": block[0] * unit, "width": block[1] * unit, "height": 10, "operation": "new",
         "body_name": "Pallet"},
        {"cmd": "body.remove_history", "body": "Pallet"},
        {"cmd": "appearance.assign", "bodies": ["Pallet"], "color": "#b08a5b"},
    ]  # fmt: skip
    for k, cells in enumerate(fixed, 1):
        start += body(f"Stacked {k}", cells, unit, (0, 0, 0), "#9aa0a6")
    steps: list[Step] = []
    corners = []
    for k, cells in enumerate(parts):
        name, goal = f"Part {'ABCDEFGH'[k]}", home(cells)
        lies = rng.choice([w for w in ways(goal) if w != goal] or [goal])
        at = (160 + 120 * (k % 4), 140 - 120 * (k // 4), 0)
        start += body(name, lies, unit, at, COLORS[k])
        corners.append(f"{name} at {at[0]},{at[1]},{at[2]}")
        turns, angles = next((m, a) for m, a in TURNS.items() if turned(lies, m) == goal)
        low = [min(c[j] for c in cells) for j in range(3)]
        was = [at[j] + extent(lies)[j] * unit / 2 for j in range(3)]
        now = [(low[j] + extent(goal)[j] / 2) * unit for j in range(3)]
        step: Step = {
            "cmd": "solid.move",
            "bodies": [name],
            "translate": [b - a for a, b in zip(was, now, strict=True)],
        }
        if any(angles):
            axis, angle = axis_angle(turns)
            step |= {"axis": axis, "angle": angle, "origin": was}
        steps.append(step)
    a, b, c = (int(n * unit) for n in block)
    return Task(
        id=f"stack-{i}", template="stack", kind="long", app="solidcraft", mode="standard",
        prompt=(
            f"The load on the pallet is only partly stacked: the grey castings are already where they belong. Put the "
            f"other {loose}, Part {'ABCDEFGH'[0]} to Part {'ABCDEFGH'[loose - 1]}, on top of and between them, so that "
            f"the finished load is one solid block, {a} mm along X, {b} mm along Y and {c} mm high, flush with the "
            f"edges of the pallet. The pallet's top has its corner at 0,0,0 and runs towards plus X and plus Y. All "
            f"castings are made up of {unit:g} mm cubes. You may turn them any way you like, but they may not overlap, "
            f"and there is only one arrangement that works. Do not worry about the order in which they could be lifted "
            f"into place. The box around each loose casting now has its lowest corner here: {'; '.join(corners)}. "
            f"Leave the grey castings and the pallet as they are."
        ),
        view={"yaw": 0.6, "pitch": 0.75, "target": [310, 110, 20], "distance": 740},
        start=start, steps=steps, max_steps=150,
    )  # fmt: skip


PUBLIC = {"stack": stack}

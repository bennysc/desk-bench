"""A MaterialCraft template where the hard part is seeing in which order a picture was made."""

from __future__ import annotations

import base64
import io
from collections import Counter
from collections.abc import Callable
from random import Random

from PIL import Image

from .task import Step, Task

N = 8  # a tile has 8 x 8 fields, kept as the bits of one number, row by row from the top
FULL = (1 << N * N) - 1
Move = Callable[[int, int], tuple[int, int]]  # where a field of the result comes from
# Label, settings of the Transformation 2D node, and the same as a move of fields.
MOVES: list[tuple[str, list[float], list[float], Move]] = [
    ("Turn left", [0, 1, -1, 0], [0, 0], lambda x, y: (N - 1 - y, x)),
    ("Turn right", [0, -1, 1, 0], [0, 0], lambda x, y: (y, N - 1 - x)),
    ("Mirror", [-1, 0, 0, 1], [0, 0], lambda x, y: (N - 1 - x, y)),
    ("Flip", [1, 0, 0, -1], [0, 0], lambda x, y: (x, N - 1 - y)),
    ("Shift left", [1, 0, 0, 1], [0.25, 0], lambda x, y: ((x + 2) % N, y)),
    ("Shift up", [1, 0, 0, 1], [0, 0.375], lambda x, y: (x, (y + 3) % N)),
]
BLENDS = {"Add": 5, "Cut": 2, "Invert": 12}  # the Blend modes Max, Subtract and Difference
Tool = tuple[str, int]  # a label, with the stencil for a blend or which move it is


def tables(move: Move) -> tuple[list[list[int]], list[list[int]]]:
    """For each row of a tile and each pattern in it: where a move puts it, and where it came from."""
    there, back = [[0] * 256 for _ in range(N)], [[0] * 256 for _ in range(N)]
    for y in range(N):
        for x in range(N):
            a, b = move(x, y)
            for bits in range(256):
                there[b][bits] |= (bits >> a & 1) << (y * N + x)
                back[y][bits] |= (bits >> x & 1) << (b * N + a)
    return there, back


TABLES = [tables(move) for _, _, _, move in MOVES]


def moved(tile: int, k: int, back: bool = False) -> int:
    out = 0
    for row in TABLES[k][back]:
        out |= row[tile & 255]
        tile >>= 8
    return out


def use(tool: Tool, tile: int) -> int:
    kind, k = tool
    if kind == "Add":
        return tile | k
    if kind == "Cut":
        return tile & ~k
    return tile ^ k if kind == "Invert" else moved(tile, k)


def orders(source: int, tools: list[Tool], goal: int) -> int:
    """In how many orders the tools turn the source into the goal."""
    now = {(0, source): 1}
    for _ in tools:
        after: Counter[tuple[int, int]] = Counter()
        for (used, tile), ways in now.items():
            for k, tool in enumerate(tools):
                if not used >> k & 1:
                    after[used | 1 << k, use(tool, tile)] += ways
        now = dict(after)
    return now.get(((1 << len(tools)) - 1, goal), 0)


def tries(source: int, tools: list[Tool], goal: int, most: int = 200_000) -> int:
    """How many steps back a careful solver looks at. It takes the picture apart from the end, and drops a path as soon as
    something in the picture speaks against it."""
    seen = 0

    def back(left: list[Tool], tile: int, known: int) -> None:
        nonlocal seen
        seen += 1
        if seen > most:
            return
        for tool in left:
            kind, k = tool
            rest = [t for t in left if t != tool]
            if kind == "Add":
                if not known & k & ~tile:
                    back(rest, tile & ~k, known & ~k)
            elif kind == "Cut":
                if not known & k & tile:
                    back(rest, tile & ~k, known & ~k)
            elif kind == "Invert":
                back(rest, (tile ^ k) & known, known)
            else:
                back(rest, moved(tile, k, True), moved(known, k, True))

    back(tools, goal, FULL)
    return seen


def picture(tile: int, name: str) -> Step:
    image = Image.new("L", (256, 256))
    image.putdata([255 * (tile >> (y // 32 * N + x // 32) & 1) for y in range(256) for x in range(256)])
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    return {"cmd": "file.importBitmap", "name": name, "png": base64.b64encode(out.getvalue()).decode()}


def block(rng: Random, low: int, high: int) -> int:
    """A stencil: a rectangle of so many fields."""
    while True:
        w, h = rng.randint(1, 7), rng.randint(1, 7)
        if low <= w * h <= high:
            x0, y0 = rng.randint(0, N - w), rng.randint(0, N - h)
            return sum(1 << (y * N + x) for x in range(x0, x0 + w) for y in range(y0, y0 + h))


def puzzle(rng: Random, moves: int, blends: int, least: int) -> tuple[int, list[Tool], int]:
    while True:
        source = block(rng, 6, 14) | block(rng, 6, 14) | block(rng, 3, 8)
        tools: list[Tool] = [("move", k) for k in rng.sample(range(len(MOVES)), moves)]
        tools += [(rng.choice(sorted(BLENDS)), block(rng, 8, 18)) for _ in range(blends)]
        if len({kind for kind, _ in tools}) < 4 or len(set(tools)) < len(tools):
            continue
        rng.shuffle(tools)
        goal = source
        for tool in tools:
            goal = use(tool, goal)
        if not 20 <= goal.bit_count() <= 44 or tries(source, tools, goal) < least:
            continue
        if orders(source, tools, goal) == 1:
            return source, tools, goal


def relink(rng: Random, i: int) -> Task:
    """Ability: see in a picture which step came last, take it back in the mind, and so on until the whole order is found."""
    source, tools, goal = puzzle(rng, 4, 4, 2500)
    start: list[Step] = [picture(source, "Shape"), picture(goal, "Reference")]
    notes: list[Step] = []
    count = 0

    def add(kind: str, label: str, at: tuple[float, float], **params: object) -> int:
        nonlocal count
        count += 1
        start.append({"cmd": "graph.node.add", "def": kind, "at": list(at), "params": params})
        # The file format does not keep names of nodes, so a comment says what each one is. Comments and nodes are
        # numbered together, so they come last.
        notes.append({"cmd": "graph.comment.add", "text": label, "at": [at[0], at[1] + 118]})
        return count

    first = add("bitmap", "Shape", (0, 0), resource="Shape", color_mode=False)
    add("bitmap", "Reference", (1600, 380), resource="Reference", color_mode=False)
    ids: dict[Tool, int] = {}
    places = [(320 * (k % 4 + 1), 380 * (k // 4)) for k in range(len(tools))]
    for tool, (x, y) in zip(rng.sample(tools, len(tools)), places, strict=True):
        kind, k = tool
        if kind == "move":
            label, matrix, offset, _ = MOVES[k]
            ids[tool] = add("transformation", label, (x, y), matrix=matrix, offset=offset, filtering=1)
        else:
            name = f"Stencil {len([s for s in start if s['cmd'] == 'file.importBitmap']) - 1}"
            start.append(picture(k, name))
            stencil = add("bitmap", name, (x - 60, y - 140), resource=name, color_mode=False)
            ids[tool] = add("blend", kind, (x, y), mode=BLENDS[kind])
            start.append({"cmd": "graph.connect", "from": stencil, "to": ids[tool], "toPort": "foreground"})
    last = add("output", "Tile", (1600, 60), identifier="tile")
    chain = [first, *(ids[t] for t in tools), last]
    steps: list[Step] = []
    for a, b, tool in zip(chain, chain[1:], [*tools, ("end", 0)], strict=False):
        steps.append(
            {"cmd": "graph.connect", "from": a, "to": b, "toPort": "background" if tool[0] in BLENDS else "input"}
        )
    return Task(
        id=f"relink-{i}", template="relink", kind="long", app="materialcraft", mode="standard", tolerance=1,
        prompt=(
            "This graph makes a black and white tile, but the wires of its main path got lost. All nodes and their "
            "settings are still right, and the stencils are still connected to their nodes. The picture Reference shows "
            "how the tile used to come out. The path was one single chain from Shape through all eight nodes in between, "
            "each used once, to the output Tile. Find out in which order they were, and connect them so that the output "
            "looks exactly like the reference. Add puts the white of its stencil on the tile, Cut makes the tile black "
            "there, and Invert swaps black and white there. Turn left and Turn right are quarter turns, Mirror swaps left "
            "and right, Flip swaps top and bottom, Shift left moves the tile by a quarter of its width and Shift up by "
            "three eighths of its height, and what leaves on one side comes back on the other. The reference is only there to compare with. We remove it "
            "before we use the graph."
        ),
        view="", start=[*start, *notes], steps=steps, max_steps=100,
    )  # fmt: skip


PUBLIC = {"relink": relink}

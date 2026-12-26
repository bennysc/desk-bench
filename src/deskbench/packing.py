"""A MaterialCraft template where the hard part is fitting shapes together, and then saying it in numbers that work the other
way round from how the picture moves."""

from __future__ import annotations

import base64
import colorsys
import io
from collections import Counter
from random import Random

from PIL import Image

from .nesting import Cell, Shape, home, kind, split, turned
from .nesting import fits as ways
from .task import Step, Task

N, SIZE = 8, 256  # fields along each side of the atlas, and its pixels
# The matrix that turns a picture by so many quarters to the left, and where a field of the result comes from.
TURNS: list[tuple[int, int, int, int]] = [(1, 0, 0, 1), (0, 1, -1, 0), (-1, 0, 0, -1), (0, -1, 1, 0)]
Color = tuple[int, int, int]


def picture(colors: dict[Cell, Color], name: str) -> Step:
    image = Image.new("RGB", (SIZE, SIZE))
    n = SIZE // N
    for (x, y), c in colors.items():
        image.paste(c, (x * n, y * n, (x + 1) * n, (y + 1) * n))
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    return {"cmd": "file.importBitmap", "name": name, "png": base64.b64encode(out.getvalue()).decode()}


def setting(lying: Shape, goal: frozenset[Cell]) -> tuple[int, tuple[int, int]]:
    """The turn and the shift (in fields of the source picture) with which the Transformation puts a decal in its place. The
    fewest numbers to type come first."""
    source = set(lying)
    found = []
    for q, (a, b, c, d) in enumerate(TURNS):
        for sx in range(-N + 1, N):
            for sy in range(-N + 1, N):
                # A field of the result shows the source at matrix x (place from the middle) + shift, and it wraps around.
                def comes_from(x: int, y: int) -> Cell:
                    u, v = 2 * x + 1 - N, 2 * y + 1 - N
                    return ((a * u + c * v + N - 1) // 2 + sx) % N, ((b * u + d * v + N - 1) // 2 + sy) % N  # noqa: B023

                if all((comes_from(x, y) in source) == ((x, y) in goal) for x in range(N) for y in range(N)):
                    typed = sum(v != w for v, w in zip(TURNS[q], TURNS[0], strict=True)) + bool(sx) + bool(sy)
                    found.append((typed, abs(sx) + abs(sy), q, (sx, sy)))
    _, _, q, shift = min(found)
    return q, shift


def atlas(rng: Random, i: int) -> Task:
    """Ability: plan how irregular shapes fit together, then work out turns and shifts for a node that moves the picture
    against the sign of its numbers, along axes that turn with it."""
    count = 8
    while True:
        # One column and one row are full, so nothing can reach across the edge of the tile.
        plate = {(x, y) for x in range(1, N) for y in range(1, N)}
        for corner in rng.sample([(1, 1), (7, 1), (1, 7), (7, 7)], 3):
            w, h = rng.choice([(1, 1), (2, 1), (1, 2), (2, 2)])
            plate -= {(x, y) for x, y in plate if abs(x - corner[0]) < w and abs(y - corner[1]) < h}
        free = frozenset(plate)
        sizes = [len(free) // count + (k < len(free) % count) for k in range(count)]
        parts = split(rng, free, rng.sample(sizes, count))
        if not parts:
            continue
        kinds = [kind(home(list(p))) for p in parts]
        plain = any(len({x for x, _ in s}) == 1 or len({y for _, y in s}) == 1 for s in kinds)
        if not plain and len(set(kinds)) == count and ways(free, Counter(kinds)) == 1:
            break
    full = {(x, y): (70, 70, 74) for x in range(N) for y in range(N) if (x, y) not in free}
    start: list[Step] = [picture(full, "Locked")]
    nodes: list[Step] = []
    wires: list[Step] = []
    notes: list[Step] = []

    def add(what: str, label: str, at: tuple[float, float], **params: object) -> int:
        nodes.append({"cmd": "graph.node.add", "def": what, "at": list(at), "params": params})
        if label:
            notes.append({"cmd": "graph.comment.add", "text": label, "at": [at[0], at[1] + 118]})
        return len(nodes)

    def wire(a: int, b: int, port: str) -> None:
        wires.append({"cmd": "graph.connect", "from": a, "to": b, "toPort": port})

    last = add("bitmap", "Locked", (0, 360), resource="Locked", color_mode=True)
    steps: list[Step] = []
    order = rng.sample(range(count), count)
    lies_right = set(rng.sample(range(count), 3))  # keeps the work short; the prompt does not say so
    for spot, k in enumerate(order):
        shape = home(list(parts[k]))
        lying = shape if k in lies_right else turned(shape, rng.randint(1, 3))
        w, h = (max(c[a] for c in lying) + 1 for a in (0, 1))
        lying = tuple(sorted((x + (N - w) // 2, y + (N - h) // 2) for x, y in lying))
        name = f"Decal {spot + 1}"
        color = colorsys.hsv_to_rgb(spot / count, 0.55 + 0.35 * (spot % 2), 1)
        start.append(picture(dict.fromkeys(lying, (round(color[0] * 255), round(color[1] * 255), round(color[2] * 255))), name))  # fmt: skip
        x = 170 * (spot + 1)
        bitmap = add("bitmap", name, (x, 0), resource=name, color_mode=True)
        place = add("transformation", f"Place {spot + 1}", (x, 180), filtering=1)
        blend = add("blend", "", (x, 360), mode=5)
        wire(bitmap, place, "input")
        wire(place, blend, "foreground")
        wire(last, blend, "background")
        last = blend
        q, (sx, sy) = setting(lying, frozenset(parts[k]))
        if q:
            steps.append({"cmd": "graph.node.param", "id": place, "param": "matrix", "value": list(TURNS[q])})
        if sx or sy:
            steps.append({"cmd": "graph.node.param", "id": place, "param": "offset", "value": [sx / N, sy / N]})
    wire(last, add("output", "Atlas", (170 * (count + 1), 360), identifier="atlas"), "input")
    return Task(
        id=f"atlas-{i}", template="atlas", kind="long", app="materialcraft", mode="standard", tolerance=1,
        prompt=(
            f"This graph builds a texture atlas. The gray area of the atlas is locked, and the {count} decals still have to "
            "go into the black area. They lie in the middle of their own pictures now, one on top of the other. Arrange "
            "all of them in the black area at their present size, without overlapping each other or the gray area. They "
            "fill it completely, and there is only one arrangement that works. A decal may be turned by quarter turns, "
            "but not mirrored, because there will be text on them. Every decal has its own Transformation 2D node, and "
            "its settings are all you need to change."
        ),
        view="", start=[*start, *nodes, *wires, *notes], steps=steps, max_steps=170,
    )  # fmt: skip


PUBLIC = {"atlas": atlas}

"""Where a task happens: the screen, the scaling, and where the app's window sits on it.

None of it changes the task. The oracle takes the test in the very same place, so an unfair one is thrown away.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from random import Random
from typing import Any

SMALLEST = (1280, 720)  # the app in points; below this some tools are no longer on screen
TITLE = 30  # room for the window's title bar
SCREENS = [(1366, 768), (1440, 900), (1600, 900), (1680, 1050), (1920, 1080), (1920, 1200)]
BACKDROPS = ["#1d2b3a", "#2f4f4f", "#3b3b3b", "#5a4a6a", "#6b7f8f", "#c9c4b8"]


@dataclass(frozen=True)
class World:
    screen: tuple[int, int] = (1920, 1080)
    scale: float = 1.0
    window: list[int] | None = None  # x, y, width, height in screen pixels. None fills the screen, with no title bar
    backdrop: str = ""

    @classmethod
    def of(cls, d: dict[str, Any]) -> World:
        return cls(**{**d, "screen": tuple(d["screen"])}) if d else cls()

    def to_json(self) -> dict[str, Any]:
        return {**asdict(self), "screen": list(self.screen)}


def random_world(rng: Random) -> World:
    screen = rng.choice(SCREENS)
    fits = [s for s in (1.0, 1.0, 1.25, 1.5) if screen[0] >= SMALLEST[0] * s and screen[1] >= SMALLEST[1] * s]
    scale = rng.choice(fits)
    least = [round(n * scale) for n in SMALLEST]
    if rng.random() < 0.3 or screen[1] - TITLE < least[1]:
        return World(screen, scale)
    w, h = rng.randint(least[0], screen[0]), rng.randint(least[1], screen[1] - TITLE)
    window = [rng.randint(0, screen[0] - w), rng.randint(TITLE, screen[1] - h), w, h]
    return World(screen, scale, window, rng.choice(BACKDROPS))

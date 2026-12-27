"""Finds the menus, lists and small dialogs that open and close again in a run, so that a film can show them for longer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from scipy import ndimage  # type: ignore[import-untyped]

CELL = 4  # screenshots are compared at a quarter of their size
LEAST, MOST = (130, 80), (0.7, 0.96)  # smaller things are tooltips, larger ones are another view or a whole window
SOON = 10  # closed again after at most this many screenshots, or it is part of the program's window
Box = tuple[int, int, int, int]


def _small(path: Path) -> np.ndarray[Any, Any]:
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB").reduce(CELL), dtype=np.int16)


def _changed(a: np.ndarray[Any, Any], b: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
    out: np.ndarray[Any, Any] = np.abs(a - b).max(axis=2) > 7
    return out


def _boxes(mask: np.ndarray[Any, Any]) -> list[tuple[slice, slice]]:
    """The parts of the screen where something with straight edges has appeared."""
    h, w = mask.shape
    labels, _ = ndimage.label(ndimage.binary_dilation(mask, iterations=2))
    out = []
    for n, (ys, xs) in enumerate(ndimage.find_objects(labels), 1):
        own = mask[ys, xs] & (labels[ys, xs] == n)
        rows, cols = np.flatnonzero(own.any(axis=1)), np.flatnonzero(own.any(axis=0))
        ys = slice(ys.start + rows[0], ys.start + rows[-1] + 1)
        xs = slice(xs.start + cols[0], xs.start + cols[-1] + 1)
        high, wide = ys.stop - ys.start, xs.stop - xs.start
        if wide * CELL < LEAST[0] or high * CELL < LEAST[1] or wide > MOST[0] * w or high > MOST[1] * h:
            continue
        own = mask[ys, xs]
        edges = [own[:2].any(axis=0), own[-2:].any(axis=0), own[:, :2].any(axis=1), own[:, -2:].any(axis=1)]
        # Either all of it changed, or its frame did: a white menu over a white page.
        if own.mean() > 0.6 or sum(e.mean() > 0.75 for e in edges) >= 3:
            out.append((ys, xs))
    return out


def _has_text(path: Path, box: Box) -> bool:
    """Rows of letters: many places in one line of pixels where light and dark change."""
    with Image.open(path) as im:
        grey = np.asarray(im.convert("L").crop(box), dtype=np.int16)
    changes = (np.abs(np.diff(grey, axis=1)) > 40).sum(axis=1)
    return bool((changes >= 12).mean() > 0.2)


def popups(run: Path, shots: list[int]) -> dict[int, Box]:
    """For each screenshot in which one is open: where it is, in the pixels of the screenshot."""
    kept = run / "popups.json"
    if kept.exists():
        return {int(k): tuple(v) for k, v in json.loads(kept.read_text(encoding="utf-8")).items()}
    app = json.loads((run / "meta.json").read_text(encoding="utf-8")).get("app", "cadcraft")
    seen = [_small(run / "shots" / f"{n:03}.png") for n in shots]
    out: dict[int, Box] = {}
    base = seen[0]
    for i, now in enumerate(seen):
        found = []
        mask = _changed(base, now)
        boxes = _boxes(mask)
        rest = mask.copy()
        for ys, xs in boxes:
            rest[ys, xs] = False
        for ys, xs in boxes if rest.mean() < 0.04 else []:  # if much else changed, somebody moved the view
            if app in ("cadcraft", "qcad") and ys.stop > 0.9 * now.shape[0] and ys.start > 0.4 * now.shape[0]:
                continue  # the command line grows and shrinks all the time
            later = seen[i + 1 : i + 1 + SOON]
            if any(_changed(base[ys, xs], s[ys, xs]).mean() < 0.12 for s in later):
                found.append((ys, xs))
        if found:
            y0, y1 = min(y.start for y, _ in found), max(y.stop for y, _ in found)
            x0, x1 = min(x.start for _, x in found), max(x.stop for _, x in found)
            box = (int(x0) * CELL, int(y0) * CELL, int(x1) * CELL, int(y1) * CELL)
            if _has_text(run / "shots" / f"{shots[i]:03}.png", box):
                out[shots[i]] = box
                continue
        base = now
    kept.write_text(json.dumps(out), encoding="utf-8")
    return out


def enlarged(shot: Image.Image, box: Box, room: Box, scale: float) -> tuple[Image.Image, Box, float]:
    """What is open, as large as it was on the screen if it fits into `room`, close to where it is in the small picture.

    `shot` is the full screenshot and `scale` how much smaller it is shown. Returns the picture, its place and its scale.
    """
    x0, y0, x1, y1 = box
    left, top, right, bottom = room
    k = max(scale, min(1.0, 0.72 * (right - left) / (x1 - x0), 0.94 * (bottom - top) / (y1 - y0)))
    w, h = round((x1 - x0) * k), round((y1 - y0) * k)
    x = min(max(round(left + (x0 + x1) / 2 * scale - w / 2), left), right - w)
    y = min(max(round(top + (y0 + y1) / 2 * scale - h / 2), top), bottom - h)
    return shot.crop(box).resize((w, h), Image.Resampling.LANCZOS), (x, y, x + w, y + h), k


def opened(found: dict[int, Box], shots: list[int]) -> set[int]:
    """The screenshots in which something new is open: a menu, or the next one that it leads to."""
    out: set[int] = set()
    last: Box | None = None
    for n in shots:
        box = found.get(n)
        if box and (not last or max(abs(a - b) for a, b in zip(box, last, strict=True)) > 24):
            out.add(n)
        last = box
    return out

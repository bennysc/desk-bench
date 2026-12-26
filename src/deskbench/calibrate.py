"""Ask each model to click labelled buttons, then work out which coordinate system it answers in.

No app involved: the picture is synthetic, so a miss here is about pointing, not CAD skill.
"""

from __future__ import annotations

import io
import json
import random
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from .actions import TOOLS
from .models import Model, ProviderError, chat
from .runner import image_part

W, H = 1920, 1080
CLICK = [t for t in TOOLS if t["function"]["name"] == "click"]


def picture(seed: int) -> tuple[bytes, dict[str, tuple[int, int]]]:
    rng = random.Random(seed)
    im = Image.new("RGB", (W, H), "#2b2d31")
    d = ImageDraw.Draw(im)
    font = ImageFont.load_default(20)
    cells = [(c, r) for c in range(8) for r in range(6)]
    spots: dict[str, tuple[int, int]] = {}
    for label, (c, r) in zip(rng.sample("ABCDEFGHJKLMNPQRSTUVWXYZ", 14), rng.sample(cells, 14), strict=True):
        x, y = c * 240 + rng.randint(40, 200), r * 180 + rng.randint(40, 140)
        d.rounded_rectangle((x - 20, y - 20, x + 20, y + 20), 6, fill="#4a4d55", outline="#8a8f99")
        d.text((x, y), label, font=font, fill="white", anchor="mm")
        spots[label] = (x, y)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue(), spots


def ask(model: Model, seed: int, hint: str) -> dict[str, Any]:
    png, spots = picture(seed)
    label = sorted(spots)[seed % len(spots)]
    text = f"Click the centre of the button labelled {label}. {hint}"
    row: dict[str, Any] = {"model": model.short, "seed": seed, "target": spots[label]}
    try:
        data = chat(
            model,
            [{"role": "user", "content": [{"type": "text", "text": text}, image_part(png)]}],
            CLICK,
            max_tokens=4000,
        )
        row["cost"] = (data.get("usage") or {}).get("cost") or 0
        a = json.loads(data["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"])
        row["raw"] = (float(a["x"]), float(a["y"]))
    except (ProviderError, KeyError, TypeError, ValueError, IndexError) as ex:
        row["error"] = repr(ex)[:300]
    return row


HINTS = {
    "pixels": f"Positions are whole pixels in the {W} x {H} screenshot. The top-left corner is 0,0.",
    "norm1000": "Positions are scaled to 0-1000 in both directions, whatever the screenshot size. The top-left corner is 0,0.",
}


def calibrate(models: list[Model], n: int = 6) -> dict[str, Any]:
    """For each prompt wording, the median and worst miss in screen pixels, and hits on a 40 px button."""
    jobs = [(m, s, h) for m in models for h in HINTS for s in range(n)]
    with ThreadPoolExecutor(18) as pool:
        rows = list(pool.map(lambda j: {**ask(j[0], j[1], HINTS[j[2]]), "hint": j[2]}, jobs))
    out: dict[str, Any] = {}
    for m in models:
        out[m.short] = {}
        for h in HINTS:
            mine = [r for r in rows if r["model"] == m.short and r["hint"] == h]
            got = [r for r in mine if "raw" in r]
            summary: dict[str, Any] = {"answers": len(got), "cost": round(sum(r.get("cost", 0) for r in mine), 5)}
            for space, (sx, sy) in {"pixels": (1.0, 1.0), "norm1000": (W / 1000, H / 1000)}.items():
                miss = [
                    max(abs(r["raw"][0] * sx - r["target"][0]), abs(r["raw"][1] * sy - r["target"][1])) for r in got
                ]
                if miss:
                    summary[f"read_as_{space}"] = {
                        "median_px": round(median(miss), 1),
                        "worst_px": round(max(miss), 1),
                        "hits": sum(x <= 20 for x in miss),
                    }
            errors = [r["error"] for r in mine if "error" in r]
            if errors:
                summary["errors"] = errors[:2]
            out[m.short][h] = summary
    return out

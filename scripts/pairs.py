"""Which runs stand next to each other in the films of docs/versus: the oracle and two models, chosen by one rule for every task.

uv run --with imageio-ffmpeg --with numpy --with scipy python scripts/pairs.py [TASK...]

One run passes: Opus, or else Sonnet, with the middle number of steps among its passes. The other does not: the one that got
furthest, whichever of the models it is by. Where every model passes, the second is a pass as well. docs/versus/pairs.json says
which runs were taken and how they ended.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from gallery import MODELS, TAKES

HERE = Path(__file__).parent.parent
SHOWN = ("cc-opus", "cc-sonnet", "agy-helium", "agy-neon", "deepseek-flash")


def pick(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = [r for r in rows if r["model"] in SHOWN and r["scored"] and r["steps"] > 0]
    good = next(p for m in SHOWN if (p := [r for r in rows if r["model"] == m and r["outcome"] == "pass"]))
    good.sort(key=lambda r: (r["steps"], str(r["folder"])))
    best = good[len(good) // 2]
    others = [r for r in rows if r["model"] != best["model"]]
    lost = [r for r in others if r["outcome"] != "pass"]
    return [best, max(lost or others, key=lambda r: (r["progress"], r["steps"], str(r["folder"])))]


def main() -> None:
    from export_trials import counted

    known = counted("v0.1", [str(p) for p in HERE.parent.glob("desk-bench-*") if (p / "runs" / "tries.jsonl").exists()])
    out = HERE / "docs" / "versus"
    out.mkdir(exist_ok=True)
    note = out / "pairs.json"
    said = json.loads(note.read_text(encoding="utf-8")) if note.exists() else {}
    jobs = []
    for name in sys.argv[1:] or TAKES:
        oracle = max((HERE / "runs" / "film").glob(f"{name}-1_oracle_*"))
        two = pick([r for r in known if r["task"] == f"{name}-1"])
        said[name] = [{"model": MODELS[r["model"]], "outcome": r["outcome"], "run": r["folder"].name} for r in two]
        command = [
            sys.executable,
            str(HERE / "scripts" / "side_by_side.py"),
            str(out / f"{name}.mp4"),
            f"Oracle={oracle}",
        ]
        jobs.append(command + [f"{MODELS[r['model']]}={r['folder']}" for r in two])
        print(name, *(f"{r['model']} {r['outcome']} after {r['steps']} steps" for r in two), sep=", ", flush=True)
    for i in range(0, len(jobs), 4):
        if any(p.wait() for p in [subprocess.Popen(j) for j in jobs[i : i + 4]]):
            raise SystemExit("a film failed")
    note.write_text(json.dumps(said, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

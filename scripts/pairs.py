"""Which runs stand next to each other in the films of docs/versus: the oracle, a model that solves the task, one that fails.

uv run --with imageio-ffmpeg --with numpy --with scipy python scripts/pairs.py [TASK...]
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent.parent
PAIRS = {
    "nest": ("Opus 5.6", "nest-1_cc-opus_20261226-222220-5468e0", "DeepSeek Flash", 108),
    "backplane": ("Opus 5.6", "backplane-1_cc-opus_20261226-220629-55b836", "DeepSeek Flash", 60),
    "stack": ("Opus 5.6", "stack-1_cc-opus_20261226-223419-bd8592", "Sonnet 5.6", 42),
    "atlas": ("Opus 5.6", "atlas-1_cc-opus_20261226-220629-a1900d", "DeepSeek Flash", 170),
    "mitred": ("Opus 5.6", "mitred-1_cc-opus_20261226-221928-a2833b", "DeepSeek Flash", 53),
    "estate": ("Opus 5.6", "estate-1_cc-opus_20261226-221050-9ea4ec", "DeepSeek Flash", 99),
    "index": ("Sonnet 5.6", 63, "DeepSeek Flash", 106),
    "relink": ("Sonnet 5.6", 18, "DeepSeek Flash", 100),
}
MODELS = {"Opus 5.6": "cc-opus", "Sonnet 5.6": "cc-sonnet", "DeepSeek Flash": "deepseek-flash"}


def main() -> None:
    from export_trials import counted

    known = counted("v0.1", [str(HERE.parent / n) for n in ("desk-bench-neon", "desk-bench-trials")])
    out = HERE / "docs" / "versus"
    out.mkdir(exist_ok=True)
    jobs = []
    for name in sys.argv[1:] or PAIRS:
        best, good, worst, bad = PAIRS[name]
        ours = max((HERE / "runs" / "film").glob(f"{name}-1_oracle_*"))
        found = []
        for model, which, right in ((best, good, True), (worst, bad, False)):
            if isinstance(which, str):  # a run of a batch that was still going
                found.append(max(HERE.parent.glob(f"desk-bench*/runs/try-*/{which}")))
                continue
            rows = [
                r for r in known if r["task"] == f"{name}-1" and r["model"] == MODELS[model] and r["steps"] == which
            ]
            found.append(next(r["folder"] for r in rows if (r["outcome"] == "solved") == right))
        command = [sys.executable, str(HERE / "scripts" / "side_by_side.py"), str(out / f"{name}.mp4")]
        jobs.append(command + [f"Oracle={ours}", f"{best}={found[0]}", f"{worst}={found[1]}"])
    for i in range(0, len(jobs), 4):
        if any(p.wait() for p in [subprocess.Popen(j) for j in jobs[i : i + 4]]):
            raise SystemExit("a film failed")


if __name__ == "__main__":
    main()

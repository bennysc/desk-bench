"""Where the time of model runs goes, per model and per app: waiting for the model, the app, or our own harness."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from deskbench.task import public_tasks

apps = {t.id: t.app for t in public_tasks()}
since = sys.argv[1] if len(sys.argv) > 1 else ""
sums: dict[str, list[float]] = defaultdict(lambda: [0.0] * 5)
for path in Path("runs").glob("try-*/*/result.json"):
    r = json.loads(path.read_text(encoding="utf-8"))
    if path.parent.parent.name[4:] < since or not r.get("valid") or r["task"] not in apps:
        continue
    for key in (r["short"], f"{r['short']} in {apps[r['task']]}"):
        for k, v in enumerate((1, r["seconds"], r["model_seconds"], r["app_seconds"], r["steps"])):
            sums[key][k] += v
for key, (n, total, model, app, steps) in sorted(sums.items()):
    other = 100 * (total - model - app) / total
    print(
        f"{key:32} {n:4.0f} runs, {total / n:5.0f} s each: model {100 * model / total:3.0f}%, app {100 * app / total:3.0f}% "
        f"({app / max(steps, 1):.2f} s an action), other {other:3.0f}%"
    )

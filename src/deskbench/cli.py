from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .models import MODELS
from .replay import write_replay
from .runner import Limits, run_plate


def main() -> None:
    p = argparse.ArgumentParser(prog="deskbench")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("plate", help="run the plate task")
    r.add_argument("models", nargs="+", choices=sorted(MODELS))
    r.add_argument("--repeat", type=int, default=1)
    r.add_argument("--parallel", type=int, default=5)
    r.add_argument("--steps", type=int, default=100)
    r.add_argument("--cost", type=float, default=1.0, help="stop a run at this many dollars")
    r.add_argument("--out", type=Path)
    c = sub.add_parser("calibrate", help="find each model's coordinate system")
    c.add_argument("models", nargs="*", default=sorted(MODELS))
    c.add_argument("-n", type=int, default=6)
    v = sub.add_parser("replay", help="build the replay page for finished runs")
    v.add_argument("runs", nargs="+", type=Path)
    a = p.parse_args()
    if a.cmd == "calibrate":
        from .calibrate import calibrate

        print(json.dumps(calibrate([MODELS[m] for m in a.models], a.n), indent=1))
    elif a.cmd == "replay":
        for path in a.runs:
            print(write_replay(path))
    else:
        jobs = [MODELS[m] for _ in range(a.repeat) for m in a.models]
        with ThreadPoolExecutor(a.parallel) as pool:
            for res in pool.map(lambda m: run_plate(m, a.out, Limits(steps=a.steps, cost_usd=a.cost)), jobs):
                g = res.get("grade") or {}
                print(f"{res['short']:15} {res['end']:14} right={g.get('passed')} typed_commands={len(res.get('typed_commands', []))} facts={g.get('facts')} extra={g.get('unexpected')} "
                      f"steps={res['steps']} bad={res['bad_actions']} late={res['late']} ${res['cost']:.4f} {res['seconds']}s {res['run']} {res.get('error', '')[:200]}", flush=True)  # fmt: skip


if __name__ == "__main__":
    main()

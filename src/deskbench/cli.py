from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, cast

from .env import APPS, Setup, setup_of, typed
from .models import MODELS
from .replay import write_replay
from .runner import Limits, run_task
from .task import freeze, public_tasks
from .templates import PUBLIC


def main() -> None:
    p = argparse.ArgumentParser(prog="deskbench")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="make the public tasks again and check them; only tasks that pass are written")
    b.add_argument("--seed", type=int, default=1)
    b.add_argument("--each", type=int, default=2, help="tasks per template")
    b.add_argument("--parallel", type=int, default=8)
    b.add_argument("--only", nargs="+", help="template names")
    b.add_argument("--quick", action="store_true", help="drafts: seconds, but nothing is proven in the real app")
    k = sub.add_parser("recipes", help="check every command-to-mouse recipe against its command")
    k.add_argument("--app", choices=sorted(APPS), default="cadcraft")
    k.add_argument("--commands", choices=["on", "off"], default="off", help="command names can be typed")
    k.add_argument(
        "--positions", choices=["on", "off"], default="on", help="numbers can be typed; off has its own table"
    )
    k.add_argument("--rounds", type=int, default=2)
    k.add_argument("--parallel", type=int, default=10)
    r = sub.add_parser("run", help="run models on tasks")
    r.add_argument("models", nargs="+", choices=sorted(MODELS))
    r.add_argument("--tasks", nargs="+", help="task ids, template names or a version like v0.1 (default: all)")
    r.add_argument("--repeat", type=int, default=1)
    r.add_argument("--parallel", type=int, default=5)
    r.add_argument("--steps", type=int, default=0, help="turns allowed; 0 is what the task says")
    r.add_argument("--cost", type=float, default=Limits.cost_usd, help="stop a run at this many dollars")
    r.add_argument("--out", type=Path)
    r.add_argument(
        "--commands", choices=["on", "off"], default="off", help="typed commands, for tasks that leave it open"
    )
    g = sub.add_parser("generate", help="many checked variations of templates, for training")
    g.add_argument("templates", nargs="+", choices=[*PUBLIC, "all"])
    g.add_argument("--count", type=int, default=10, help="per template")
    g.add_argument("--seed", type=int, required=True)
    g.add_argument("--requests", type=int, default=2, help="add up to this many new requests to a task")
    g.add_argument(
        "--commands", choices=["on", "off", "both"], default="both", help="typed commands, for tasks that leave it open"
    )
    g.add_argument("--exams", default="all", help="how many the oracle must sit in the real app: all, none or a number")
    g.add_argument("--still", action="store_true", help="keep the place, the view and the screen as in the benchmark")
    g.add_argument("--parallel", type=int, default=8)
    g.add_argument("--out", type=Path, required=True)
    t = sub.add_parser("try", help="cheap trial of draft tasks, with a report on what to improve")
    t.add_argument("tasks", nargs="+", help="task ids or template names")
    t.add_argument(
        "--with", dest="testers", nargs="+", help="testers (default: the command-line agents installed here)"
    )
    t.add_argument(
        "--commands", choices=["on", "off"], default="off", help="typed commands, for tasks that leave it open"
    )
    t.add_argument("--repeat", type=int, default=1)
    t.add_argument("--parallel", type=int, default=4)
    t.add_argument("--steps", type=int, default=0, help="turns allowed; 0 is what the task says")
    s = sub.add_parser("tasks", help="list the tasks, with what can be typed in each")
    s.add_argument("tasks", nargs="*", help="task ids, template names or a version like v0.1 (default: all)")
    z = sub.add_parser("freeze", help="write down which tasks a new version of the benchmark has")
    z.add_argument("version")
    z.add_argument("tasks", nargs="+", help="task ids or template names")
    c = sub.add_parser("calibrate", help="find each model's coordinate system")
    c.add_argument("models", nargs="*", default=sorted(MODELS))
    c.add_argument("-n", type=int, default=6)
    v = sub.add_parser("replay", help="build the replay page for finished runs")
    v.add_argument("runs", nargs="+", type=Path)
    a = p.parse_args()
    if a.cmd == "calibrate":
        from .calibrate import calibrate

        print(json.dumps(calibrate([MODELS[m] for m in a.models], a.n), indent=1))
    elif a.cmd == "build":
        from .build import build

        raise SystemExit(build(a.seed, a.each, a.parallel, a.only, a.quick))
    elif a.cmd == "recipes":
        from .recipes import check_all

        raise SystemExit(check_all(a.rounds, a.parallel, setup_of(a.commands == "on", a.positions == "on"), app=a.app))
    elif a.cmd == "generate":
        from .generate import generate

        chosen = list(PUBLIC) if "all" in a.templates else a.templates
        generate(chosen, a.count, a.seed, a.requests, a.commands, a.exams, a.parallel, a.still, a.out)
    elif a.cmd == "try":
        from .tries import trial

        print(trial(a.tasks, a.testers, setup_of(a.commands == "on", True), a.repeat, a.parallel, a.steps))
    elif a.cmd == "tasks":
        print(f"{'task':16} {'app':14} {'commands':9} {'scripts':8} positions")
        for x in public_tasks(a.tasks):
            can = typed(x.app, cast(Setup, x.mode or "controls"))
            note = "" if x.mode else "   commands and scripts can also be on"
            print(f"{x.id:16} {x.app:14} {can['commands']:9} {can['scripts']:8} {can['positions']}{note}")
    elif a.cmd == "freeze":
        print(freeze(a.version, [t.id for t in public_tasks(a.tasks)]))
    elif a.cmd == "replay":
        for path in a.runs:
            print(write_replay(path))
    else:
        jobs = [(t, MODELS[m]) for _ in range(a.repeat) for t in public_tasks(a.tasks) for m in a.models]
        failed = 0
        with ThreadPoolExecutor(a.parallel) as pool:
            futures = {
                pool.submit(
                    run_task, t, m, setup_of(a.commands == "on", True), a.out, Limits(steps=a.steps, cost_usd=a.cost)
                ): (t, m)
                for t, m in jobs
            }
            for f in as_completed(futures):
                try:
                    print(summary(f.result()), flush=True)
                except Exception as ex:  # one broken run must not hide the others
                    failed += 1
                    task, model = futures[f]
                    print(f"{task.id:10} {model.short:15} CRASHED {ex!r}", flush=True)
        print(f"{len(jobs)} runs asked for, {len(jobs) - failed} recorded")
        raise SystemExit(failed > 0)


def summary(res: dict[str, Any]) -> str:
    g = res.get("grade") or {}
    change = g.get("change") or {}
    sent = (
        f"changes={'applied' if change.get('applied') else 'MISSED' if 'applied' in change else 'not all sent'} "
        if change
        else ""
    )
    return (
        f"{res['task']:10} {res['short']:15} {res['setup']:9} {res['end']:14} right={g.get('passed') if res['valid'] else 'VOID'} facts={g.get('facts')} extra={g.get('unexpected')} "
        f"{sent}steps={res['steps']} typed_commands={len(res.get('typed_commands', []))} bad={res['bad_actions']} late={res['late']} "
        f"${res['cost']:.4f} model={res['model_seconds']}s app={res['app_seconds']}s total={res['seconds']}s "
        f"{res['run']} {res.get('error', '')[:200]}"
    )


if __name__ == "__main__":
    main()

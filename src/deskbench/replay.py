"""One HTML page per run: each step's screenshot, what the agent said and did, and what changed in the drawing."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from .runlog import read_jsonl

CSS = """
:root{color-scheme:light dark;--line:#8884}body{font:14px/1.5 system-ui,sans-serif;margin:0 auto;max-width:1500px;padding:16px}
h1{font-size:18px}section{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:16px;border-top:1px solid var(--line);padding:14px 0}
figure{margin:0;position:relative}img{width:100%;display:block}i.dot{position:absolute;width:18px;height:18px;margin:-9px 0 0 -9px;border:2px solid #f33;border-radius:50%}
pre{white-space:pre-wrap;overflow-wrap:anywhere;margin:4px 0;font:12px/1.45 ui-monospace,monospace}.add{color:#1a8f4a}.del{color:#d33}.dim{opacity:.65}
h2{font-size:14px;margin:0 0 4px}@media(max-width:900px){section{grid-template-columns:1fr}}
"""


def _short(e: dict[str, Any]) -> str:
    return json.dumps(e.get("geometry", e))[:260]


def _changes(row: dict[str, Any] | None) -> str:
    if not row:
        return ""
    d, s = row["diff"], row["state"]
    lines = [f'<pre class="add">+ {html.escape(_short(e))}</pre>' for e in d["added"]]
    lines += [f'<pre class="del">- {html.escape(_short(e))}</pre>' for e in d["removed"]]
    lines += [
        f"<pre>~ {html.escape(_short(c['before']))}\n→ {html.escape(_short(c['after']))}</pre>" for c in d["changed"]
    ]
    cmd = s["cmdline"]
    info = f"prompt: {cmd['prompt']}\nobjects {row['objects']} · undo {s['undo']} · also changed: {', '.join(d.get('moved', [])) or 'nothing'}"
    if row.get("settled") is False:
        info += "\nTHE APP DID NOT SETTLE IN TIME"
    if s.get("app_log"):
        info += "\napp log: " + s["app_log"][-600:]
    return "<h2>Environment</h2>" + "".join(lines) + f'<pre class="dim">{html.escape(info)}</pre>'


def write_replay(run: Path) -> Path:
    result = json.loads((run / "result.json").read_text(encoding="utf-8"))
    env = {r["step"]: r for r in read_jsonl(run / "env.jsonl")}
    w, h = result["size"]
    parts = []
    for a in read_jsonl(run / "agent.jsonl"):
        n, act = a["step"], a.get("action") or {}
        args = act.get("args", {})
        dots = [(args[x], args[y]) for x, y in (("x", "y"), ("x1", "y1"), ("x2", "y2")) if x in args]
        marks = "".join(f'<i class="dot" style="left:{x / w * 100:.3f}%;top:{y / h * 100:.3f}%"></i>' for x, y in dots)
        calls = "\n".join(f"{c['name']} {c['arguments']}" for c in a["calls"]) or "(no tool call)"
        said = "\n".join(x for x in (a.get("reasoning"), a.get("text")) if x)
        u = a.get("usage") or {}
        foot = f"{a.get('provider')} · {u.get('prompt_tokens')} in / {u.get('completion_tokens')} out · {a['model_s']} s · {a['note']}"
        parts.append(
            f'<section id="s{n}"><figure><img loading="lazy" src="shots/{n:03}.png" alt="Screen before step {n}">{marks}</figure><div>'
            f"<h2>Step {n}: {html.escape(calls)}</h2><pre>{html.escape(said)}</pre>"
            f'<pre class="dim">{html.escape(foot)}</pre>{_changes(env.get(n))}</div></section>'
        )
    head = {
        k: result.get(k)
        for k in (
            "short",
            "end",
            "steps",
            "cost",
            "grade",
            "typed_commands",
            "reached_out",
            "model_seconds",
            "app_seconds",
            "tokens_in",
            "tokens_out",
            "error",
        )
        if result.get(k) is not None
    }
    page = f"<!doctype html><meta charset=utf-8><meta name=robots content=noindex><title>{run.name}</title><style>{CSS}</style>"
    page += f"<h1>{run.name}</h1><p>{html.escape(result['prompt'])}</p><pre>{html.escape(json.dumps(head, indent=1))}</pre>{''.join(parts)}"
    (run / "replay.html").write_text(page, encoding="utf-8")
    return run / "replay.html"

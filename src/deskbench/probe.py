"""One picture, one question. The quickest way to learn what a model cannot see, before building a task around it."""

from __future__ import annotations

import base64
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from random import Random
from typing import Any

from .clis import CLIS, HIDDEN
from .models import MODELS, chat

# A picture (PIL), a question, and the right answer or a function that judges the whole reply.
Probe = Callable[[Random], tuple[Any, str, Any]]
ASK = "\n\nLook at the picture as closely as you need. End with one line: ANSWER: and then only the answer."


def ask(who: str, png: bytes, question: str) -> str:
    image = base64.b64encode(png).decode()
    if who in MODELS:
        url = {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image}"}}
        r = chat(MODELS[who], [{"role": "user", "content": [url, {"type": "text", "text": question + ASK}]}], [])
        return str(r["choices"][0]["message"].get("content") or "")
    cli = CLIS[who]
    exe = shutil.which("claude")
    if cli.kind != "claude" or not exe:
        raise ValueError(f"{who} cannot be probed")
    source = {"type": "base64", "media_type": "image/png", "data": image}
    content = [{"type": "image", "source": source}, {"type": "text", "text": question + ASK}]
    command = [
        exe, "-p", "--model", cli.id, "--system-prompt", "You read technical drawings.", "--tools", "",
        "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence",
        "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
    ]  # fmt: skip
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(HIDDEN)}
    message = json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n"
    with tempfile.TemporaryDirectory() as tmp:
        out = subprocess.run(command, input=message, capture_output=True, text=True, encoding="utf-8", env=env, cwd=tmp, timeout=400)  # fmt: skip
    for row in map(json.loads, filter(None, out.stdout.splitlines())):
        if row.get("type") == "result":
            return str(row.get("result", ""))
    raise RuntimeError(out.stderr[-300:] or "no answer")


def run(probes: dict[str, Probe], who: list[str], seeds: int = 10, parallel: int = 20) -> dict[tuple[str, str], str]:
    """Prints every answer as it comes and then how often each model was right."""

    def one(job: tuple[str, str, int]) -> tuple[tuple[str, str, int], bool | None, str, int]:
        name, model, seed = job
        t = time.time()
        picture, question, right = probes[name](Random(f"{name}:{seed}"))
        png = io.BytesIO()
        picture.save(png, "PNG")
        try:
            said = ask(model, png.getvalue(), question)
            found = re.findall(r"ANSWER:\**\s*(.+)", said)
            answer = found[-1].strip(" *.`") if found else "none"
            if callable(right):
                return job, bool(right(said)), "judged", round(time.time() - t)
        except Exception as ex:
            # No answer says nothing about the model, so it is counted apart from the wrong ones.
            return job, None, f"NO ANSWER {str(ex)[:120]}", round(time.time() - t)
        return job, answer.lower() == str(right).lower(), f"{answer}/{right}", round(time.time() - t)

    out: dict[tuple[str, str], list[tuple[bool | None, str, int]]] = {}
    with ThreadPoolExecutor(parallel) as pool:
        jobs = [pool.submit(one, (n, m, s)) for n in probes for m in who for s in range(1, seeds + 1)]
        for done in as_completed(jobs):
            (n, m, seed), ok, what, took = done.result()
            out.setdefault((n, m), []).append((ok, what, took))
            print(
                f"  {n} {m} #{seed} {'right' if ok else 'void' if ok is None else 'WRONG'} {what} {took}s", flush=True
            )
    lines = {}
    for (n, m), got in sorted(out.items()):
        real = [g for g in got if g[0] is not None]
        slow = sorted(t for *_, t in got)[len(got) // 2]
        lines[n, m] = f"{sum(bool(ok) for ok, *_ in real)}/{len(real)} right, {len(got) - len(real)} void, {slow}s each"
        print(f"{n:14} {m:15} {lines[n, m]}", flush=True)
    return lines

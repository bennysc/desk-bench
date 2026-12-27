"""The agent track: the same screen, mouse and keyboard, used through a vendor's own command-line agent.

DeskBench keeps the app, the logs and the grading. The CLI gets our actions as MCP tools from a small local server
and nothing else: its own tools are switched off, and it starts in an empty folder. It runs on your subscription,
so use it for public tasks only. Its results never go in a table with the model track, because each CLI adds
its own prompt and handles its own memory.
"""

from __future__ import annotations

import base64
import json
import os
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from .actions import TOOLS, CoordSpace
from .apps import module

if TYPE_CHECKING:
    from .runner import Desk

AGY = Path.home() / ".gemini" / "antigravity-cli"
AGY_READS = ("brain", "mcp")
MINUTES = (
    60  # a run still going after this is stopped. It was 25 at first, which cut off runs that were getting somewhere
)
PROMPT = """You are using a CAD application through its window, with a mouse and keyboard. Your only tools are the \
ones from the "desk" server. Call `start` first: it gives you the task and a screenshot.

- Call one tool at a time. After each action you get a new screenshot.
- Positions are {coords}. The top-left corner is 0,0.
- You may zoom, pan, undo and correct mistakes freely. Only the final {file} is judged, and it must contain what \
was asked for and nothing else.
- Sizes and positions must be right to within {tolerance:g} mm.
- The user may send a new message while you work. Do what it asks as well.
- Call done when the task is finished. You have at most {steps} actions. Do not stop or ask questions before that: \
nobody can answer."""
START = {
    "name": "start",
    "description": "Get the task and the first screenshot.",
    "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
}


@dataclass(frozen=True)
class Cli:
    short: str
    id: str  # the model name the CLI knows
    kind: Literal["claude", "codex", "agy"]
    coords: CoordSpace = "pixels"
    effort: str = ""  # empty: what the CLI does by itself
    minutes: float = MINUTES

    @property
    def available(self) -> bool:
        return shutil.which(self.kind) is not None


CLIS = {
    c.short: c
    for c in (
        Cli("cc-haiku", "claude-haiku-5-5", "claude"),
        Cli("cc-sonnet", "claude-sonnet-5-6", "claude"),
        Cli("cc-sonnet-max", "claude-sonnet-5-6", "claude", effort="max"),
        Cli("cc-opus", "claude-opus-5-6", "claude"),
        Cli("codex-terra", "gpt-6.1-terra", "codex"),
        Cli("agy-helium", "gemini-helium-medium", "agy", "norm1000"),
        Cli("agy-neon", "gemini-4-neon-medium", "agy", "norm1000"),
    )
}


def command(cli: Cli, url: str, prompt: str, folder: Path) -> tuple[list[str], str | None]:
    """The command line, and what to send on its standard input."""
    exe = shutil.which(cli.kind)
    if not exe:
        raise RuntimeError(f"{cli.kind} is not installed")
    if cli.kind == "claude":
        config = folder / "mcp.json"
        config.write_text(json.dumps({"mcpServers": {"desk": {"type": "http", "url": url}}}), encoding="utf-8")
        return [
            exe, "-p", "--model", cli.id, "--system-prompt", "You operate a desktop application for the user.",
            "--tools", "", "--allowedTools", "mcp__desk", "--strict-mcp-config", "--mcp-config", str(config),
            "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence",
            "--output-format", "stream-json", "--verbose", *(["--effort", cli.effort] if cli.effort else []),
        ], prompt  # fmt: skip
    if cli.kind == "agy":
        (folder / ".agents").mkdir()
        servers = {"mcpServers": {"desk": {"serverUrl": url}}}
        (folder / ".agents" / "mcp_config.json").write_text(json.dumps(servers), encoding="utf-8")
        # It saves every screenshot it gets as a file and then opens it, so it must be able to read those.
        mine = ["mcp(desk/*)", *(f"read_file({AGY / sub}{end})" for sub in AGY_READS for end in ("", "/*", "/**"))]
        banned = ["command(*)", "write_file(*)", "read_url(*)", "execute_url(*)"]
        settings = {"permissions": {"allow": mine, "deny": banned}, "trustedWorkspaces": [str(folder)]}
        return [
            exe, "--print", prompt, "--model", cli.id, "--output-format", "stream-json", "--settings",
            json.dumps(settings), "--no-server", "--disable-slash-commands", "--new-project",
        ], None  # fmt: skip
    return [
        exe, "exec", "--model", cli.id, "--json", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
        "--sandbox", "read-only", "-c", f'mcp_servers.desk.url="{url}"', "-",
    ], prompt  # fmt: skip


class _Server:
    """The desk as an MCP server on this computer only, at an address nobody can guess."""

    def __init__(self, desk: Desk, coords: CoordSpace) -> None:
        self.desk, self.coords = desk, coords
        self.lock = threading.Lock()
        self.last = time.time()
        self.started = False  # whether the agent has been given the task
        self.error: Exception | None = None
        self.path = f"/{secrets.token_urlsafe(24)}/mcp"
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args: Any) -> None:
                pass

            def _send(self, code: int, body: bytes = b"") -> None:
                self.send_response(code)
                if body:
                    self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                self._send(405 if self.path == outer.path else 404)

            do_DELETE = do_GET

            def do_POST(self) -> None:
                data = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                if self.path != outer.path:
                    self._send(404)
                    return
                msg = json.loads(data)
                if "id" not in msg:  # a notification
                    self._send(202)
                    return
                self._send(200, json.dumps({"jsonrpc": "2.0", "id": msg["id"], **outer.answer(msg)}).encode())

        class Quiet(ThreadingHTTPServer):
            def handle_error(self, request: Any, client_address: Any) -> None:
                pass  # the CLI closed its connection

        self.http = Quiet(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}{self.path}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def answer(self, msg: dict[str, Any]) -> dict[str, Any]:
        method, params = msg["method"], msg.get("params") or {}
        if method == "initialize":
            info = {"name": "desk", "version": "1"}
            version = params.get("protocolVersion", "2025-06-18")
            return {"result": {"protocolVersion": version, "capabilities": {"tools": {}}, "serverInfo": info}}
        if method == "ping":
            return {"result": {}}
        if method == "tools/list":
            ours = [
                {"name": f["name"], "description": f["description"], "inputSchema": f["parameters"]}
                for f in (t["function"] for t in TOOLS)
            ]
            return {"result": {"tools": [START, *ours]}}
        if method == "tools/call":
            with self.lock:  # one action at a time, even if the agent sends several at once
                try:
                    return {"result": {"content": self.call(params["name"], params.get("arguments") or {})}}
                except Exception as ex:  # the app or container failed: end the run, it will not count
                    self.error = ex
                    return {"error": {"code": -32000, "message": "The application stopped working. Stop here."}}
        return {"error": {"code": -32601, "message": f"no method {method}"}}

    def call(self, name: str, args: dict[str, Any]) -> list[dict[str, Any]]:
        desk = self.desk
        now, waited = time.time(), time.time() - self.last
        if self.error or desk.res["end"]:
            return [{"type": "text", "text": "The task is over. Stop now."}]
        if name == "start":
            self.started = True
            out = self.show(f"Task: {desk.task.prompt}", desk.png)
        elif desk.res["steps"] >= desk.limits.steps:
            desk.res["end"] = "step_limit"
            out = [{"type": "text", "text": "You have used all your actions. The task is over. Stop now."}]
        else:
            step = desk.next_step()
            raw = json.dumps(args)
            seen = {"text": None, "reasoning": None, "calls": [{"name": name, "arguments": raw}], "finish": "tool_calls",
                    "model_s": round(waited, 2)}  # fmt: skip
            desk.res["model_seconds"] = round(desk.res["model_seconds"] + waited, 2)
            reply = desk.act(name, raw, self.coords, seen)
            news = f"\n\nNew message from the user: {reply.news}" if reply.news else ""
            out = self.show(f"{reply.note} Screenshot after action {step}.{news}", reply.png) if reply.png else [
                {"type": "text", "text": f"{reply.note} The task is over. Stop now."}
            ]  # fmt: skip
        self.last = max(now, time.time())
        return out

    @staticmethod
    def show(text: str, png: bytes) -> list[dict[str, Any]]:
        image = {"type": "image", "data": base64.b64encode(png).decode(), "mimeType": "image/png"}
        return [{"type": "text", "text": text}, image]


HIDDEN = ("ANTHROPIC_", "OPENROUTER_", "OPENAI_", "GEMINI_", "GOOGLE_", "CLAUDE")


def play(desk: Desk, cli: Cli) -> None:
    from .runner import COORDS

    res = desk.res
    res["track"] = "agent"
    server = _Server(desk, cli.coords)
    coords = COORDS[cli.coords].format(w=desk.size[0], h=desk.size[1])
    # Without the API key the CLI can only use the subscription it is signed in to.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(HIDDEN)}
    try:
        with tempfile.TemporaryDirectory(prefix="desk-", ignore_cleanup_errors=True) as tmp:
            args, stdin = command(
                cli,
                server.url,
                PROMPT.format(
                    file=module(desk.task.app).FILE,
                    coords=coords,
                    steps=desk.limits.steps,
                    tolerance=desk.task.tolerance,
                ),
                Path(tmp),
            )
            with (desk.log.path / "cli.jsonl").open("wb") as out, (desk.log.path / "cli.err").open("wb") as err:
                proc = subprocess.Popen(args, cwd=tmp, env=env, stdin=subprocess.PIPE, stdout=out, stderr=err)
                assert proc.stdin
                if stdin:
                    proc.stdin.write(stdin.encode())
                proc.stdin.close()
                give_up, over = time.time() + cli.minutes * 60, 0.0
                while proc.poll() is None:
                    time.sleep(0.5)
                    if (res["end"] or server.error) and not over:
                        over = time.time() + 45  # to say goodbye and report its usage
                    if time.time() > (over or give_up):
                        _stop(proc)
                        break
        if server.error:
            raise server.error
        if not res["end"]:
            res["end"] = (
                "cli_timeout" if time.time() > give_up else "no_action" if proc.returncode == 0 else "cli_error"
            )
            if not server.started:
                res["end"] = "cli_error"  # it never saw the task, so this says nothing about the model
            res["error"] = (desk.log.path / "cli.err").read_text(encoding="utf-8", errors="replace")[-400:]
        _usage(cli, desk)
        if strange := other_tools(cli.kind, desk.log.path / "cli.jsonl"):
            res.update(end="other_tools", error=f"used {strange[:3]}")
    finally:
        server.http.shutdown()


def other_tools(kind: str, log: Path) -> list[str]:
    """Anything the agent did beyond our tools that was not refused. Such a run does not count."""
    used, mine = [], ""
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if kind == "claude" and row.get("type") == "assistant":
            blocks = [b for b in row["message"]["content"] if b["type"].endswith("tool_use")]
            used += [b["name"] for b in blocks if not b["name"].startswith("mcp__desk__")]
        elif kind == "codex" and row.get("type") == "item.completed":
            item = row["item"]
            if (
                item["type"] not in ("agent_message", "reasoning", "todo_list", "error")
                and item.get("server") != "desk"
            ):
                used.append(item["type"])
        elif kind == "agy":
            mine = mine or row.get("conversation_id", "")
            step = row.get("step_update") or {}
            if step.get("step_type") != "tool" or step.get("state") != "DONE":
                continue
            args = step["tool_info"].get("parameters") or {}
            path = str(args.get("Path", ""))
            real = Path(os.path.normpath(path))  # it writes slashes both ways, and ".." must not get out
            own = bool(mine) and any(real.is_relative_to(d) for d in (AGY / "brain" / mine, AGY / "mcp" / "desk"))
            # it calls our server through a wrapper tool or, now and then, by the full names of our tools
            ours = args.get("ServerName") == "desk" or step["tool_name"].startswith("mcp_desk_")
            if not (ours or (step["tool_name"] in ("read_file", "view_file") and own)):
                used.append(f"{step['tool_name']} {path}".strip())
    return used


def _stop(proc: subprocess.Popen[bytes]) -> None:
    """Ends the CLI we started and anything it started itself."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.kill()
    proc.wait(10)


def _usage(cli: Cli, desk: Desk) -> None:
    """Tokens, where the CLI reports them. `cost` stays 0: nothing is billed on a subscription."""
    for line in (desk.log.path / "cli.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if cli.kind == "claude" and row.get("type") == "result":
            u = row.get("usage") or {}
            cached = u.get("cache_read_input_tokens") or 0
            desk.res["tokens_cached"] = cached
            desk.res["tokens_in"] = cached + (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0)
            desk.res["tokens_out"] = u.get("output_tokens") or 0
            desk.res["list_price"] = row.get("total_cost_usd")
            desk.res["models_used"] = sorted(row.get("modelUsage") or {})

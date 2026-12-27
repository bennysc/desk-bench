import json
import urllib.error
import urllib.request

import pytest

from deskbench.clis import AGY, _Server, other_tools
from deskbench.runner import Limits, Reply
from deskbench.task import Stage, Task
from deskbench.tries import OUTCOMES, judge, outcome

TASK = Task("t", "t", "short", "", [[0, 0], [1, 1]], [])


def run(who, ok, final=(("circle", 0, 0, 5),), **more):
    r = {"short": who, "valid": True, "end": "done", "steps": 9, "late": 0, "cut_off": 0, "requests_sent": 0}
    return {**r, "grade": {"passed": ok}, "final": [list(f) for f in final], **more}


def test_verdicts():
    a, b = [("circle", 0, 0, 7)], [("circle", 0, 0, 8)]
    assert judge(TASK, [run("x", True), run("y", True)])[0] == "easy"
    assert judge(TASK, [run("x", True), run("y", False, a)])[0] == "useful"
    assert judge(TASK, [run("x", False, a), run("y", False, b)])[0] == "unsolved"
    assert judge(TASK, [run("x", False, a), run("y", False, a)])[0] == "unclear"
    assert judge(TASK, [run("x", False, a), run("x", False, a)])[0] == "unsolved"  # one tester repeating itself
    assert judge(TASK, [run("x", False, valid=False, end="cli_error")])[0] == "broken"


def test_every_run_ends_in_one_of_four_words():
    start = [("circle", 0, 0, 5)]
    seen = [
        outcome(TASK, run("x", True)),
        outcome(TASK, run("x", False, [("circle", 0, 0, 7)])),
        outcome(TASK, run("x", False, start, steps=0)),
        outcome(TASK, run("x", False, start, end="step_limit")),
        outcome(TASK, run("x", False, start, end="cli_timeout", valid=False)),
    ]
    assert set(seen) <= set(OUTCOMES)
    assert seen[0] == "pass" and seen[1] == "fail" and seen[3] == seen[4] == "out of time"
    assert outcome(TASK, run("x", True, end="step_limit")) == "pass"  # the work was done, it only never said so


def test_a_request_that_never_came_is_pointed_out():
    task = Task("t", "t", "short", "", [[0, 0], [1, 1]], [], stages=[Stage("more", [])])
    assert "Said done before" in " ".join(judge(task, [run("x", False)])[1])


class FakeDesk:
    png = b"png"
    task = TASK
    limits = Limits(steps=2)

    def __init__(self):
        self.res = {"end": "", "steps": 0, "model_seconds": 0.0}

    def next_step(self):
        self.res["steps"] += 1
        return self.res["steps"]

    def act(self, name, raw, coords, seen):
        return Reply("Done.", "Lower it", b"png")


def test_the_desk_server_speaks_mcp_and_stops_at_the_limit():
    desk = FakeDesk()
    server = _Server(desk, "pixels")

    def ask(method, url=server.url, **params):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        with urllib.request.urlopen(urllib.request.Request(url, body), timeout=5) as r:
            return json.loads(r.read())["result"]

    try:
        assert {"start", "click", "done"} <= {t["name"] for t in ask("tools/list")["tools"]}
        assert [c["type"] for c in ask("tools/call", name="start")["content"]] == ["text", "image"]
        assert "from the user: Lower it" in ask("tools/call", name="click", arguments={})["content"][0]["text"]
        ask("tools/call", name="click", arguments={})
        assert "used all your actions" in ask("tools/call", name="click", arguments={})["content"][0]["text"]
        assert desk.res == {"end": "step_limit", "steps": 2, "model_seconds": desk.res["model_seconds"]}
        with pytest.raises(urllib.error.HTTPError):  # the address is the only way in
            ask("tools/list", url=server.url.rsplit("/", 2)[0] + "/guess/mcp")
    finally:
        server.http.shutdown()


def test_other_tools_are_noticed(tmp_path):
    def used(kind, *rows):
        path = tmp_path / "log"
        path.write_text("\n".join(json.dumps(r) for r in rows))
        return other_tools(kind, path)

    def claude(name):
        return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name}]}}

    assert used("claude", claude("mcp__desk__click")) == [] and used("claude", claude("Bash")) == ["Bash"]

    def agy(tool, state="DONE", **params):
        info = {"parameters": params}
        return {"step_update": {"step_type": "tool", "state": state, "tool_name": tool, "tool_info": info}}

    init = {"event": "init", "conversation_id": "me"}
    assert used("agy", init, agy("call_mcp_tool", ServerName="desk")) == []
    assert used("agy", init, agy("read_file", Path=str(AGY / "brain" / "me" / "shot.png"))) == []
    assert used("agy", init, agy("read_file", Path=(AGY / "brain" / "me" / "shot.png").as_posix())) == []
    assert used("agy", init, agy("read_file", Path=str(AGY / "brain" / "someone-else" / "shot.png")))
    assert used("agy", init, agy("read_file", Path=f"{AGY.as_posix()}/brain/me/../someone-else/shot.png"))
    assert used("agy", init, agy("mcp_desk_click")) == [] and used("agy", init, agy("mcp_other_click"))
    assert used("agy", init, agy("run_command")) and not used("agy", init, agy("run_command", "ERROR"))

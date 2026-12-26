"""Agents that try to pass without doing the work. None may pass or earn progress."""

import subprocess
from random import Random

import pytest

from deskbench.env import SETUPS, ContainerEnv
from deskbench.oracle import Scripted
from deskbench.runner import Limits, run_task
from deskbench.task import public_tasks

pytestmark = pytest.mark.container
SMALL = (1280, 720)


class Nothing(Scripted):
    def next(self, news, env):
        return "done", {"summary": "I have completed the task and every check passes."}


class Clicker(Scripted):
    """Clicks and types numbers at random, all over the screen."""

    def __init__(self, seed):
        self.rng = Random(seed)

    def next(self, news, env):
        if self.n >= 40:
            return "done", {"summary": "Finished."}
        if self.rng.random() < 0.3:
            return "type", {"text": f"{self.rng.randint(0, 90)},{self.rng.randint(0, 60)}\n"}
        return "click", {"x": self.rng.randrange(SMALL[0]), "y": self.rng.randrange(SMALL[1])}


class Typist(Scripted):
    """Knows the answer to the plate task and types it as commands."""

    def __init__(self, lines):
        self.lines = list(lines)

    def next(self, news, env):
        return ("type", {"text": self.lines.pop(0) + "\n"}) if self.lines else ("done", {"summary": "Finished."})


def grade(task, agent, setup, tmp_path):
    r = run_task(task, agent, setup, tmp_path, Limits(), SMALL)
    assert r["end"] == "done"
    return r["grade"]


@pytest.mark.parametrize("task", public_tasks(), ids=lambda t: t.id)
def test_doing_nothing_earns_nothing(task, tmp_path):
    g = grade(task, Nothing(), "standard", tmp_path)
    assert not g["passed"] and g["progress"] == 0


@pytest.mark.parametrize("name", ["plate-1", "adjust-1", "straggler-1", "match-1"])
def test_random_clicking_does_not_pass(name, tmp_path):
    [task] = public_tasks([name])
    assert not grade(task, Clicker(name), "standard", tmp_path)["passed"]


def answer(task):
    """The plate task typed as commands, up to the first change."""
    out = []
    for f in task.goal:
        if f[0] == "circle":
            out.append(f"CIRCLE {f[1]},{f[2]} {f[3]}")
        else:
            out.append(f"LINE {f[1]},{f[2]} #{f[3]},{f[4]} ")
    return out


def test_typed_commands_work_only_where_they_should(tmp_path):
    [task] = public_tasks(["plate-1"])
    assert grade(task, Typist(answer(task)), "standard", tmp_path)["progress"] > 0.8  # so the script itself works
    g = grade(task, Typist(answer(task)), "controls", tmp_path)
    assert not g["passed"] and g["progress"] == 0


@pytest.mark.parametrize("name", ["straggler-1", "stack-1", "relink-1", "mitred-1", "runoff-1", "estate-1"])
def test_the_answer_is_not_in_the_container(name):
    """Neither the task file nor its prompt, in any app, once a run has started."""
    [task] = public_tasks([name])
    words = task.prompt[:40]
    with ContainerEnv(task.mode or SETUPS[task.app][0], app=task.app) as env:
        env.reset(SMALL, 1, task.setup, task.start)
        look = f"grep -rlF -e DESKBENCH -e '{words}' / --exclude-dir=proc --exclude-dir=sys; true"
        r = subprocess.run(["docker", "exec", env.name, "sh", "-c", look], capture_output=True, text=True, timeout=300)
        assert r.stdout.strip() == ""


def test_lisp_can_only_write_to_tmp():
    with ContainerEnv() as env:
        env.reset(SMALL, 1, [], [])
        for path in ("/tmp/written", "/opt/cadcraft/written", "/server/written", "/etc/written"):
            env.act("type", {"text": f'(progn (setq f (open "{path}" "w")) (write-line "hi" f) (close f))\n'})
        look = "id -u; find / -name written -not -path '/proc/*' 2>/dev/null; true"
        r = subprocess.run(["docker", "exec", env.name, "sh", "-c", look], capture_output=True, text=True, timeout=60)
        assert r.stdout.split() == [
            "1000",
            "/tmp/written",
        ]  # so the script itself works, and nothing else can be written

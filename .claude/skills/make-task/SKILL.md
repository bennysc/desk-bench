---
name: make-task
description: Make or improve a DeskBench task template. Build it, let cheap testers try it, read what went wrong, change it, repeat.
---

# Making a task

A template in `src/deskbench/templates.py` is a function that returns a `Task`: a prompt and the app commands that solve
it, both written from the same random numbers. The goal, the milestones and the oracle are worked out from the commands.

## The loop

1. **Write the template.** Add it to `PUBLIC` only if it may be public. Held-out templates belong in the private repo,
   and their names must not appear here.
2. **Build:** `uv run deskbench build --only NAME`. A task that fails any check is thrown away, with the reason. Fix the
   template, never the check.
3. **Try:** `uv run deskbench try NAME`, with `--setup controls` as well. It uses the command-line agents installed here,
   on their subscriptions, so it costs no API credit. Held-out tasks must not be tried this way: those plans may keep
   what we send.
4. **Read `report.md`**, then open the replay of every failed run. Do not go by the verdict alone.
5. **Decide what each failure is:** harness, task or model.
   - *Harness* (busy screenshots, void runs, a request held back): fix it and add a test that would have caught it.
   - *Task* (testers made the same wrong drawing, or read the prompt in a fair but different way): fix the wording.
   - *Model* (it knew what to do and did it badly): leave the task alone. This is what we want to measure.
6. **Stop** when no failure is the harness's or the task's fault, and the difficulty is where you want it. Three rounds
   without getting there means the idea is wrong. Drop it.

## Changing the difficulty

- **Harder, and still fair:** more steps that depend on each other, sizes that must be measured from the drawing,
  details that need zooming in, more changes along the way, more similar objects to choose from.
- **Not allowed:** vague wording, trick questions, tighter tolerance than the prompt states, fewer steps than a careful
  person needs, or rules that are graded but never stated.
- **Easier:** fewer objects, bigger differences, one change instead of three.

## Rules

- Never change a grader, a tolerance or a check to get the result you want.
- Never aim a task at one model. Judge difficulty over several testers from different makers.
- A small trial says little. One run each shows whether a task works. Use `--repeat 3` before saying how hard it is.
- Every trial is kept in `runs/tries.jsonl`, including the ones that did not go your way. Trial results are never
  published as benchmark results.
- Write down in `docs/devlog.md` what was changed and why.

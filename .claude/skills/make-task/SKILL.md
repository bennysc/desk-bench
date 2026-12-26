---
name: make-task
description: Make or improve a DeskBench task template. Build it, let cheap testers try it, read what went wrong, change it, repeat.
---

# Making a task

A template in `src/deskbench/templates.py` is a function that returns a `Task`: a prompt and the app commands that solve
it, both written from the same random numbers. The goal, the milestones and the oracle are worked out from the commands.

## What makes a task worth having

Strong models already turn clear instructions into clicks. Given a drawing, they select everything, run LIST, read every
coordinate as text and solve the job as arithmetic. A jigsaw, a missing side view and a fitting puzzle all fell to that.
So each task must test **one named ability to see or to reason about space**, and must not have a way around it:

- Write down the ability first, in a few words, such as "follow one wire through a tangle". One task family per ability.
- The deciding information must be *seen*. Check the way around it: could someone who only had the text from LIST solve
  it in 100 steps? If so, it tests arithmetic. A dense drawing of many separate short pieces, or a scanned picture in
  the drawing, closes that way.
- Being seen is not enough for the strongest models: what can be read off a picture, they read, through dozens of steps.
  The best tasks have an answer that is **not in the picture and has to be found** by trying things out in the mind: how
  parts fit, what must move first. Prove with a solver that there is one answer, and that the next best is clearly worse.
- **Probe before you build.** Draw the picture, ask a model one question about it, and repeat with ten seeds. It takes a
  minute. If the model answers right, the task will not be hard, whatever you build around it. If it answers wrong, look at
  the picture yourself before you believe it: lines that overlap or a near tie look just like a weakness. Calls that
  gave no answer are void, not wrong. `deskbench.probe` counts them apart.
- **The search must be among shapes.** If every piece can be given a short code, such as what crosses each border of a map
  sheet, a strong model writes the codes down and solves a puzzle with symbols. Shapes that must fit together have no such code.
- A probe with one picture can also make a task look too hard: in the app the model can zoom in. A failed probe earns a
  task a trial, no more.
- The rest should be easy: once you have seen the answer, few actions are left. Then a failure means what we say it means.

## The loop

1. **Write the template.** Add it to `PUBLIC` only if it may be public. Held-out templates belong in the private repo,
   and their names must not appear here.
2. **Draft:** `uv run deskbench build --only NAME --quick` takes seconds. Try the draft on a model first (step 3). Only a
   task worth keeping gets the full build, which takes minutes: `uv run deskbench build --only NAME`. A task that fails any check is thrown away, with the reason. Fix the
   template, never the check.
3. **Try:** `uv run deskbench try NAME`, with `--setup controls` as well. It uses the command-line agents installed here,
   on their subscriptions, so it costs no API credit. Held-out tasks must not be tried this way: those plans may keep
   what we send.
4. **Read `report.md`**, then open the replay of every failed run. Do not go by the verdict alone.
5. **Decide what each failure is:** harness, task or model.
   - *Harness* (busy screenshots, void runs, a request held back): fix it and add a test that would have caught it.
   - *Task* (testers made the same wrong drawing, or read the prompt in a fair but different way): fix the wording.
   - *Model* (it knew what to do and did it badly): leave the task alone. This is what we want to measure.
6. **Climb the ladder** below, one tester at a time.
7. **Stop** when no failure is the harness's or the task's fault, and the difficulty is where you want it. Three changes
   in a row that make it no harder, or no fairer, mean the idea is wrong. Drop it and take another.

## The ladder: escalate one tester at a time

Start with the cheapest tester. Pay for a stronger one only when the weaker one has failed for the right reason.

1. **No model:** `deskbench build` passes. The oracle proves the task can be done.
2. **`--with cc-haiku`**, one run in each setup. Solved? The task is not hard. Make it harder and stay on this step.
   Failed? Read the replay. Only a *model* failure moves you up.
3. **`--with cc-sonnet`**, one run, then the same question.
4. **`--with agy-neon`**, a strong model from another maker. Its failures show the task is not just hard for one family.
5. **Confirm:** `--repeat 3` with every tester used so far. One run proves little.

How hard is it, by the strongest tester that solves it at least twice in three runs?
- **Starter:** Haiku does.
- **Hard:** Sonnet or Neon does, Haiku does not.
- **Exceptional:** none of them does, and every failure is clearly the model's.

An exceptional task needs the most doubt, because "nobody can do it" is also what a broken task looks like. Before calling
one exceptional:
- Read every failed run to the end, and write one line on what the model got wrong.
- Check that different runs fail in different places, or fail at the one thing the task is meant to test.
- Check that some run got a good part of the way. If nobody gets past the start, suspect the prompt.
- Solve it yourself from the prompt and the first screenshot alone, on paper, and check that you reach the goal's numbers.

## Changing the difficulty

- **Harder, and still fair:** more steps that depend on each other, sizes that must be measured from the drawing,
  details that need zooming in, more changes along the way, more similar objects to choose from.
- **Best kind of hard:** the model must work something out from what it sees, and a mistake early on spoils what follows.
  Length alone is a poor kind of hard: it tests patience and costs money.
- **Say what, not how.** The prompt may leave out anything that has only one possible answer: that a shape must be drawn
  before it can be used to cut another, the order of the work, helper lines, sizes that follow from other sizes. Finding
  the missing step is the hard part. It is fair only if every sensible reading and every sensible route end in exactly
  the same drawing. To test that, put a really different solution in `other_ways`; the build compares the results. Also ask what is left
  over: if the cutting shape or a helper line could stay or go, the prompt must say which.
- **No aiming contests.** A click may choose a tool, an object or a side. It must never decide a position or a size: those
  come from typed values, snaps or other objects. The prompt must give, or let one work out, every length and place, so
  "draw a line out from the box" needs to say how far. A click that is 3 pixels off must not change the oracle's drawing.
- **Realistic beats clever.** Prefer a busy drawing and a request a real person would make, where the sizes must be found in
  the drawing and one change means others. If the prompt holds every number, a strong model does the sums in its head and
  hardly looks at the screen.
- **Labels and dimensions** may be in the start drawing: `text`, `mtext`, `dimlinear`, `dimaligned`. They must still be
  there at the end, unchanged. The oracle cannot click or edit them yet, and a dimension does not follow the shape it
  measures, so never leave one that the edit makes wrong. Dimension numbers are 2.5 mm high whatever the drawing's size.
- **Work that needs a closer look, or starts out of sight:** set `needs_view=True` and put
  `{"cmd": "view", "p1": [x, y], "p2": [x, y]}` in the steps where the oracle should look. The build rejects the task if
  everything could be clicked from the first view. The oracle uses Zoom Window. Never rely on the mouse wheel, since a
  notch zooms differently on every computer, and do not tell the model to zoom.
- **Keep it affordable:** the oracle may use at most 60 of the 100 actions.
- **Not allowed:** wording that allows two different results, trick questions, tighter tolerance than the prompt states, fewer steps than a careful
  person needs, or rules that are graded but never stated.
- **Easier:** fewer objects, bigger differences, one change instead of three.

## Rules

- Never change a grader, a tolerance or a check to get the result you want.
- Never aim a task at one model. Judge difficulty over several testers from different makers.
- A small trial says little. One run each shows whether a task works. Use `--repeat 3` before saying how hard it is.
- Every trial is kept in `runs/tries.jsonl`, including the ones that did not go your way. Trial results are never
  published as benchmark results.
- Write down in `docs/devlog.md` what was changed and why.

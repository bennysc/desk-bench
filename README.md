# DeskBench

Tasks for computer-use models in real design and mapping apps. A model gets a screenshot, a mouse and a keyboard, and nothing
else. Code checks the finished drawing exactly.

![A plate and the ten parts to cut from it](docs/films/nest-start.jpg)

[deskbench.ai](https://deskbench.ai) · [All tasks, with films](docs/tasks.md) · [Models next to the oracle](docs/versus) · [Dev log](docs/devlog.md) · [Roadmap](docs/roadmap.md)

> **v0.1 is a preview.** 32 tasks in six apps, meant to show that the framework works. It is too small to rank models by.

## What it tests

Current models turn clear instructions into clicks very well. So each task here tests one ability to see or to reason about
space, in work that a person might really have to do. The clicking is the easy part.

| App | Task | What it takes |
|---|---|---|
| [CADCraft](https://github.com/storytold/cadcraft) | `nest` | Plan how irregular parts fit on a plate |
| | `backplane`, `workshop` | Lay out odd shapes under several rules at once |
| | `wires` | Follow one line through a sheet too dense to read at once |
| | `approved` | Find every difference between two large layouts |
| SolidCraft | `stack` | Turn loose blocks in 3D so that they close up |
| | `machine` | Work on a part from every side, from a drawing |
| | `resize` | Build the rule by which a part grows, not just its size |
| MaterialCraft | `atlas` | Fit shapes together, then work out the turns and shifts |
| | `relink` | Undo a chain of picture operations in the mind |
| QCAD | `mitred`, `rust` | Cut parts from a sheet with slanted edges or bad spots |
| RustGIS | `index` | Put turned map sheets back in order |
| | `runoff` | See from contours where the rain runs |
| QGIS | `masts` | See from contours which sites have a clear line of sight |
| | `estate` | Discover the one shape that splits a region evenly |

## Why the results can be trusted

- **One source.** A small program of app commands and the prompt come from the same numbers. The goal and the oracle, a scripted run, are
  worked out from it, so they cannot disagree.
- **Every task is proven solvable.** The oracle uses only mouse and keyboard, and sits the same test as a model at two
  screen sizes. It has to be perfect.
- **One right answer.** Where the answer has to be found, a solver shows that no other one fits. The prompt states every rule that is graded.
- **Only the result counts.** Any route is fine. Clicks are never compared with ours, and no result hangs on the exact pixel.
- **No ways around it.** The app runs in a container without network. Models do write solvers wherever an app lets them:
  in LISP, in a number field, in a map filter. Where that would replace the ability we test, it is switched off in the app itself, and the prompt says nothing about it.
- **Switches in the app, never in the prompt.** Typed commands and scripts can be on or off. So can typed positions (in CADCraft): then no
  number can be typed or read, and parts are picked up, turned and snapped into place. [The six apps](docs/apps.md) says what each one offers
  and which task has what switched off.
- **Frozen versions.** `bench/v0.1.json` holds a checksum of every task. A version never changes.

## Try it

You need Docker, [uv](https://docs.astral.sh/uv/) and an OpenRouter key in `~/.config/deskbench/.env` (`OPENROUTER_API_KEY=...`).

```sh
docker build -f docker/Dockerfile --target app -t deskbench/cadcraft:app .
# the same with --target solidcraft, materialcraft, qcad, rustgis and qgis, each tagged deskbench/NAME:app

uv run deskbench run deepseek-flash --tasks nest-1   # one task
uv run deskbench run deepseek-flash --tasks v0.1     # all of this version
uv run deskbench tasks                               # every task, and what can be typed in it
uv run deskbench build --only nest                   # make a template's tasks again and prove them
uv run pytest                                        # add -m container for the tests in the real apps
```

Every run leaves a log of what the model saw and did, a log of what changed in the app, and a page to replay it.

## Making tasks

`deskbench generate` makes checked variations of a template for training, with a reward for every step. Benchmark tasks are written
one by one. [How to make one](.claude/skills/make-task/SKILL.md) describes the loop, and the [dev log](docs/devlog.md) tells what we
tried, what turned out too easy and which bugs were ours.

## Please do not train on this

Every task file carries a canary string. Later versions will also have held-out tasks that are not in this repository.

## Around it

- [deskbench.ai](https://deskbench.ai): tasks, films and results ([code](https://github.com/bennysc/deskbench-web))
- [desk-proxy](https://github.com/bennysc/desk-proxy): Linux desktops that behave like Windows or macOS
- [contextbandit.com](https://contextbandit.com): the blog of Ben Cunningham, who makes this

Apache-2.0. The apps have their own licences and are not part of this repository.

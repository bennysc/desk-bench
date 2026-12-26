# Hard templates: what was built and what was learned

Branch `hard-fable`. Nothing was pushed.

## The short version

No template here is exceptional. Six templates are built and proven by the oracle. Four are "hard" on the ladder
(Haiku fails, Sonnet solves), and two were only tried on Sonnet, which solved them. Sonnet 5.6 solved every fair task I
gave it. The more useful result is the list of abilities that are now known **not** to be hard for it, with numbers,
further down.

21 trial runs were used of about 40. Probes (one picture, one question) are counted apart: 168 answers and 4 control answers.

All trials before the second merge of main ran with the coarser mouse wheel (one notch zoomed twice). Those are
runs 1 to 10 in the lists below. None of my tasks relies on the wheel.

## Templates

### crates: get one crate out of a full store room

Idea: a 6 by 6 store room holds 12 or 13 long crates that can only slide along their own length, and the crate in
line with the door must leave in the fewest moves. The model must update the drawing to the room as it stands after
such a plan.

Why hard: the answer is not in the drawing. It has to be found by trying moves in the mind, 22 to 31 moves deep, and
one wrong early move spoils the rest. After the thinking, about ten Move commands are left.

Why fair: `plan()` in `templates.py` searches every position the crates can reach. It proves the number of moves, and
that every plan of that length leaves the other crates in the same places, so there is one right drawing. The prompt
states the rules and the number of moves, so a person knows when a plan is short enough. `tests/test_crates.py`
proves all nine rooms in the table again. The task runs with typed commands off (`mode="controls"`), so a model cannot
write a solver inside the app.

A doubt: rooms like this are rare (9 in about 7,000 random rooms), so the template picks from a table of nine found
rooms and flips and scales them. It makes few different tasks.

Runs:
- 11, cc-sonnet, standard, crates-1 (first draft, 14 moves): solved, 21 steps. Planned in its head; no program.
- 12, cc-sonnet, standard, crates-2 (first draft, 16 moves): solved, 23 steps.
- 13, cc-sonnet, controls, crates-1 (31 moves): solved, 40 steps. About 20,000 tokens of thinking before the first click.
- 14, cc-sonnet, controls, crates-2 (26 moves): solved, 24 steps.
- 15 to 17, cc-haiku, controls, crates-1: failed three times, 2 steps each. It thought for about six minutes, found no
  plan, said so and left the drawing alone. The model's failure.
- 18, 19, cc-sonnet, controls, crates-1: solved twice, 33 and 46 steps.
- 20, 21, agy-neon, controls, crates-1: solved twice, 53 and 52 steps.

Ladder: **hard** (Sonnet 3 of 3, Neon 2 of 2, Haiku 0 of 3).

### panel: replace a fan on a control-panel door

Idea: a busy door drawing (about 280 to 325 shapes) with devices in rows; one fan is replaced by another type whose
size is only found on a spare part drawn beside the door. The row, the door edge and two fixing holes must follow.

Why hard: the sizes are in the drawing, not in the prompt, and one change causes three others.

Why fair: the prompt states every rule (which gaps stay, what the holes keep). A second route in `other_ways`
(draw the new fan, redraw the door) ends in the same drawing, and the build compares the two.

Runs:
- 9, cc-haiku, standard, panel-2: failed, 66 steps. It did all the right edits but left a stray second copy of the new
  fan beside the door (9 extra shapes) and never said it was done. The model's failure.
- 10, cc-sonnet, standard, panel-2: solved, 28 steps.

Ladder: **hard** on one run each (Haiku fails, Sonnet solves). Not confirmed with three runs. Controls setup not run:
the lead said to skip it for tasks Sonnet already solves.

A Stretch entry was added to the command table for this, with a random test case; `deskbench recipes` passed with it (run before the later merges of main, not again after).
The template no longer uses it, because a task with a Stretch step cannot be moved by the variation generator.

### pipes: six pipes stacked in a corner, then one changes size

Idea: draw six pipes resting on a floor, a wall and each other; then the middle bottom pipe changes diameter and five
circles must be redone.

Why hard: each pipe's place depends on those below it. Why fair: each pipe has one resting place; the app's own
tangent-tangent-radius circles gave the same centres as my formula.

Runs:
- 2, cc-haiku, standard, pipes-1: failed, 20 steps. Centres worked out by hand were 0.05 to 0.13 mm off. Model's failure.
- 4, cc-sonnet, standard, pipes-1: solved, 5 steps. It typed every centre to six decimals.

Ladder: **hard** on one run each. Not confirmed.

### inside: erase the holes that lie outside a winding part

Idea: a thin, branching closed outline with about 200 edges, with holes inside the part and in deep bays outside it.
Erase the outside ones.

Runs:
- 1, cc-haiku, standard, inside-1 (first, smaller version): failed, 7 steps. Judged by eye and erased 3 of 6.
- 3, cc-sonnet, standard, inside-1 (smaller version): solved, 9 steps, by eye.
- 6, cc-sonnet, standard, inside-1 (current version): solved, 19 steps. It hatched the part to see its inside.

Ladder: **hard** on the smaller version only. The current version was not tried on Haiku.

### bites: a plate with three round bites, and its seal line

Idea: draw the outline of a plate after three overlapping round cuts, and a seal line a fixed distance inside it.
Fair: the app's region, subtract and offset commands give exactly my outline (18 of 18 shapes equal, both tasks).

Runs:
- 5, cc-sonnet, standard, bites-1: solved, 8 steps.

Ladder: not placed. Haiku was not tried.

### sideview: draw the missing side view

Idea: front and top view of a plate with six features (block, boss, ramp, hole, groove, pocket); draw the side view.

Runs:
- 8, cc-sonnet, standard, sideview-1: solved, 19 steps. It listed every object, read the text and typed the view.

Ladder: not placed. Haiku was not tried.

## Dropped

- **jigsaw** (cut pieces to be put back together). Run 7, cc-sonnet, standard: marked failed with 12 of 18 facts, but
  Sonnet was right to about 0.0002 mm. The grader did not join pieces of one straight edge that were only nearly in
  line. That was the grader's fault, not the model's; the lead fixed it on main. The template was removed before that
  and is not in the branch.
- **3D tasks**: the grader only sees flat shapes. Left for SolidCraft.
- **Longer crate plans or bigger rooms**: 31 moves is near the longest a 6 by 6 room gives. A bigger room would be
  hard by sheer length, which was ruled out.

## What Sonnet 5.6 can do: probe results

Each probe is one picture and one question, checked by eye for a fair picture. A control with no answer in the picture
came out 0 of 4, so nothing leaks. No call was void.

| Ability | Size | Right |
|---|---|---|
| Count cubes in an isometric stack | up to 6 by 5 columns, 111 cubes | 18 of 18 |
| Match holes on a plate seen from behind and turned | 8 and 14 holes | 24 of 24 |
| Which edges meet when a cube pattern is folded | 14 edges | 8 of 8 |
| Read exact sizes off a graph-paper sketch by counting | 8 to 14 numbers, also with no heavier lines | 24 of 24 |
| Same part or mirror image, 3D bent cube chains | 3 to 5 arms, 4 to 6 choices | 30 of 30 |
| Which parts must come out first (straight slides) | 10, 16 and 24 parts | 23 of 24 |
| Fewest moves to shuffle a crate out | 3 to 9 moves | 16 of 16 |
| Fewest moves to shuffle a crate out | 11 to 15 moves | 6 of 8 |
| Route tracks between terminal pairs, one proven way | 6 by 6 and 8 by 8 grids | 16 of 16 |

The only crack was the long crate shuffle as a single question. In the real task, with time to think, Sonnet solved
even 31 moves three times of three. A probe gives a quick answer; a task gives minutes of thinking. So a wrong probe
answer does not prove the task will be hard.

A probe of 14 to 24 moves was started and stopped before it gave answers, because making the pictures was too slow.

The probe scripts are not in the repo (they do not pass the lint rules). They are in
`C:\Users\benja\AppData\Local\Temp\claude\s\632835199363\scratchpad`: `iso_probe.py`, `turn_probe.py`, `grid_probe.py`,
`rot_probe.py`, `order_probe.py`, `shuffle_probe.py`, `route_probe.py`, `control_probe.py`. That folder can be cleared
by a reboot.

## Other things noticed

- Drawing a circle by two tangents and a radius with the mouse says "Invalid selection" while object snap is on,
  because the click snaps to a centre. With snap off (F3) it works. Not fixed; it is the app's behaviour.
- After the last merge the panel tasks were thrown away, because the corrected click map found a fixing hole under the
  strip above the command line. The view now leaves more room below the door, and both build again.

## State at hand-in

- `uv run pytest -q`: 33 passed. `ruff check`: clean. `mypy`: clean.
- All twelve tasks (two per template) were built in full after the last merge; the oracle is perfect on each.
- None of the files I was told not to change was changed by me; they changed only through merges of main.

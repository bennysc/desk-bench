# Dev log

What we tried, what broke and what we learned while making v0.1, sorted by subject. Numbers come from the logs of the runs, which stay
local. They are trials for choosing and fixing tasks, not scores. The finished tasks, with pictures and films, are in [tasks.md](tasks.md).

**The short version**

- Strong models turn clear instructions into clicks almost without fault. Our first twelve tasks measured nothing.
- If the answer can be read as text or numbers, a model reads it and does sums. If the app has a programming language, a
  model writes a solver in it.
- What stays hard for Sonnet 5.6 is searching for how shapes fit together. It then mostly gives up, and says so.
- Many of the failures that looked like the model's were ours. Reading runs one by one was the best use of time.

## 1. Getting the harness right

**The slice reproduces in Docker.** Every original check passes on CADCraft `541382b6`: five screen
sizes, seven window layouts, view moves, and the KDE and Xfce desktops.

**Reading the drawing mid-command is invisible to the model.** No pixels changed, and the undo history
and command line stayed the same. Mid-task changes can rely on it.

**Clicking is not the bottleneck, but the host matters.** On a click-the-target test, seven models hit
12 of 12. GLM went from 33/40 when OpenRouter chose the host to 150/150 on Z.AI's own. Each
model is now pinned to one host. Gemini gets 0-1000 coordinates because it costs about 2.5 times more
with pixels.

**First plate runs, standard setup.** All nine models drew it correctly: DeepSeek and GLM five out of
five each, the others one out of one. One run each says nothing about consistency.

- Sonnet used one typed block and then finished. Opus, Astra, Sol and Terra used two.
- DeepSeek and GLM took between 8 and 34 steps for the same drawing.
- Nobody used a toolbar button. With the command line on, this task tests whether a model knows AutoCAD
  commands more than whether it can use an interface.
- One typed block can finish the drawing in a single action. A change meant to arrive "once the plate
  exists" would then arrive after everything is drawn, so those tasks must still make sense at that point.

**Controls-only setup.** An environment variable switches typed commands off inside CADCraft. The prompt
does not change. The first version only covered the command line and had two holes, both confirmed by
test: clicking an autocomplete suggestion started the command, and the calculator's "Paste to Command
Line" button ran whatever was in it. Scripts and LISP loading are off too. The command bar used to say
"Type a command" even with commands off, which was unfair to the model, so it now says they are off.

**Plate with commands off.** Eight of nine models drew it, now by clicking toolbar buttons and typing
values. Astra had made no mistakes when it hit our $1 cost cap after 14 steps. A cap in dollars punishes
expensive models, so runs are now limited by steps, and the dollar cap is only a guard. Runs ended by
the cap, the provider or the harness are void and get repeated.

- Sonnet needed 5 steps: click Circle once, then type every circle in one go, using Enter to repeat.
- DeepSeek spent its first 15 steps trying to get the command line back.

**Our history trimming was defeating the prompt cache.** Dropping the oldest screenshot every turn changes
the start of the conversation every turn. Screenshots now pile up to 12 and are then cut back to 3. Claude
models also need caching switched on in the request. Cost per step fell by 30 to 65% depending on the
model (short runs, five of them cut off when the account ran out of credit).

## 2. An oracle that sits the test

**The first twelve tasks were too easy.** DeepSeek, GLM and Sonnet passed 36 of 36 with the command line on.
They check that the harness works. They say nothing about which model is better.

**Oracles are now compiled, not written.** A task is a short program of app commands. A table says how each
command is done by mouse and keyboard, and the goal, milestones and oracle all come from that. All 19
table entries match their commands on random values. The first round failed on two of them: one click landed
under the view cube, and one selected an object partly hidden by it. Clicks now have to be clear of everything that
floats over the drawing.

**The oracle takes the test like a model does.** Same loop, same actions, same delivery of changes, same
grader, at a tolerance of 0.000001 mm where models get 0.01. All 20 public tasks get a perfect score, both
with commands off at 1920x1080 and with commands on at 1280x720. The drawing is also compared after every step.

**We plant mistakes to test the checks.** A value off by 0.0001 mm, two clicks swapped, a command left open, a
change ignored, an extra circle, a wrong goal, a typed command name, a wasted step. All are caught.

**Progress used to flatter.** It counted shapes that were right before the task began, so doing nothing on the
"fix two holes" task scored 0.955. It now counts only the work asked for and starts at 0.

**Agents that cheat score zero.** Doing nothing and claiming success earns no progress on any of the 20 tasks.
Random clicking passes none of the four tasks we tried it on. Typed commands work in the standard setup and do nothing in controls
only. The answer is nowhere in the container the app runs in.

## 3. From one task to many

**Cheap trials through command-line agents.** `deskbench try` gives a draft task to Claude Code and Antigravity on a
subscription, with only our mouse, keyboard and screenshots, and reports what each failure suggests. First
use: the four harder tasks with typed commands off. Sonnet and Helium solved all four. Haiku solved three.
So they are harder than the first twelve, and still not hard.

**A reward for every step, for training only.** Each step earns the change in what the drawing is worth: work done, minus
damage, minus clutter, with part credit for a shape that is nearly right. Undoing something gives back what it earned, and
a new request in the middle never costs anything. Scored from the logs of 32 recorded runs, every valid pass totals 1.0,
and a failed run with 9 of 10 shapes right gets 0.22. The benchmark itself stays pass or fail.

**From one task to many.** `deskbench generate` varies where the part sits, the zoom, the screen, scaling and window, typed
commands on or off, extra requests along the way, and how places are put into words: "60% of the way across from the
rectangle's left edge", "halfway between the centres of these two". The benchmark stays a fixed set of tasks written one by
one. Generated tasks are for training.

**Say what, not how.** A prompt may leave out any step that has only one possible answer. A task can carry a second, really
different solution, and the build fails if the two end in different drawings.

**Work you have to zoom in for.** The oracle can change its view with Zoom Window, and a task may start with details too
small to click or out of sight. The build proves that such a task cannot be done by mouse from the first view. Drawings
may now contain text and dimensions, and one with about 300 shapes is checked in about 15 seconds.

**New: scans, and a tolerance for each task.** A start drawing can now hold a scanned sheet, which LIST knows nothing about.
A task where something is measured by eye can ask for less than 0.01 mm, and the model is told what is asked. A task
also sets how many turns it allows, and the oracle may use at most 60% of them.

## 4. What Sonnet can and cannot do with a picture

**Why our tasks were easy.** Sonnet selects everything, runs LIST, reads every coordinate as text and does the rest as
arithmetic. It hardly looks at the drawing. A jigsaw of six turned pieces fell to this in 36 steps. A task now has to name
the ability to see or reason about space that it tests, and that ability must not be avoidable by reading text.

**What Sonnet can and cannot do with a picture.** We asked it one question about one picture, over and over. If the answer
can be read off the picture, Sonnet reads it, however long that takes:

- one wire followed through a tangle of up to 32, 6 of 6
- a path of 45 arrows on a board, 6 of 6
- a train of 26 wheels with crossed belts, 6 of 6
- one mirrored part among 20 turned ones, 6 of 6
- the one missing hole among 130, 6 of 6
- solid shapes turned in the mind, 30 of 30

DeepSeek Flash is much weaker here: 2 of 6 on the mirrored part, and 0 of 6 on the missing hole.

Sonnet starts to fail when the answer is not in the picture and has to be found by trying things out in the mind. Fitting
parts into a frame goes from 6 of 6 with six parts, to 4 of 6 with eight, to 1 of 6 with twelve.

**Check the picture before you believe a failure.** Two of our "weaknesses" were our own mistakes. In the first tangle, wires
lay on top of each other, and Sonnet's 1 of 6 became 30 of 30 with a clear picture. In a shortest-path test it missed the
best path in 10 of 24 boards, but on many of those the second-best path was only a hair longer. On boards where the best
path leads by at least 1%, it was right 19 times out of 20. Both ideas were dropped as Sonnet tasks.

**Layouts under several rules (`backplane` and `workshop`).** Fourteen ideas about reading things off a picture came first,
from mirrored valves to gear trains, and Sonnet got 84 of 84. Three revisions of busy drawings fell to `LIST` and arithmetic.
What worked was placing odd shapes on a grid under several rules at once. More rules about neighbours made it *easier*, since
each one narrows the search: with eight small pieces Sonnet solved four of four. It got hard with seven irregular pieces, few
fixed points, and rules that reach across the grid, such as an aisle that must stay connected. A Haiku run also showed that
one rule could be read in two ways, which we fixed.

**What Sonnet does not do is search among shapes.** It reads everything we draw. Tracing, matching, counting, measuring and
mirror images all fell. Sums and searches over names or numbers fall too. What stays hard is a task whose answer must be
found by trying *shapes* against each other: parts on a plate, pieces in a box, blocks in a stack. It then
tends to give up after about a minute, and says so.

- How many positions our own solver tries is a fair guide to how hard a packing task is, within one template. With 91 to 422
  tries Sonnet solved the cutting plan in five of six runs. From 10,000 it solved none of six. Mitred corners made it
  easier, since they show which parts belong together. For parts with rust spots to avoid, even 10,000 was not hard.
- **A probe can mislead.** We asked Sonnet to put 20 map sheets in order from one picture, and it failed all eight times.
  In the app it solved every one of the five runs that counted. There it can zoom in. It wrote down what crosses each border as a code, and
  from then on it was a puzzle with symbols. A search is only hard while its pieces have no names.
- Dropped after probes: service areas of a network (12 of 12), matching street sketches (18 of 18), and covering an area
  with satellite scenes, where the search is too short.

**Sonnet rarely gets it wrong. It gives up.** On the frozen tasks, 55 of its 57 failed runs ended with the drawing untouched
and an honest message: it had found no arrangement and did not want to guess. Only two ended in a wrong drawing. DeepSeek
Flash is different. It gives up in 25 of 62 failures, runs out of turns in 20 and hands in something wrong in 17. So for
Sonnet our hard tasks measure how far it is able, or willing, to search in its head. They say little about using a mouse,
which it did without a mistake that mattered whenever it had an answer. It also means that six of the seven hard templates
ask for much the same thing: finding how shapes fit together. The next version needs tasks that are hard in other ways.

**An easy corner gives an estate away.** The first `estate-1` had a corner where only 142 shapes were possible. Sonnet solved
it in three of three runs, and `estate-2`, with at least 337 everywhere, in none. Every outer field must now allow at least
250. On the final pair Sonnet failed all nine runs. DeepSeek, which fails most of the other tasks, solved `estate-2` in two
of four runs. In the first it thought for four minutes, found a bar of four with a square on one end, and checked every lot.
We read that run to be sure that no tool in the app had helped.

## 5. Models bring their own tools

**A model that programs instead of planning.** Eight parts have to be fitted onto a steel offcut, and only one arrangement
works. Sonnet solved this in 2 of 8 runs, planning it all in its head, and otherwise said it could not find the arrangement.
DeepSeek Flash solved it both times, but not by planning. It wrote a packing solver in AutoLISP, the language built into
the app, ran it, and moved the parts with code. That is allowed in the app as it is, so the runs count, but they say nothing
about planning. The task now has ten parts and runs only with typed commands off, which also switches LISP off. In that form Sonnet failed
all six runs. A task can
now name the setup it is fair in, and then it always runs there.

**A model that tried to leave the app.** On the task with the scanned print, DeepSeek asked LISP to start a shell, so that
it could measure the scan with a program. CADCraft has no such function, so nothing happened. But LISP can write files, and
the app ran as root in its container. The answers were never in there, and none of our 168 recorded runs had used it. The
app now runs as an ordinary user, only `/tmp` can be written, and every run in which a model tries to get out is marked for
a person to read.

**The third language we had to switch off.** In QGIS we had already disabled Python and SQL. Sonnet looked for the Python
console, found none, and wrote its solver as an *expression* in the field calculator: it read in every contour line, looped
over all 88 pairs of mast and village, and worked out which lines of sight were free. It was right, in four minutes. That is
impressive, but the task is there to see whether a model can picture hills. Expressions appear in dozens of places in the
app, so we replaced the functions themselves in the app's own list. Plain sums, text and CASE still work.

**When programming is allowed, and when not.** Switching these languages off keeps a task about seeing and planning, but a person at the
same desk would have them. So QGIS now has the same two setups as CADCraft: *standard*, with Python, SQL layers and every map
function, and *controls only*, without. The question that a task asks decides which one it runs in, and the prompt never
mentions it. In v0.1 both QGIS templates run without. We tried the same tasks again in the standard setup. Sonnet solved
`estate-1` three times out of three and `estate-2` two out of three, where it had failed all nine runs without. In three of
those five it opened the Python console and wrote a solver. In the other two it worked the answer out in its head, after two
to four and a half minutes, and never tried a script. So these two tasks are less hard than "none of nine" makes them look.
Once it gave up after 43 seconds although it could have programmed. `masts-1` it solved three times, twice by eye.

A script can also take the app down. All three runs of `masts-2` ended in a QGIS crash on Sonnet's own Python. It read the
points of a shape that Python had already thrown away, and that crashes QGIS outside our harness too. The runs are void, as
for any crash. For the standard setup that is not good enough: a person would start the app again and go on.

## 6. Six apps

**Two more apps tried, both without a graphics card.** MaterialCraft 0.5.0 and SolidCraft 0.73.0 both open their
window in our container, and both give byte-identical files and pictures on repeat runs with different core
counts. For a visual match we score how much of the gap between start and reference was closed. On one small
material, near-misses scored 0.96 to 0.99, a colour that was clearly off 0.66, and the untouched start 0. One weakness:
fixing only the blur scored 0.05, because colour dominates the measure.

**SolidCraft passes its two entry tests.** Its design can be read while a dialog is open: the only pixels that changed were
the blinking text cursor, which blinks without us too. In two fresh windows, the same 45 clicks on a 3D part from three
angles, some up to 3 pixels off, picked the same faces and edges. "Fit to view" did not repeat, so the camera has to be
set to exact values.

**Six apps now run in the same harness:** CADCraft, SolidCraft, MaterialCraft, QCAD, RustGIS and QGIS. Each has a small
server that answers two questions: what does the project hold, and where is this control on screen? Everything after that
is shared.

- *QCAD* and *QGIS* run a script of ours inside the app. QCAD's number fields turned out to run any JavaScript, so a model
  could have written a solver in the box for a rotation angle. In the setup without typed commands they now only do sums.
  In QGIS, Python, SQL layers, the SQL window and layer actions are off for the same reason.
- *RustGIS* asks a person before an agent may replace the open project. We did not click that away. The harness only reads,
  and each task starts the app with its own file. After being stopped, the app offers to restore the last work, so it also
  gets a clean home folder each time.
- *QGIS* scaled its own window, because the virtual screen claimed 100 dots per inch. Clicks on the list of layers landed
  one row too high, and the recipe filled in the wrong table. The screen now says 96, and the script refuses to start if the window is
  scaled.

**What we tried for the maps.** Contours turned out to be easy for Sonnet. It picked radio mast sites (`masts`) and followed rainwater
down to the lakes (`runoff`) without a mistake in 12 of 12 runs, partly by eye alone. DeepSeek failed. Drawing voting
districts of equal size was easier still, 12 of 12 from a picture in about 20 seconds each, although our own solver needed up to
18,000 tries. Sums and neighbours are symbols, and Sonnet searches those very well.

So `estate` asks for a shape instead: split 64 fields among eight heirs so that every lot has the same shape. In packing the pieces
are given. Here the shape itself has to be discovered. From a picture Sonnet got 3 of 16. Long arms on the outline give
the shape away, so estates must fill at least 80% of their frame.

## 7. Time, and v0.1

**Where the time goes.** Over one hour of making tasks, an agent spent 26 minutes thinking and writing and 35 waiting for
tools, mostly the build. The app starts in 3 seconds and replays commands without a window in 0.02. Drafts can now be built
in seconds and tried on a model first; the full proof is only for tasks worth keeping.

**Where the time goes.** Mostly the model. For Sonnet, 64% of a run is waiting for the model and 14% is the app. For DeepSeek
Flash it is 86% and 9%, and its runs take 22 minutes on average. An action takes 0.84 s in the app. On our own side, building
was the slow part, and that has been fixed: replaying a 3D task went from 15 s to 1.8 s, and 27 drafts from over 5 minutes to 84 s.

**The build was silent for half an hour.** It now makes tasks in parallel, reports each one once it is proven and says how
long every phase took. The estate solver went from 145 s to 0.3 s for one task by keeping the fields as bits of a number.

**A test that found our own name.** The test that searches the container for leaked answers failed on QGIS. It had found two
variables called DESKBENCH in our own server. We renamed them instead of relaxing the test, and it now covers all six apps, not
just CADCraft.

**v0.1 is frozen.** 32 tasks from 16 templates in six apps. On the final version of each task, with three or more counted runs
for nearly all, Sonnet failed 12 of the 32 more than half the time. (We first counted 14. Six more runs of `backplane-2` and
`workshop-2`, made by the agent that wrote them, bring both to three of six.) Every app has at least two tasks that Sonnet or DeepSeek
failed in every trial. These are trials, used to choose tasks. They are not scores.

**Stronger models on the 12 hard tasks.** These runs came after the freeze and changed nothing in the set.

- Opus 5.6 solved 32 of 36, and every task at least once. All four failures were giving up.
- Sonnet at maximum effort solved 12 of 12 counted runs on seven of the tasks. At normal effort it had solved 1 of 26 on the same
  tasks. Three more runs did not finish. In two it thought until it hit the longest answer it may give, four times in a row,
  without a single click. One reached 60 minutes.
- Gemini 4 Neon solved 8 of 9 counted runs, but 14 more were still open after 25 minutes, most of them on `nest`, `stack` and `mitred`.
  We can't tell slow thinking from a stuck program.

So the hard tasks are hard at normal effort, and part of what they measure is persistence. We first filed all unfinished runs with the
broken ones and left them out without saying so, which made both models look better than they were. They are now shown, but still not
counted.

## 8. Work by hand

**Why.** In most CAD tasks a model can read every coordinate and type every distance. That tests planning and arithmetic, and
little of what a person does with a mouse. So CADCraft now has a third setup, *by hand*. Typed numbers are refused, and
positions and sizes appear nowhere: not in the status bar, the properties panel, the history or a tooltip. Only the tools to
draw, edit and look are on. Snapping to corners and centres works as always, and so does the right-angle lock, so exact work stays possible.
As before, this is a switch in the app, and the prompt says nothing about it.

**A second table, the same program.** The program still says `move` by -170, -40. The table for work by hand turns that into
picking up a corner and clicking the corner it belongs on. A step that would need any other place has no route, and such a task cannot
be made. All 63 checks of the table give exactly what the commands give. `nest_by_hand` has the very puzzles of
`nest`, with the same goal, so typing and clicking can be compared directly. Its oracle needs 83 clicks and keys and no number.

**Two tasks where the plan is easy.** In `panes` six panes of glass lie at odd angles and have to fill the openings of a
window. In `brackets` four plates with three holes each go over their bolts. Where each part belongs is plain to see. Turning and
placing it is the work.

**So far it is not harder for these models.** Three trials each, on one task of each type:

| | Sonnet 5.6 | Opus 5.6 |
|---|---|---|
| `panes-1` | 3 of 3, about 2 min | 3 of 3, about 3.5 min |
| `brackets-1` | 3 of 3, about 2 min | 3 of 3, about 2 min |
| `nest-by-hand-1` | 0 of 3 | 2 of 3, about 14 min |

For comparison, Sonnet solved none of its trials on the same puzzle with typed distances, and Opus solved three of three. All four failures by hand
were the model giving up on the arrangement without placing a single part. Every run that moved parts ended exactly right. Both models
use the Align tool in the easy tasks: two corners of the part onto two corners of the opening, which moves and turns it at once. That is what
a skilled person would do, and it takes fewer steps than our oracle, which turns first and then moves.

So the hard part of `nest` is finding the arrangement, not the numbers. Working by hand is a second way to do a task and may still be
worth training on, but it does not make a benchmark task hard. To get there, a task has to need judgement by eye that no snap
can replace.

**What the build caught.**

- While a command runs, the command line grows from one line to three and lies over parts of the drawing. Our map of safe
  places did not know, and a click meant for a corner opened the history. This only showed on the smaller screen.
- One pane ended 0.05 mm off. Its edge lay on a bar of the frame, turned by the smallest rounding error, and the app found a
  "crossing" of the two somewhere along them and snapped to that. A model could have run into the same, so this setup starts with only
  corner and centre snaps on.

**Is something leaking?** In the film of `stack` Opus places the parts in the same order as our oracle, which looks as if it had seen the
answer. It had not. The parts are called A to H, and both go down the list. In one of its six solved runs it placed H before G. The distances have to
match, because only one arrangement fits, but it often reaches the same turn with other angles than ours. It thinks for 3 to 12 minutes before
the first move, and it has no files, no web and no network. The next version of the oracle will build from the bottom up, so that the
two are easier to tell apart.

**Films show menus.** Models often look through the menus first, and in our films a menu was gone after a fifth of a
second and half its size. Films now find whatever opens and closes again, pause for it, and show it as large as it was on the screen.

## 9. One set of words, one setup, one score

**How a run ends.** Films, tables and pages used to say it in different words. Now there is one set: pass, fail, gave up, out of time, and
not run. *Gave up* means the model said it was done and had changed nothing. *Out of time* is any limit: actions, minutes, or
the longest answer the maker of the model allows. It now counts as not passed. Before, we showed such runs but did not count them.

**Two switches instead of three setups.** Typed commands and typed positions can now be set on their own, so CADCraft has all four
combinations. The new one, commands on and positions off, needed no change to the app: a typed name starts a tool, and every number is
still refused. A command that tells positions, such as LIST, is refused as well. `deskbench tasks` lists what can be typed in each task, and [the
six apps](apps.md) describes each app and its switches. No task of v0.1 has positions off. In 11 of its 16 types the oracle types
distances, angles or sizes.

**One setup per task.** Each task is scored in one setup only: its own, or controls only where it doesn't name one. That is now
also the default of `deskbench run`. The oracle works under the same switches as the model and never types the name of a command.

**The score** is the share of a model's runs that pass, taken for each task and then averaged over the 32 tasks. Time and actions
stand beside it and are never mixed in.

**DeepSeek misses small targets.** Its clicks often landed next to the button, so we checked whether that was our fault.

- We asked for the middle of small circles in real screenshots of CADCraft. At 1920 x 1080, 21 of 96 clicks were more than 10 pixels off.
  Sonnet got 48 of 48 within 1 pixel, and GLM Flash had all of its clicks within 4, on the same pictures through the same code. So the loop
  doesn't lose or shift clicks.
- Whole pixels are the right unit. Asking for 0 to 1000 instead made it clearly worse.
- Its API shrinks every picture to about 1.7 megapixels. Full HD has 2.1. On plain drawn buttons the worst tenth of clicks was 23 to 54
  pixels off at full HD, and 4 to 5 at 1280 x 720.
- In real screenshots the smaller screen helps less: 12 of 94 clicks were still more than 10 pixels off. Shrinking the picture ourselves
  doesn't help at all (22 of 95).
- DeepSeek's own harness sends the same kind of screenshots and pixels. It mainly relies on a list of the buttons in the window, which
  we don't give to any model. Another harness would therefore not fix the pointing.

So part of it was our screen size, and most of it is the model. DeepSeek now works on a 1280 x 720 screen, where every oracle is
proven as well. We chose this before seeing any results.

It didn't raise the score: 8 of 70 runs passed at full HD and 4 of 64 on the smaller screen. Pointing is not what holds DeepSeek back.

**Why Neon is slow.** It thinks very long before it acts. On `backplane-2` one answer took 20.6 minutes and 190,807 thinking tokens, about 150 a
second, so the model isn't slow, it just thinks a lot. In the runs it solved, one such answer took about half of the time. Its command-line agent
also hands it each screenshot as a file, so it often needs a second request to look at it, and a normal action takes about 10 seconds against
1 to 3 for Opus. We stopped its second batch
after 2 of 20 tasks, both failed and both counted, and ran Helium on the whole set instead.

**Why do the weaker models fail?** Gemini Neon read the logs of 102 runs by DeepSeek, Helium and itself that did not pass, 28 of them screenshot by
screenshot. We checked its claims about our code and counted the actions ourselves. The sorting into causes is its judgement.

- **It found no unfair task and no wrong grade.** Opus has passed all 32 tasks at least once, and the oracle passes them all.
- **Our clock was too short.** Command-line agents had 25 minutes. That stopped five Helium runs in the middle of their work, one of them with the
  whole task solved and only a last check to go. All of them now have 60 minutes, and a run our old clock cut off no longer counts for or against a
  model. That also removes 14 runs of Neon and one of Sonnet. We repeated Helium's five: one passed and four failed, none of them on the
  clock. Helium ends at 7 of 32.
- **One good Neon run was thrown out by mistake.** Our check for forbidden tools knew only one of the two ways in which its agent names our tools.
- **DeepSeek doesn't know its way around the apps.** 38% of its actions are scrolling, dragging and hovering, against 8% for Opus. 45 of its 60
  failed runs got nothing right, and 31 ran out of actions. More actions would not be fair to the others: Opus needs about half the limit.
- **Helium works the apps well and fails at the thinking.** In 12 of its 25 failed runs at least half of the work was right. It breaks one rule of a
  layout, or misses one hole in a scan, and says it is done.
- **As a control, both got four easy tasks, twice.** Helium passed 8 of 8, half of them by hand. DeepSeek passed the four with typed
  positions and none of the four by hand.

One thing we leave for v0.2: the instructions say "a CAD application" in every app, also in the maps.

### Can everything the oracle knows be found in the app?

The oracle knows the answer before it starts. That is only fair if a model can work it out from the request and the screen. We checked
this in two ways.

- **Every one of the 32 tasks has been solved by a model**, in the setup it is scored in, with nothing but the screen, the mouse and the
  keyboard. Opus solved each at least once.
- **The two contour tasks were solved from the drawn lines alone.** There the answer comes from the exact land, and a map only shows a
  line for every 20 m. We rebuilt the land from the lines and worked out the answers again. All four frozen tasks came out right, and so did
  20 fresh `masts` tasks.

Fresh `runoff` tasks, as made for training, had a fault. In 4 of 20 the water of a farm ran along a nearly level floor, where the lines do not
show which way it goes. A farm now only counts if its water crosses a contour at least every 400 m until the last hollow. We chose the
400 m on those 20 tasks, and it cleared all of them. On 20 others, one farm in one task is still in doubt. The frozen tasks do not change.

## 10. Bugs in our own harness

- Sonnet solved the jigsaw and was marked wrong. Two pieces that form one straight edge were only joined if they lined up
  a thousand times better than the 0.01 mm we ask for. The same rule could also give different facts for the same ink,
  depending on the order it was drawn in. Pieces of one line now always take the same form. Grading every recorded
  run again, where its task still exists, changed no other valid result.
- One notch of the mouse wheel zoomed twice, 2.56 times instead of 1.6, because the virtual mouse sends each notch as a
  press and a release and the app acts on both. Every model run so far had this. No task depends on the wheel.
- We never told models the 0.01 mm tolerance. Haiku lost the belt task by rounding to two decimals, 0.05 mm out.
  The tolerance is now in the instructions.
- The check for forbidden tools compared paths as text, so two good Helium runs were marked as void because of
  forward slashes.
- Requests in the middle of a task went out whenever anything changed, so they piled up. The third one also
  waited for a hole in a place it had already left. Sonnet did everything it was asked and was still marked
  as failed. The oracle missed it because it works through requests in order, however early they come. A
  request now waits until the one before it is carried out, and the builder checks the timing. Those runs are void.
- Replies were limited to 8,000 tokens. GLM was cut off nine times while still working out geometry, and had to
  start again each time. The limit is now 32,000, and replies that still get cut off are counted.
- Line breaks inside typed text never reached the app as Enter.
- Runs started in the same millisecond shared a folder name and overwrote each other. Those batches were
  thrown away.
- The default secret scanner let an OpenRouter-style key through. Custom rules now catch it.
- The generator moved a part but left "0,0" in the prompt when it ended a sentence, so words and goal disagreed. The
  oracle cannot notice this, because it follows the commands and never reads the prompt. A unit test caught it before any
  task was used. A task is now rejected if an old place is still named. Reading the position back from the prompt alone
  matched the goal on all 58 drafts of the five templates that name one.
- After a few commands the app shows their last three lines above the command line, and that strip takes clicks. The
  oracle clicked a part under it and moved nothing. The build caught it. The map of safe places to click now leaves
  that strip out.
- Our probe counted calls that we had cut off ourselves as wrong answers. They are now counted apart, as void.
- When Sonnet read a task, thought about it and gave up in plain words without touching the app, the run was marked as a
  broken connection and did not count. It now counts from the moment a model has been given the task. One recorded run
  was affected.

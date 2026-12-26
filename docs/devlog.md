# Dev log

Raw notes, newest last. Numbers come from the logs in `runs/`, which stay local.

## 2026-12-26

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

### Bugs in our own harness
- Line breaks inside typed text never reached the app as Enter.
- Runs started in the same millisecond shared a folder name and overwrote each other. Those batches were
  thrown away.
- The default secret scanner let an OpenRouter-style key through. Custom rules now catch it.

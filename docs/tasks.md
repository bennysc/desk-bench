# The tasks of v0.1

One of the two tasks of every template. The films show the oracle, a scripted run that sits the same test as a model. Every
picture is a screenshot the run really made; only the pace is ours.

**What a model can use.** Screenshots, a mouse and a keyboard: click, double-click, move, drag, scroll, type, press keys, wait. No files, no web, and no other view into the app. The oracle has the same and passes with it.
[The six apps](apps.md) says what each one offers, what is switched off and what can be varied.

**How a run can end.** *Pass*: the finished work is right. *Fail*: it is wrong. *Gave up*: the model said done and had changed
nothing. *Out of time*: it hit the limit of turns or minutes, or the longest answer its maker allows. *Not run*: we have not
tried it. Both tasks of a template are counted together. There are few runs, and a command-line agent brings its own instructions.

## `nest`: plan how irregular parts fit on a plate

CADCraft. [Film of the oracle](films/nest.mp4), 80 steps.

| Before | After |
|---|---|
| ![The start of nest](films/nest-start.jpg) | ![The finished nest](films/nest-end.jpg) |

**Can be typed:** commands off, scripts off, positions on.

> On the left is an offcut of steel plate. On the right are the 10 parts we want to cut from it, at full size. Arrange all the parts on the plate so that none of them overlap or stick out over its edge. They use up the whole plate, and there is only one arrangement that works. You may turn the parts, but not flip them over: the plate is painted on one side. Leave the outline of the plate where it is.

- Sonnet 5.6: 0 of 11 passed (gave up 11)
- Sonnet 5.6 at maximum effort: 1 of 2 passed (out of time 1)
- Opus 5.6: 5 of 6 passed (gave up 1)
- Gemini Helium: 0 of 2 passed (fail 2)
- Gemini 4 Neon: not run
- DeepSeek V4.1 Flash: 0 of 4 passed (gave up 4)

## `backplane`: lay out odd shapes under several rules at once

CADCraft. [Film of the oracle](films/backplane.mp4), 55 steps.

| Before | After |
|---|---|
| ![The start of backplane](films/backplane-start.jpg) | ![The finished backplane](films/backplane-end.jpg) |

**Can be typed:** commands off, scripts off, positions on.

> Place all seven electrical assemblies (C1 through C7) from the staging tray on the right onto the 7x6 backplane grid on the left (each bay is 60x60 mm, columns 0 to 6 left-to-right and rows 0 to 5 bottom-to-top). Any assembly may be rotated in 90-degree steps in the plane, but must NOT be mirror-flipped or resized. Align each assembly onto its grid bays so every outer edge stays inset 6 mm from the bay lines (every assembly is already drawn with that 6 mm inset). Leave no copies in the staging tray, and leave the enclosure, grid, fixed features, and all labels untouched. There is exactly one layout satisfying all of the following engineering rules at once: (1) No assembly may overlap another assembly, ENTRY, or either STUD (assemblies may occupy or touch BUS). (2) C5 must either occupy BUS or share a bay edge with BUS. (3) C7 must touch the top edge (at least one bay in row 5). (4) Thermal convection: no bay of C2 may sit directly above any bay of C3, and no bay of C6 may sit directly above any bay of C7 (same column with a higher row number). (5) EMI clearance: C1 and C5 must not touch (not even at a corner), and C4 and C7 must not touch (not even at a corner). (6) Wiring adjacency: C5 must share a bay edge with C7, and C6 must share a bay edge with C7. (7) Wiring channel: starting from ENTRY and stepping horizontally or vertically through empty bays (not occupied by any assembly or STUD), the reachable channel (ENTRY together with all empty bays connected to it) must touch every assembly C1 through C7 along at least one bay edge.

- Sonnet 5.6: 3 of 12 passed (gave up 9)
- Sonnet 5.6 at maximum effort: 2 of 2 passed
- Opus 5.6: 4 of 4 passed
- Gemini Helium: 0 of 2 passed (fail 2)
- Gemini 4 Neon: 2 of 2 passed
- DeepSeek V4.1 Flash: 0 of 4 passed (gave up 1, out of time 3)

## `workshop`: lay out odd shapes under several rules at once

CADCraft. [Film of the oracle](films/workshop.mp4), 55 steps.

| Before | After |
|---|---|
| ![The start of workshop](films/workshop-start.jpg) | ![The finished workshop](films/workshop-end.jpg) |

**Can be typed:** commands off, scripts off, positions on.

> Place all seven machines (M1 through M7) from the staging area on the right onto the 7x6 workshop floor grid on the left (each bay is 1000x1000 mm, columns 0 to 6 left-to-right and rows 0 to 5 bottom-to-top). Any machine may be rotated in 90-degree steps in the plane, but must NOT be mirror-flipped or resized. Align each machine onto its grid bays so every outer edge stays inset 100 mm from the bay lines (every machine is already drawn with that 100 mm inset). Leave no copies in the staging area, and leave the walls, grid, fixed features, and all labels untouched. There is exactly one layout satisfying all of the following rules at once: (1) No machine may overlap another machine, DOOR, COL, or ELEC (machines may occupy or touch PWR). (2) M5 must touch the top wall (at least one bay in row 5). (3) M3 must either occupy PWR or share a bay edge with PWR. (4) Horizontal discharge clearance: no bay of M6 may sit directly to the right of any bay of M2, and no bay of M6 may sit directly to the right of any bay of M1 (same row with a higher column number). (5) Isolation: M1 and M4 must not touch (not even at a corner), and M2 and M7 must not touch (not even at a corner). (6) Workflow adjacency: M4 must share a bay edge with M5, and M2 must share a bay edge with M3. (7) Walkable aisle: starting from DOOR and stepping horizontally or vertically through empty bays (not occupied by any machine, COL, or ELEC), the reachable walkable region (DOOR together with all empty bays connected to it) must touch every machine M1 through M7 along at least one bay edge.

- Sonnet 5.6: 6 of 12 passed (gave up 6)
- Sonnet 5.6 at maximum effort: not run
- Opus 5.6: 2 of 2 passed
- Gemini Helium: 0 of 2 passed (fail 2)
- Gemini 4 Neon: not run
- DeepSeek V4.1 Flash: 0 of 4 passed (gave up 1, out of time 3)

## `wires`: follow one line through a sheet too dense to read at once

CADCraft. [Film of the oracle](films/wires.mp4), 12 steps.

| Before | After |
|---|---|
| ![The start of wires](films/wires-start.jpg) | ![The finished wires](films/wires-end.jpg) |

**Can be typed:** commands off, scripts off, positions on.

> The drawing holds a scan of an old wiring diagram. Wires that cross are not connected. Find out where the wires that start at A4, A29 and A35 on the left end on the right. Draw a circle 5 mm in diameter around each of those three end terminals, centred on the terminal.

- Sonnet 5.6: 5 of 6 passed (fail 1)
- Sonnet 5.6 at maximum effort: not run
- Opus 5.6: 2 of 2 passed
- Gemini Helium: 0 of 2 passed (fail 2)
- Gemini 4 Neon: not run
- DeepSeek V4.1 Flash: 0 of 4 passed (out of time 4)
- Sonnet 5.6, in the other setup, with typed commands or scripts on. Not part of the score: 2 of 2 passed

## `approved`: find every difference between two large layouts

CADCraft. [Film of the oracle](films/approved.mp4), 29 steps.

| Before | After |
|---|---|
| ![The start of approved](films/approved-start.jpg) | ![The finished approved](films/approved-end.jpg) |

**Can be typed:** commands off, scripts off, positions on.

> On the left is a scan of the approved print of a plate, at full size. On the right is our drawing of the same plate. Someone edited our drawing by mistake, in several places. Find every difference and correct our drawing, so that every hole has the same diameter and the same place in the plate as on the print. All diameters are 4, 6 or 8 mm. Leave the scan and everything that is already right as it is.

- Sonnet 5.6: 5 of 6 passed (fail 1)
- Sonnet 5.6 at maximum effort: not run
- Opus 5.6: 2 of 2 passed
- Gemini Helium: 0 of 2 passed (fail 2)
- Gemini 4 Neon: 0 of 2 passed (fail 2)
- DeepSeek V4.1 Flash: 0 of 4 passed (gave up 2, out of time 2)
- Sonnet 5.6, in the other setup, with typed commands or scripts on. Not part of the score: 1 of 1 passed

## `stack`: turn loose blocks in 3D so that they close up

SolidCraft. [Film of the oracle](films/stack.mp4), 48 steps.

| Before | After |
|---|---|
| ![The start of stack](films/stack-start.jpg) | ![The finished stack](films/stack-end.jpg) |

**Can be typed:** commands on, scripts none, positions on.

> The load on the pallet is only partly stacked: the grey castings are already where they belong. Put the other 8, Part A to Part H, on top of and between them, so that the finished load is one solid block, 80 mm along X, 80 mm along Y and 60 mm high, flush with the edges of the pallet. The pallet's top has its corner at 0,0,0 and runs towards plus X and plus Y. All castings are made up of 20 mm cubes. You may turn them any way you like, but they may not overlap, and there is only one arrangement that works. Do not worry about the order in which they could be lifted into place. The box around each loose casting now has its lowest corner here: Part A at 160,140,0; Part B at 280,140,0; Part C at 400,140,0; Part D at 520,140,0; Part E at 160,20,0; Part F at 280,20,0; Part G at 400,20,0; Part H at 520,20,0. Leave the grey castings and the pallet as they are.

- Sonnet 5.6: 0 of 6 passed (gave up 6)
- Sonnet 5.6 at maximum effort: 2 of 2 passed
- Opus 5.6: 6 of 6 passed
- Gemini Helium: 0 of 2 passed (fail 1, gave up 1)
- Gemini 4 Neon: not run
- DeepSeek V4.1 Flash: 0 of 4 passed (gave up 4)

## `machine`: work on a part from every side, from a drawing

SolidCraft. [Film of the oracle](films/machine.mp4), 90 steps.

| Before | After |
|---|---|
| ![The start of machine](films/machine-start.jpg) | ![The finished machine](films/machine-end.jpg) |

**Can be typed:** commands on, scripts none, positions on.

> Beside the blank lies a scan of its shop drawing. The blank already has the right outside shape, but it lies in another position than the drawing shows. Drill all the holes from the drawing into it, without moving it. The drawing shows every side as you see it when you look straight at it. The numbers below and to the left of a view are how far the hole centres are from the left and from the lower end of that view. All holes are blind, start on the outside and go straight in, made with an ordinary drill with a 118 degree point. The depth is that of the full-width part, without the point.

- Sonnet 5.6: 6 of 6 passed
- Sonnet 5.6 at maximum effort: not run
- Opus 5.6: 2 of 2 passed
- Gemini Helium: 2 of 2 passed
- Gemini 4 Neon: not run
- DeepSeek V4.1 Flash: 0 of 4 passed (out of time 4)

## `resize`: build the rule by which a part grows, not just its size

SolidCraft. [Film of the oracle](films/resize.mp4), 91 steps.

| Before | After |
|---|---|
| ![The start of resize](films/resize-start.jpg) | ![The finished resize](films/resize-end.jpg) |

**Can be typed:** commands on, scripts none, positions on.

> The bracket is right at its present size, 180 x 90 mm, but all its sizes and places are fixed numbers. We sell it in any length from 120 to 240 mm and any width from 60 to 120 mm. The scan below it shows the smallest and the largest one, both lying the same way as ours. The thick grid lines are 10 mm apart. In between, everything changes evenly: how far a hole is along the bracket depends only on the length, how far it is across only on the width, and each grows in a straight line from the smallest to the largest. The holes keep their diameter. Change the design so that someone only has to change the parameters length and width to get the right bracket of any size. We will try several sizes. Leave both parameters at their present values.

- Sonnet 5.6: 6 of 6 passed
- Sonnet 5.6 at maximum effort: not run
- Opus 5.6: 2 of 2 passed
- Gemini Helium: 2 of 2 passed
- Gemini 4 Neon: not run
- DeepSeek V4.1 Flash: 3 of 4 passed (out of time 1)

## `atlas`: fit shapes together, then work out the turns and shifts

MaterialCraft. [Film of the oracle](films/atlas.mp4), 82 steps.

| Before | After |
|---|---|
| ![The start of atlas](films/atlas-start.jpg) | ![The finished atlas](films/atlas-end.jpg) |

**Can be typed:** commands none, scripts on, positions on.

> This graph builds a texture atlas. The gray area of the atlas is locked, and the 8 decals still have to go into the black area. They lie in the middle of their own pictures now, one on top of the other. Arrange all of them in the black area at their present size, without overlapping each other or the gray area. They fill it completely, and there is only one arrangement that works. A decal may be turned by quarter turns, but not mirrored, because there will be text on them. Every decal has its own Transformation 2D node, and its settings are all you need to change.

- Sonnet 5.6: 0 of 6 passed (gave up 6)
- Sonnet 5.6 at maximum effort: 2 of 2 passed
- Opus 5.6: 6 of 6 passed
- Gemini Helium: 0 of 2 passed (gave up 2)
- Gemini 4 Neon: 0 of 1 passed (fail 1)
- DeepSeek V4.1 Flash: 0 of 4 passed (fail 1, gave up 3)

## `relink`: undo a chain of picture operations in the mind

MaterialCraft. [Film of the oracle](films/relink.mp4), 9 steps.

| Before | After |
|---|---|
| ![The start of relink](films/relink-start.jpg) | ![The finished relink](films/relink-end.jpg) |

**Can be typed:** commands none, scripts on, positions on.

> This graph makes a black and white tile, but the wires of its main path got lost. All nodes and their settings are still right, and the stencils are still connected to their nodes. The picture Reference shows how the tile used to come out. The path was one single chain from Shape through all eight nodes in between, each used once, to the output Tile. Find out in which order they were, and connect them so that the output looks exactly like the reference. Add puts the white of its stencil on the tile, Cut makes the tile black there, and Invert swaps black and white there. Turn left and Turn right are quarter turns, Mirror swaps left and right, Flip swaps top and bottom, Shift left moves the tile by a quarter of its width and Shift up by three eighths of its height, and what leaves on one side comes back on the other. The reference is only there to compare with. We remove it before we use the graph.

- Sonnet 5.6: 4 of 6 passed (gave up 2)
- Sonnet 5.6 at maximum effort: 2 of 2 passed
- Opus 5.6: 4 of 4 passed
- Gemini Helium: 0 of 2 passed (fail 2)
- Gemini 4 Neon: 2 of 2 passed
- DeepSeek V4.1 Flash: 0 of 4 passed (gave up 1, out of time 3)

## `mitred`: cut parts with slanted edges from a sheet

QCAD. [Film of the oracle](films/mitred.mp4), 131 steps.

| Before | After |
|---|---|
| ![The start of mitred](films/mitred-start.jpg) | ![The finished mitred](films/mitred-end.jpg) |

**Can be typed:** commands on, scripts off, positions on.

> On the left is an offcut of steel plate. On the right are the 11 parts we want to cut from it, at full size. Some have mitred corners. Arrange all the parts on the plate so that none of them overlap or stick out over its edge. They use up the whole plate, and there is only one arrangement that works. You may turn the parts, but not flip them over: the plate is painted on one side. Leave the outline of the plate where it is.

- Sonnet 5.6: 0 of 6 passed (gave up 6)
- Sonnet 5.6 at maximum effort: 1 of 3 passed (out of time 2)
- Opus 5.6: 4 of 6 passed (gave up 2)
- Gemini Helium: 0 of 2 passed (fail 2)
- Gemini 4 Neon: not run
- DeepSeek V4.1 Flash: 0 of 4 passed (gave up 4)

## `rust`: cut parts from a sheet with bad spots

QCAD. [Film of the oracle](films/rust.mp4), 99 steps.

| Before | After |
|---|---|
| ![The start of rust](films/rust-start.jpg) | ![The finished rust](films/rust-end.jpg) |

**Can be typed:** commands on, scripts off, positions on.

> On the left is a sheet of steel with a grid of 20 mm squares drawn on it. Every circle marks a square that has rusted through. On the right are the 9 parts we want to cut from the sheet, at full size. Arrange all the parts on the sheet so that their edges run along the grid lines, none of them overlap or stick out over the edge, and none of them covers a rusted square. Some good squares stay empty, but there is only one arrangement that works. You may turn the parts, but not flip them over: the sheet is painted on one side. Leave the sheet, its grid and the circles where they are.

- Sonnet 5.6: 6 of 6 passed
- Sonnet 5.6 at maximum effort: not run
- Opus 5.6: 2 of 2 passed
- Gemini Helium: 0 of 2 passed (fail 2)
- Gemini 4 Neon: not run
- DeepSeek V4.1 Flash: 0 of 4 passed (gave up 3, out of time 1)

## `index`: put turned map sheets back in order

RustGIS. [Film of the oracle](films/index.mp4), 40 steps.

| Before | After |
|---|---|
| ![The start of index](films/index-start.jpg) | ![The finished index](films/index-end.jpg) |

**Can be typed:** commands on, scripts none, positions on.

> On the left are 20 scanned map sheets, A to T. Together they make one map of 4 rows with 5 sheets each, but nobody kept the index, and many sheets went through the scanner turned by 90, 180 or 270 degrees. Roads are black and streams are blue. In the finished map every road and stream that reaches the edge of a sheet goes on in the next sheet at the same point, and at the outside of the map they just stop. Sheet A is the right way up and belongs in the top left corner. Only one arrangement works. Fill in the layer Sheet index, which is drawn on the right: give each cell the letter of the sheet that belongs there, in the field called sheet. Change nothing else.

- Sonnet 5.6: 5 of 5 passed
- Sonnet 5.6 at maximum effort: not run
- Opus 5.6: 2 of 2 passed
- Gemini Helium: 0 of 2 passed (fail 1, gave up 1)
- Gemini 4 Neon: not run
- DeepSeek V4.1 Flash: 0 of 4 passed (fail 2, gave up 1, out of time 1)

## `runoff`: see from contours where the rain runs

RustGIS. [Film of the oracle](films/runoff.mp4), 30 steps.

| Before | After |
|---|---|
| ![The start of runoff](films/runoff-start.jpg) | ![The finished runoff](films/runoff-end.jpg) |

**Can be typed:** commands on, scripts none, positions on.

> The map shows hills and hollows by their contours, with a line for every 20 m of height. The lakes (blue letters) lie at the bottom of the hollows, and no water leaves them. 14 farms (red numbers) spread fertiliser. To know which lake each of them pollutes, follow the rain: from the farm it always runs straight down the steepest slope, until it reaches a lake. No farm lies close to the line where the answer changes. In the layer Farms, fill in the field lake for every farm with the letter of its lake. Change nothing else.

- Sonnet 5.6: 6 of 6 passed
- Sonnet 5.6 at maximum effort: not run
- Opus 5.6: 2 of 2 passed
- Gemini Helium: 0 of 2 passed (fail 2)
- Gemini 4 Neon: not run
- DeepSeek V4.1 Flash: 0 of 4 passed (out of time 4)

## `masts`: see from contours which sites have a clear line of sight

QGIS. [Film of the oracle](films/masts.mp4), 8 steps.

| Before | After |
|---|---|
| ![The start of masts](films/masts-start.jpg) | ![The finished masts](films/masts-end.jpg) |

**Can be typed:** commands on, scripts off, positions on.

> The map shows hills by their contours, with a line for every 20 m of height. 11 villages (blue numbers) are to get radio internet, and there is money for 3 of the 8 possible mast sites (red letters). A mast and a village can only talk if nothing is in the way: the straight line from the top of the mast, 30 m above the ground, to the top of the village's receiver, also 30 m above the ground, must not run into a hill. There are no close calls. Only one choice of 3 sites reaches every village. In the layer Villages, fill in the field mast for every village with the letter of the chosen site that reaches it. If more than one of the 3 does, take the first in the alphabet. Change nothing else.

- Sonnet 5.6: 6 of 6 passed
- Sonnet 5.6 at maximum effort: not run
- Opus 5.6: 2 of 2 passed
- Gemini Helium: 2 of 2 passed
- Gemini 4 Neon: not run
- DeepSeek V4.1 Flash: 1 of 4 passed (out of time 3)
- Sonnet 5.6, in the other setup, with typed commands or scripts on. Not part of the score: 3 of 3 passed

## `estate`: discover the one shape that splits a region evenly

QGIS. [Film of the oracle](films/estate.mp4), 8 steps.

| Before | After |
|---|---|
| ![The start of estate](films/estate-start.jpg) | ![The finished estate](films/estate-end.jpg) |

**Can be typed:** commands on, scripts off, positions on.

> The map shows an estate of 64 square fields, with their numbers. It is to be split among 8 heirs, A to H, whose houses are marked in red. The will says that each heir gets the land around their own house: 8 fields that hang together by their sides, with no other heir's house on them. To be fair, all 8 lots must have exactly the same shape. A lot may lie turned or flipped over. Only one split works. In the layer Fields, fill in the field heir for every field with the letter of the heir who gets it. Change nothing else.

- Sonnet 5.6: 0 of 9 passed (gave up 9)
- Sonnet 5.6 at maximum effort: 2 of 2 passed
- Opus 5.6: 5 of 6 passed (gave up 1)
- Gemini Helium: 1 of 2 passed (fail 1)
- Gemini 4 Neon: 4 of 4 passed
- DeepSeek V4.1 Flash: 0 of 4 passed (fail 1, gave up 1, out of time 2)
- Sonnet 5.6, in the other setup, with typed commands or scripts on. Not part of the score: 5 of 6 passed (gave up 1)

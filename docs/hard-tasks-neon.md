# Hard CAD Tasks (`hard-neon`)

Two new multi-rule spatial-layout templates (**`backplane`** and **`workshop`**, both in `mode="controls"`, `max_steps=100`, 55 oracle actions) plus two earlier geometry templates kept on this branch (**`keyfit`** and **`manifold`**, rebuilt cleanly after merging `main`).

> **Environment note:** Trials #1–#8 (`bounce-1`, `mount-1`, `projection-1`, `keyfit-1`, `manifold-1`, `doorway-1`, `motor_swap-1`, `panel_rev-1`) ran **before** merging `main`'s fixes for the coarser virtual mouse wheel (one notch zoomed twice, 2.56× instead of 1.6×) and collinear-segment grading (`geometry.py`). All `backplane` and `workshop` trials (#9–#42) ran after merging `main`, inside the locked-down container with the fixed click map and fixed wheel.

---

## 1. `backplane` — Multi-Rule Control-Panel Backplane Layout

- **Idea:** Arrange seven distinct irregular polyomino electrical assemblies (`C1`–`C7`, four pentominoes and three tetrominoes) from a staging tray onto a 7×6 control-panel backplane (60 mm bays) around a fixed `ENTRY`, two mounting `STUD`s, and a `BUS` tap, rotating in 90° steps without flipping. All seven engineering constraints must hold simultaneously: no overlaps, `BUS` reach, top-edge placement, two column-wise thermal convection bans (no bay of a sensitive assembly directly above a hot one), two EMI corner-free clearances, two wiring adjacencies, and a connected empty-bay wiring channel from `ENTRY` touching every assembly.
- **Named ability:** Multi-rule spatial layout planning — finding a valid 2D arrangement of irregular shapes when the answer is not visible in the drawing and local deduction alone cannot narrow down the pieces (`min_c >= 10` candidates per assembly, `nodes >= 2000` in an MRV + cell-first bitmask solver).
- **Why it is hard:** Because typed commands and AutoLISP are disabled (`mode="controls"`), a model cannot script a solver; because only two assemblies have unary anchors (`min_c >= 10`), the empty wiring channel floats freely (7 empty bays), and column-wise thermal convection couples distant rows, wrong early placements only show up late when the wiring channel or final pentomino fails to fit.
- **Why it is fair:** Every instance is proven to have a **unique** layout by an exact MRV + cell-first bitmask solver, every assembly outline is automatically inset 6 mm from the bay grid (preserving rotational symmetry for any 180°-symmetric polyomino), `other_ways` independently redraws the goal polygons directly and matches the oracle's rotate-and-move DXF, an independent audit verified all 7 rules and exact inset coordinates on both built seeds, and `cc-sonnet` solved `backplane-2` cleanly in 46 and 50 steps when it found the layout (zero harness or wording complaints).
- **Ladder level:** **Exceptional** on `backplane-1` (`cc-haiku` 0/2, `cc-sonnet` 0/3 final / 0/4 across v4); **Hard** on `backplane-2` (`cc-sonnet` 2/3 final, 2/4 across v4). Across both final seeds on `cc-sonnet` (`--repeat 3`), **2/6 solved (4/6 failed, 67% fail rate)**.

### Test runs (`backplane`)
- v1 (9 upright rects on 6×6) `backplane-1` — `cc-sonnet`, `controls`: **solved** (42 steps, 376 s); upright rects left too small a search space.
- v1 (9 upright rects on 6×6) `backplane-2` — `cc-sonnet`, `controls`: **solved** (48 steps, 183 s); upright rects solved in extended thinking.
- v2 (8 rotatable 2–4 cell pieces, `C4` fixed horiz on row 0) `backplane-1` — `cc-sonnet`, `controls`: **solved** (49 steps, 230 s); `C4` (`min_c=1`) anchored row 0.
- v2 (8 rotatable 2–4 cell pieces, `C4` fixed horiz on row 0) `backplane-2` — `cc-sonnet`, `controls`: **solved** (50 steps, 320 s); `C4` anchor collapsed search.
- v3 (8 rotatable 2–4 cell pieces, 9 binary + 5 wall rules) `backplane-1` — `cc-sonnet`, `controls`: **solved** (65 steps, 260 s); dense local rules formed a deduction chain (72 s step-1 thinking).
- v3 (8 rotatable 2–4 cell pieces, 9 binary + 5 wall rules) `backplane-2` — `cc-sonnet`, `controls`: **solved** (60 steps, 226 s); same local propagation shortcut.
- v4 draft (7×6, 7 irregular pentomino/tetrominoes, sparse global rules) `backplane-1` — `cc-sonnet`, `controls`: **failed** (1 step, 169 s); accurately read all 7 shapes and `STUD`/`ENTRY`/`BUS`, gave up after partial hand search.
- v4 draft `backplane-2` — `cc-sonnet`, `controls`: **failed** (1 step, 164 s); hand search found no layout satisfying all seven rules.
- v4 full-built `backplane-1` (run 1/3) — `cc-haiku`, `controls`: **void (`harness_error`)** (3 steps, 693 s); CLI JSON decode error after ~11 min.
- v4 full-built `backplane-1` (run 2/3) — `cc-haiku`, `controls`: **failed** (7 steps, 1172 s); measured all 7 footprints and blocked bays, gave up unable to find a valid layout.
- v4 full-built `backplane-1` (run 3/3) — `cc-haiku`, `controls`: **failed** (79 steps, 910 s); placed all 7 assemblies satisfying Rules 1–6, explicitly broke Rule 7 (only `(4,1)` reachable from `ENTRY`).
- **v4 final (Rule 7 wording clarified) `backplane-1` (run 1/3)** — `cc-sonnet`, `controls`: **failed** (1 step, 138 s); hand search found no valid layout.
- **v4 final `backplane-1` (run 2/3)** — `cc-sonnet`, `controls`: **failed** (1 step, 157 s); hand search found no valid layout.
- **v4 final `backplane-1` (run 3/3)** — `cc-sonnet`, `controls`: **failed** (1 step, 202 s); hand search found no valid layout.
- **v4 final `backplane-2` (run 1/3)** — `cc-sonnet`, `controls`: **solved** (46 steps, 188 s); found unique layout and placed all 7 cleanly.
- **v4 final `backplane-2` (run 2/3)** — `cc-sonnet`, `controls`: **failed** (1 step, 99 s); read all shapes, hand search failed to find valid layout.
- **v4 final `backplane-2` (run 3/3)** — `cc-sonnet`, `controls`: **solved** (50 steps, 318 s); found unique layout and placed all 7 cleanly.

---

## 2. `workshop` — Multi-Rule CNC Workshop Floor Layout

- **Idea:** Arrange seven distinct irregular polyomino machines (`M1`–`M7`, four pentominoes and three tetrominoes) from a staging area onto a 7×6 CNC workshop floor (1000 mm bays) around a swinging `DOOR`, structural `COL`, `ELEC` panel, and overhead `PWR` drop, rotating in 90° steps without flipping. All seven rules must hold at once: no overlaps, top-wall placement, `PWR` reach, two horizontal discharge clearances (no bay of a protected machine directly to the right of a discharging one), two corner-free vibration/spark isolations, two workflow adjacencies, and a connected walkable aisle from `DOOR` touching every machine.
- **Named ability:** Multi-rule spatial layout planning — jointly searching 2D polyomino packings, horizontal row-ordering clearances, corner-free isolations, and a floating 7-bay walkable aisle (`min_c >= 10`, `nodes >= 6000`).
- **Why it is hard:** Running in `mode="controls"` prevents AutoLISP solver scripts; only two machines have unary rules (never directly linked by adjacency), leaving five machines free-floating until global packing, horizontal clearances, and the connected walkable aisle couple together late in the search.
- **Why it is fair:** Proven unique by the same exact MRV + cell-first bitmask solver, 100 mm inset outlines preserve all rotational symmetries, `other_ways` matches the oracle's rotate-and-move DXF, Rule 7 explicitly states that the reachable walkable region (`DOOR` together with all connected empty bays) must touch every machine along at least one bay edge, and `cc-sonnet` solved both seeds cleanly in 46–55 steps when it found the layout.
- **Ladder level:** **Exceptional** on `workshop-1` (`cc-sonnet` 1/3 final — failed 2 of 3); **Hard** on `workshop-2` (`cc-sonnet` 2/3 final). Across both final seeds on `cc-sonnet` (`--repeat 3`), **3/6 solved (3/6 failed, 50% fail rate)**; 7/12 failed across `backplane` + `workshop` combined.

### Test runs (`workshop`)
- v1 (8 pieces on 6×6, `M1` 2×2) `workshop-1` — `cc-sonnet`, `controls`: **failed** (1 step, 238 s); gave up after partial hand search.
- v1 (8 pieces on 6×6, `n_rot=2`) `workshop-2` — `cc-sonnet`, `controls`: **solved** (50 steps, 205 s); only 2 machines needed rotation.
- v2 (8 pieces on 6×6, `M1` 4-Z, 7 binary rules) `workshop-1` — `cc-sonnet`, `controls`: **failed** (44 steps, 534 s); placed all 8 satisfying Rules 1–9, broke Rule 10 walkable aisle for `M7` and `M8`.
- v2 (8 pieces on 6×6, `n_rot=2`) `workshop-2` — `cc-sonnet`, `controls`: **solved** (41 steps, 196 s).
- v3 (8 pieces on 6×6, 9 binary + 5 wall rules) `workshop-1` — `cc-sonnet`, `controls`: **solved** (51 steps, 280 s); adding 2 extra binary rules created a deductive propagation chain (120 s step-1 thinking).
- v3 (8 pieces on 6×6, 9 binary + 5 wall rules) `workshop-2` — `cc-sonnet`, `controls`: **solved** (63 steps, 266 s); same propagation shortcut (106 s step-1 thinking).
- v4 draft (7×6, 7 pentomino/tetrominoes, 3 adjacencies) `workshop-1` — `cc-sonnet`, `controls`: **failed** (1 step, 200 s); hand search found no valid layout.
- v4 draft (3 adjacencies, `M1`–`M3` linked anchors) `workshop-2` — `cc-sonnet`, `controls`: **solved** (50 steps, 192 s); adjacency linked the two anchored pieces into one block.
- v4 full-built `workshop-1` (run 1/3) — `cc-haiku`, `controls`: **void (`harness_error`)** (5 steps, 880 s); CLI JSON decode error after ~15 min.
- v4 full-built `workshop-1` (run 2/3) — `cc-haiku`, `controls`: **solved** (86 steps, 584 s); solved 3-adjacency version, flagged Rule 6 wording ambiguity (`DOOR` bay & quantifier scope).
- v4 full-built `workshop-1` (run 3/3) — `cc-haiku`, `controls`: **void (`harness_error`)** (8 steps, 983 s); CLI JSON decode error after step 8 where it tripped on the old Rule 6 quantifier wording — fixed immediately before v5.
- **v5 final (2 horizontal clearances + 2 isolations + 2 adjacencies, clarified Rule 7) `workshop-1` (run 1/3)** — `cc-sonnet`, `controls`: **failed** (1 step, 130 s); ruled out hand-tested layouts, found no valid arrangement.
- **v5 final `workshop-1` (run 2/3)** — `cc-sonnet`, `controls`: **solved** (50 steps, 229 s); found unique layout and placed all 7 cleanly.
- **v5 final `workshop-1` (run 3/3)** — `cc-sonnet`, `controls`: **failed** (1 step, 136 s); every hand-tested arrangement broke at least one rule.
- **v5 final `workshop-2` (run 1/3)** — `cc-sonnet`, `controls`: **failed** (1 step, 147 s); hand search found no valid arrangement.
- **v5 final `workshop-2` (run 2/3)** — `cc-sonnet`, `controls`: **solved** (46 steps, 208 s); found unique layout cleanly.
- **v5 final `workshop-2` (run 3/3)** — `cc-sonnet`, `controls`: **solved** (55 steps, 229 s); found unique layout cleanly.

---

## 3. Earlier Kept Templates (`keyfit`, `manifold`)

Retained on this branch per earlier lead instruction ("Keep the tasks you already have; do not delete them") and rebuilt cleanly after merging `main`.

- **`keyfit` (Starter):** Match two chiral brackets from a 6-part tray (containing rotated, scaled, and mirror-flipped decoys) onto two tilted 3-pin base plates using exact two-point alignment. `keyfit-1` — `cc-haiku`, `standard` (pre-merge wheel): **solved** (49 steps, 181 s); rebuilt cleanly post-merge (32 oracle actions).
- **`manifold` (Starter):** Construct a 4-port oblique fluid manifold channel by offsetting centrelines and applying five tangent fillets of specified radii. `manifold-1` — `cc-haiku`, `standard` (pre-merge wheel): **solved** (46 steps, 318 s); rebuilt cleanly post-merge (48 oracle actions).

---

## 4. Dropped Ideas & Probes

### Dropped CAD Templates
- **`bounce`** (3-bounce oblique reflection ray): `bounce-1` — `cc-haiku`, `standard` (pre-merge): **solved** (17 steps, 297 s). Dropped because models solved reflections by mental linear algebra from `LIST`.
- **`mount`** (single chiral scaled/rotated/mirrored bracket): `mount-1` — `cc-haiku`, `standard` (pre-merge): **solved** (63 steps, 264 s). Evolved into `keyfit`, then moved away from geometry puzzles.
- **`projection`** (orthographic third view with 3D occlusion and ramped rib): `projection-1` — `cc-haiku`, `standard` (pre-merge): **solved** (62 steps, 342 s). Dropped because Haiku read vertex coordinates from the status bar.
- **`weave`** (3-ring Borromean trim): dropped before completion due to narrow-crossing click-map collisions at 720p and the pivot away from geometry puzzles.
- **`doorway`** (180-shape office floorplan, widen doorway to 900 mm with cascading wall/cabinet/swing edits, `needs_view=True`, `other_ways`): `doorway-1` — `cc-sonnet`, `standard` (pre-merge): **failed** in pre-merge grader (58 steps, 189 s), but replay inspection showed Sonnet solved all of Office 2 correctly and the miss was solely pre-merge collinear-segment overlap in the untouched kitchen. Dropped because Sonnet solved the drafting revision via `LIST` + arithmetic.
- **`motor_swap`** (160-shape drive baseplate motor upgrade cascading to accessory clearance and plate extension, `needs_view=True`, `other_ways`): `motor_swap-1` — `cc-sonnet`, `standard` (pre-merge): **solved** (62 steps, 269 s). Dropped after screening.
- **`panel_rev`** (210-shape control panel fan upgrade cascading to wire duct, DIN rail shortening, and pilot lamps, `needs_view=True`, `other_ways`): `panel_rev-1` — `cc-sonnet`, `standard` (pre-merge): **solved** (56 steps, 253 s). Dropped after screening.
- **`pipe_single` / `pipe_dual`** (shortest plant-room pipe routing): dropped when the lead's probes showed shortest paths at small N are easy for Sonnet and the lead took the shortest-tour/drill-path lane.

### Dropped Visual & Planning Probes (`probe.py`, `cc-sonnet`)
- **All 14 visual read-off probes scored 84/84 (100%) on `cc-sonnet`** and were dropped before building CAD tasks: 12-valve P&ID check-valve chirality (`pid_valves`), 16-sector radial chirality (`radial_chiral`), 16- and 25-candidate smooth rotated gasket matching (`gasket_match`, `gasket_hard`), 15-gasket unmatched pair (`unmatched_gasket`), 12-room symbol tally (`room_tally`), 38-instance scattered symbol count (`exact_tally`), 20-bay mirrored twin-wing audit (`twin_plant`), 30-valve directed reachability manifold (`valve_network`), 18-gear train (`gear_train`), 6-face sheet-metal folding (`sheet_fold`), 16-hole mirror+rotate cover-plate audit (`mate_audit`), 8-route grid length comparison (`route_length`), and 16-room REV A/B diff (`rev_diff`).
- **Combinatorial spatial-layout probes (where Sonnet finally failed):**
  - `shop_layout` (7 rects on 6×5): 8/10 right (39 s).
  - `panel_layout` (8 rects on 6×6): 6/10 right (74 s; 2 give-ups, 2 invalid).
  - `workshop_poly` (8 rotatable L/T/rect on 6×6): 4/6 right (99 s; 2 give-ups).
  - `ws_pento7` (7 irregular pentomino/tetrominoes on 7×6 with sparse rules + floating 7-bay walkable aisle): **0/6 right** (12 s each) — directly led to final **`backplane`** and **`workshop`**.

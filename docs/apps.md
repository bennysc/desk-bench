# The six apps

What a model can use in each app, what is switched off, and what can be varied. Switches are in the app itself. The prompt never
mentions them.

**Everywhere the same.** Screenshots, a mouse and a keyboard: click, double-click, move, drag, scroll, type, press keys, wait. No files, no web, and no other view into the app. Every task is proven at 1920 x 1080 and at 1280 x 720. DeepSeek works on the smaller screen, all other models on the larger.

**The oracle.** The oracle works under the same switches, with the same actions. It never types the name of a command. Unlike a model, it knows the answer and where every button is.

**Three things that can be typed.** *Commands*: starting a tool by its name. *Scripts*: any programming language in the app.
*Positions*: exact coordinates, distances and angles.

| Task | App | Commands | Scripts | Positions |
|---|---|---|---|---|
| `approved` | CADCraft | off | off | on |
| `atlas` | MaterialCraft | none | on | on |
| `backplane` | CADCraft | off | off | on |
| `estate` | QGIS | on | off | on |
| `index` | RustGIS | on | none | on |
| `machine` | SolidCraft | on | none | on |
| `masts` | QGIS | on | off | on |
| `mitred` | QCAD | on | off | on |
| `nest` | CADCraft | off | off | on |
| `relink` | MaterialCraft | none | on | on |
| `resize` | SolidCraft | on | none | on |
| `runoff` | RustGIS | on | none | on |
| `rust` | QCAD | on | off | on |
| `stack` | SolidCraft | on | none | on |
| `wires` | CADCraft | off | off | on |
| `workshop` | CADCraft | off | off | on |

Outside v0.1 there are tasks with positions off, all in CADCraft: `brackets`, `nest_by_hand`, `panes`. `uv run deskbench tasks` lists every task with its switches.

## CADCraft

2D drawing. A drawing program in the style of AutoCAD, with toolbars, a properties panel and a command line. Built from source at commit 541382b. Our two switches are the only changes, and both are off by default.

![CADCraft at the start of a task](films/nest-start.jpg)

- **On screen:** Toolbars, menus, dialogs, layers, the properties panel, copy and paste, zoom, and snapping to corners and centres.
- **Commands:** on or off. Command names on the command line. Off, the line only takes answers to a tool's questions.
- **Scripts:** goes with commands. LISP, script files and formulas. Models write whole solvers in LISP.
- **Positions:** on or off. Coordinates, distances and angles as numbers. Off, they can't be typed and aren't shown anywhere, and only the tools to draw, edit and look are on. Parts are picked up, turned and snapped into place.
- **What is graded:** Every shape in the drawing, to 0.01 mm unless the request says otherwise.
- **The oracle's way:** Clicks shapes and toolbar buttons and types distances. With positions off it has a second table: it picks up a corner and clicks the corner it belongs on, and types no number at all.
- **Can be varied for training:** sizes, shapes and counts; where the work lies in the drawing; how places and sizes are put into words; the zoom at the start; six screen sizes, and 100, 125 or 150% scaling; the size and place of the window; new requests while the work goes on; typed commands and typed positions, on or off.
- **Tasks in v0.1:** `approved`, `backplane`, `nest`, `wires`, `workshop`

## SolidCraft

3D modelling. A program for solid parts in the style of Fusion, with sketches, features, a history and parameters. Version 0.73.0 as released. The assistant, update checks and usage statistics are off, by the app's own settings.

![SolidCraft at the start of a task](films/resize-start.jpg)

- **On screen:** The ribbon, dialogs, sketches, named parameters with formulas, the list of parts, the history and a view that turns.
- **Commands:** always on. A search that runs one command by its name. It can't compute, so it is no shortcut.
- **Scripts:** not in this app. Parameters take formulas, which some tasks ask for.
- **Positions:** always on. Distances and angles are typed into dialogs.
- **What is graded:** Each solid: volume, centre, faces and place. Parts with a parameter are rebuilt at sizes the model never saw.
- **The oracle's way:** Picks parts from the list and buttons from the ribbon, and types values into the dialogs.
- **Can be varied for training:** shapes, sizes and the arrangement of parts.
- **Tasks in v0.1:** `machine`, `resize`, `stack`

## MaterialCraft

Image and material graphs. A node editor for textures in the style of Substance Designer. Pictures flow through nodes that shift, turn and blend. Version 0.5.0 as released.

![MaterialCraft at the start of a task](films/relink-start.jpg)

- **On screen:** The node graph, the settings of every node, the library, and the 2D and 3D previews.
- **Commands:** not in this app. Everything is a button, a menu or a node.
- **Scripts:** always on. Function nodes work as in the app. There is no text to program in.
- **Positions:** always on. Shifts and angles are typed into a node's settings or set with sliders.
- **What is graded:** The picture that comes out, compared with the goal field by field. How the graph looks doesn't matter.
- **The oracle's way:** Drags wires from node to node and types values into a node's settings.
- **Can be varied for training:** shapes, the order of the steps and the layout of the graph.
- **Tasks in v0.1:** `atlas`, `relink`

## QCAD

2D drawing. The open-source edition of a long-lived drawing program, with its own way to select, move and turn. Version 3.33.1, built from source. Our one change is the switch for scripts.

![QCAD at the start of a task](films/rust-start.jpg)

- **On screen:** Tool panels, menus, dialogs, snaps, the property editor and the command line.
- **Commands:** always on. The command line takes names as well as coordinates. The oracle uses it for coordinates only.
- **Scripts:** on or off. The script console, and programs typed into number fields. Off in every benchmark task; sums still work.
- **Positions:** always on. Coordinates on the command line, values in fields.
- **What is graded:** Every shape in the drawing, to 0.01 mm.
- **The oracle's way:** Clicks a part, a tool and the command line, and types the distance or the angle.
- **Can be varied for training:** shapes, sizes and the sheet; scripts, on or off.
- **Tasks in v0.1:** `mitred`, `rust`

## RustGIS

Maps. A map program in the style of ArcGIS Pro, with layers, attribute tables and a ribbon. Version 0.12.0 as released.

![RustGIS at the start of a task](films/index-start.jpg)

- **On screen:** The map, the list of layers, the attribute table, selection tools and zoom.
- **Commands:** always on. A search that runs one command by its name. It can't compute.
- **Scripts:** not in this app. Its SQL needs a program that isn't installed here.
- **Positions:** always on. The tasks ask for entries in a table, not for places.
- **What is graded:** Every value in every table, and that nothing else on the map was changed.
- **The oracle's way:** Opens the table of a layer and types each value into its cell.
- **Can be varied for training:** the landscape, the sheets and the names.
- **Tasks in v0.1:** `index`, `runoff`

## QGIS

Maps. The best-known open-source map program. Version 3.34 from Ubuntu. A small library of ours switches off the functions that amount to a programming language.

![QGIS at the start of a task](films/masts-start.jpg)

- **On screen:** The map, the list of layers, the attribute table, selection tools, zoom, and field expressions with sums, text and CASE.
- **Commands:** always on. A search that finds menu entries, layers and settings.
- **Scripts:** on or off. Python, layers made with SQL, and expression functions that loop or work out geometry. Off in every benchmark task: with them on, a model wrote a line of sight solver in the field calculator.
- **Positions:** always on. The tasks ask for entries in a table, not for places.
- **What is graded:** Every value in every table, and that nothing else on the map was changed.
- **The oracle's way:** Opens the table of a layer and fills the column with one CASE expression.
- **Can be varied for training:** the landscape, the places and the shapes; scripts, on or off.
- **Tasks in v0.1:** `estate`, `masts`

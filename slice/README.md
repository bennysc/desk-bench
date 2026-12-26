# CADCraft GUI benchmark: thin slice

One task, graded in code with no model judge. The goal comes from CADCraft over MCP; the solution uses real mouse and keyboard events on a virtual screen.

    apt install xvfb openbox xdotool x11-utils imagemagick wmctrl mesa-vulkan-drivers libxkbcommon-x11-0
    cargo build --locked -p cadcraft -p cadcraft-cli        # tested at commit 541382b6
    CADCRAFT_BIN_DIR=/path/to/cadcraft/target/debug python3 run_slice.py --size 1920x1080 --scale 1

- `gui_env.py`: one screen, window manager, app profile and control port per episode. Refuses to start if the window is not exactly the screen at the requested scale, and waits for the app to finish each action.
- `mcp_gen.py`: replays commands headless and records facts after each one.
- `facts.py`: order-free facts and grading.
- `layouts.py`: the same task with the window at seven sizes and places, with each real position checked.
- `view_moves.py`: moves, resizes, maximizes, pans and zooms mid-task by mouse, and checks the grade and edit history do not change.
- `desktops.py`: the same task inside KDE Plasma and a Mac-style Xfce desktop. Extra packages: kwin-x11 plasma-desktop dbus-x11 xfwm4 xfce4-panel xfdesktop4 xfconf plank arc-theme. Tested on Ubuntu 24.04 (X11 only).
- `run_slice.py`: the task, the change, wrong-answer checks and the scripted GUI solver.

Not included yet: a model in the loop, containers, input logging inside CADCraft, craft scoring.

"""Runs inside QGIS as its start-up script. The harness puts a question in a file and gets JSON back in another: what the
project holds, what is open and where things are on screen. It never changes the project."""

import contextlib
import ctypes
import json
import os
import sys

from qgis.core import QgsExpression, QgsProject, QgsPythonRunner
from qgis.PyQt.QtCore import QPoint, QTimer
from qgis.PyQt.QtWidgets import QAction, QApplication, QTableView, QWidget
from qgis.utils import iface

DIR = os.environ["DESKBENCH_ASK"]
sys.path.insert(0, os.environ["DESKBENCH_SERVER"])
from qgis_make import read  # noqa: E402

main = iface.mainWindow()
if main.devicePixelRatioF() != 1:
    raise RuntimeError("the window is scaled, so no position in it would be right")
# Where a model could write programs: the Python console and layers made with SQL are switched off from the start. The
# others live in windows that open later, and are switched off when the focus gets there, so before anything is typed.
OFF = ("mActionShowPythonDialog", "mActionAddVirtualLayer", "mActionNewVirtualLayer")
OFF_LATER = {"QgsAttributeActionDialogBase", "QgsQueryResultWidgetBase", "QgsVirtualLayerSourceSelectBase"}


def middle(w, at=None):
    p = w.mapToGlobal(at or QPoint(w.width() // 2, w.height() // 2))
    return [p.x(), p.y()]


def parents(w):
    out = []
    while w:
        out.append(w.objectName())
        w = w.parentWidget()
    return out


def windows():
    return [w for w in QApplication.topLevelWidgets() if w.isVisible() and w.windowTitle() and w is not main]


class Answers:
    def no_scripts(self):
        for name in OFF:
            for action in main.findChildren(QAction, name):
                action.setEnabled(False)
                action.setVisible(False)
        if (
            ctypes.CDLL("/opt/no-programs.so").switch_off() < 200
        ):  # the functions of expressions that amount to a language
            raise RuntimeError("expressions still work in full")
        QgsPythonRunner.setInstance(None)  # for the function editor, macros and scripts in forms
        QApplication.instance().focusChanged.connect(self.switch_off)

    def switch_off(self, _, w):
        while w:
            if w.objectName() in OFF_LATER:
                w.setEnabled(False)
            w = w.parentWidget()

    def works_out(self, text):
        """What the app makes of an expression, and what it says is wrong with it. For our own tests only."""
        e = QgsExpression(text)
        layer = iface.activeLayer()
        context = layer.createExpressionContext()
        context.setFeature(next(layer.getFeatures()))
        value = e.evaluate(context)
        return [
            None if e.hasEvalError() or e.hasParserError() else str(value),
            e.evalErrorString() or e.parserErrorString(),
        ]

    def drawn(self):
        return read(QgsProject.instance())

    def look(self):
        canvas = iface.mapCanvas()
        box, focus, popup = canvas.extent(), QApplication.focusWidget(), QApplication.activePopupWidget()
        layers = QgsProject.instance().mapLayers().values()
        return {
            "windows": [w.windowTitle() for w in windows()],
            "modal": QApplication.activeModalWidget().windowTitle() if QApplication.activeModalWidget() else "",
            "popup": bool(popup),
            "focus": f"{type(focus).__name__} {'/'.join(parents(focus))}" if focus else "",
            "python": QgsPythonRunner.isValid(),
            "typed": focus.text() if focus and hasattr(focus, "text") and callable(focus.text) else "",
            "busy": canvas.isDrawing(),
            "editing": [one.name() for one in layers if one.isEditable()],
            "selected": sum(one.selectedFeatureCount() for one in layers if hasattr(one, "selectedFeatureCount")),
            "undo": sum(one.undoStack().index() for one in layers),
            "active": iface.activeLayer().name() if iface.activeLayer() else "",
            "view": [box.xMinimum(), box.yMinimum(), box.xMaximum(), box.yMaximum()],
        }

    def control(self, name):
        """The middle of a control by the name the app gives it. An open window comes before the main one."""
        for top in [*reversed(windows()), main]:
            for w in top.findChildren(QWidget, name):
                if w.isVisible():
                    return middle(w)
            for action in top.findChildren(QAction, name):
                for w in action.associatedWidgets():
                    shown = w.widgetForAction(action) if hasattr(w, "widgetForAction") else None
                    if shown and shown.isVisible():
                        return middle(shown)
        raise ValueError(f"no control named {name}")

    def layer(self, name):
        tree = iface.layerTreeView()
        for row in range(tree.model().rowCount()):
            at = tree.model().index(row, 0)
            if at.data() == name:
                box = tree.visualRect(at)
                return middle(tree.viewport(), QPoint(box.left() + 60, box.center().y()))
        raise ValueError(f"no layer named {name}")

    def cell(self, row, column):
        """A cell of the open table, if it is in view."""
        for w in windows():
            for table in w.findChildren(QTableView):
                if table.isVisible():
                    box = table.visualRect(table.model().index(row, column))
                    return middle(table.viewport(), box.center())
        raise ValueError("no table is open")


answers = Answers()


def tick():
    ask = f"{DIR}/ask"
    if not os.path.exists(ask):
        return
    with open(ask) as f:
        what, args = json.load(f)
    os.remove(ask)
    try:
        reply = {"ok": True, "result": getattr(answers, what)(*args)}
    except Exception as ex:
        reply = {"ok": False, "error": repr(ex)}
    with open(f"{DIR}/answer.new", "w") as f:
        json.dump(reply, f)
    os.rename(f"{DIR}/answer.new", f"{DIR}/answer")


with contextlib.suppress(AttributeError):
    main.showMaximized()
timer = QTimer(main)
timer.timeout.connect(tick)
timer.start(10)

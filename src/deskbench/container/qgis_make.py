"""Makes and changes QGIS projects without a window. Runs with the Python that QGIS brings, and answers JSON lines.

It takes the steps the RustGIS templates are written in, so that the same task can run in both apps.
"""

import json
import os
import shutil
import sys
import tempfile

from qgis.core import (
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCoordinateTransformContext,
    QgsFillSymbol,
    QgsLineSymbol,
    QgsPalLayerSettings,
    QgsProject,
    QgsRectangle,
    QgsReferencedRectangle,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtGui import QColor, QFont

WEB = QgsCoordinateReferenceSystem("EPSG:3857")


def read(project):
    """Every value in every table, and how many shapes each layer has and how far they reach, like gis_server."""
    out = []
    for layer in sorted(project.mapLayers().values(), key=lambda one: one.name()):
        box = QgsRectangle()
        shapes = list(layer.getFeatures())  # with changes that have not been saved yet
        for f in shapes:
            box.combineExtentWith(f.geometry().boundingBox())
        reach = [round(x * 1e5, 1) for x in (box.xMinimum(), box.yMinimum(), box.xMaximum(), box.yMaximum())]
        out.append({"handle": layer.name(), "geometry": {"type": "layer", "nums": [len(shapes), *reach]}})
        for f in shapes:
            for field in layer.fields():
                value = f[field.name()]
                if field.name() != "fid" and value not in (None, "") and str(value) != "NULL":
                    text = f"{layer.name()}: {field.name()} = {value}"
                    entry = {"type": "value", "row": f["fid"], "value": text}
                    out.append({"handle": f"{layer.name()} {f['fid']} {field.name()}", "geometry": entry})
    return out


class Maker:
    def __init__(self):
        self.project = QgsProject.instance()
        self.folder = ""

    def new(self, folder):
        self.project.clear()
        self.project.setCrs(WEB)
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
        self.folder = folder

    def layer(self, name):
        return self.project.mapLayersByName(name)[0]

    def step(self, s):
        cmd = s["cmd"]
        layer = self.layer(s["layer"]) if "layer" in s else None
        if cmd == "layer.addDataText":
            with tempfile.TemporaryDirectory() as tmp:
                with open(f"{tmp}/in.geojson", "w") as f:
                    f.write(s["text"])
                o = QgsVectorFileWriter.SaveVectorOptions()
                o.driverName, o.layerName, path = "GPKG", s["name"], f"{self.folder}/{s['name']}.gpkg"
                source = QgsVectorLayer(f"{tmp}/in.geojson", s["name"], "ogr")
                failed = QgsVectorFileWriter.writeAsVectorFormatV3(source, path, QgsCoordinateTransformContext(), o)
                if failed[0]:
                    raise RuntimeError(failed[1])
            self.project.addMapLayer(QgsVectorLayer(path, s["name"], "ogr"))
        elif cmd == "layer.color":
            layer.renderer().symbol().setColor(QColor(s["color"][:7]))
        elif cmd == "layer.outline":
            old = layer.renderer().symbol().color().name()
            look = {
                "color": old,
                "outline_color": s["color"],
                "outline_width": str(s["width"]),
                "outline_width_unit": "Pixel",
            }
            layer.renderer().setSymbol(QgsFillSymbol.createSimple(look))
        elif cmd == "layer.lineStrokes":
            stroke = s["strokes"][0]
            look = {
                "line_color": stroke["color"],
                "line_width": str(stroke["width"]),
                "line_width_unit": "Pixel",
                "capstyle": "round",
            }
            layer.renderer().setSymbol(QgsLineSymbol.createSimple(look))
        elif cmd == "labels.enable":
            layer.setLabelsEnabled(s["on"])
        elif cmd == "labels.field":
            how = QgsPalLayerSettings()
            how.fieldName = s["field"]
            how.placement = {
                0: QgsPalLayerSettings.OrderedPositionsAroundPoint,
                1: QgsPalLayerSettings.Curved,
                2: QgsPalLayerSettings.OverPoint,
            }[layer.geometryType()]
            how.centroidInside = how.centroidWhole = True
            layer.setLabeling(QgsVectorLayerSimpleLabeling(how))
        elif cmd == "labels.style":
            how = layer.labeling().settings()
            text, halo, font = QgsTextFormat(), QgsTextBufferSettings(), QFont("DejaVu Sans")
            font.setBold(s.get("bold", False))
            halo.setEnabled(True)
            halo.setSize(0.8)
            text.setFont(font)
            text.setSize(s["size"] * 0.8)
            text.setColor(QColor(s["color"]))
            text.setBuffer(halo)
            how.setFormat(text)
            layer.setLabeling(QgsVectorLayerSimpleLabeling(how))
        elif cmd == "fill":
            layer.startEditing()
            field = layer.fields().indexOf(s["field"])
            for k, value in enumerate(s["values"]):
                layer.changeAttributeValue(s["row"] + k + 1, field, value)
            if not layer.commitChanges():
                raise RuntimeError(str(layer.commitErrors()))
        elif cmd not in ("map.basemap", "map.goToXY", "map.setScale"):  # shows all layers on a blank map instead
            raise ValueError(f"no such command: {cmd}")

    def replay(self, parts, folder):
        self.new(folder)
        states = []
        for part in parts:
            for s in part:
                self.step(s)
            states.append(read(self.project))
        return states

    def build(self, start, folder):
        self.new(folder)
        for s in start:
            self.step(s)
        box = QgsRectangle()
        for layer in self.project.mapLayers().values():
            box.combineExtentWith(
                QgsCoordinateTransform(layer.crs(), WEB, self.project).transformBoundingBox(layer.extent())
            )
        box.scale(1.06)
        self.project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(box, WEB))
        if not self.project.write(f"{folder}/Project.qgz"):
            raise RuntimeError("the start project was not written")
        self.project.clear()
        return f"{folder}/Project.qgz"


if __name__ == "__main__":
    out, sys.stdout = sys.stdout, sys.stderr
    app = QgsApplication([], False)
    app.initQgis()
    maker = Maker()
    for line in sys.stdin:
        what, args = json.loads(line)
        try:
            reply = {"ok": True, "result": getattr(maker, what)(*args)}
        except Exception as ex:
            reply = {"ok": False, "error": repr(ex)}
        out.write(json.dumps(reply) + "\n")
        out.flush()

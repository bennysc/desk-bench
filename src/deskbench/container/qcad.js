// Runs inside QCAD, as a script the app itself loads. The harness puts a question in a file and gets JSON back in another:
// what is drawn, what is open and where things are on screen. It only changes the drawing before a run starts.
include("scripts/EAction.js");
include("scripts/File/NewFile/NewFile.js");

var bench = {dir: RSettings.getOriginalArguments().slice(-1)[0]};

bench.read = function(path) {
    var f = new QFile(path);
    f.open(new QIODevice.OpenMode(QIODevice.ReadOnly | QIODevice.Text));
    var s = new QTextStream(f);
    s.setCodec("UTF-8");
    var text = s.readAll();
    f.close();
    return text;
};

bench.write = function(path, text) {
    var f = new QFile(path + ".new");
    f.open(new QIODevice.OpenMode(QIODevice.WriteOnly | QIODevice.Text));
    var s = new QTextStream(f);
    s.setCodec("UTF-8");
    s.writeString(text);
    f.close();
    QFile.rename(path + ".new", path);
};

bench.xy = function(v) { return {x: v.x, y: v.y}; };
bench.deg = function(a) { return a * 180 / Math.PI; };

// One object, in the form CADCraft uses, so the same grader reads both.
bench.entity = function(e) {
    var g;
    if (isLineEntity(e)) {
        g = {type: "line", a: bench.xy(e.getStartPoint()), b: bench.xy(e.getEndPoint())};
    } else if (isCircleEntity(e)) {
        g = {type: "circle", center: bench.xy(e.getCenter()), radius: e.getRadius()};
    } else if (isArcEntity(e)) {
        var a = e.getStartAngle(), b = e.getEndAngle();
        g = {type: "arc", center: bench.xy(e.getCenter()), radius: e.getRadius(), start: e.isReversed() ? b : a, end: e.isReversed() ? a : b};
    } else if (isPolylineEntity(e)) {
        g = {type: "lwPolyline", closed: e.isClosed(), vertices: []};
        for (var i = 0; i < e.countVertices(); i++) {
            g.vertices.push({p: bench.xy(e.getVertexAt(i)), bulge: e.getBulgeAt(i)});
        }
    } else if (isTextEntity(e)) {
        g = {type: "text", insert: bench.xy(e.getAlignmentPoint()), height: e.getTextHeight(), rotation: e.getAngle(), value: e.getPlainText()};
    } else {
        var box = e.getBoundingBox();
        g = {type: "kind " + e.getType(), box: [box.c1.x, box.c1.y, box.c2.x, box.c2.y]};
    }
    return {handle: String(e.getId()), geometry: g};
};

bench.entities = function(doc) {
    return doc.queryAllEntities().map(function(id) { return bench.entity(doc.queryEntity(id)); });
};

// Commands for start files and goals.
bench.step = function(doc, di, s, names) {
    var v = function(p) { return new RVector(p[0], p[1]); };
    var made = [], op, i;
    if (s.cmd === "move" || s.cmd === "rotate" || s.cmd === "erase") {
        op = s.cmd === "erase" ? new RDeleteObjectsOperation() : new RModifyObjectsOperation();
        s.handles.forEach(function(ref) {
            names[ref.slice(1)].forEach(function(id) {
                var e = doc.queryEntity(Number(id));
                if (s.cmd === "erase") { op.deleteObject(e); return; }
                if (s.cmd === "move") { e.move(v(s.delta)); } else { e.rotate(s.angle * Math.PI / 180, v(s.base)); }
                op.addObject(e, false);
            });
        });
        di.applyOperation(op);
        return;
    }
    if (s.cmd === "explode") {
        op = new RDeleteObjectsOperation();
        s.handles.forEach(function(ref) {
            (ref.charAt(0) === "@" ? names[ref.slice(1)] : [ref]).forEach(function(id) {
                var e = doc.queryEntity(Number(id));
                e.getExploded().forEach(function(shape) { made.push(shapeToEntity(doc, shape)); });
                op.deleteObject(e);
            });
        });
        di.applyOperation(op);
    } else if (s.cmd === "line") {
        for (i = 0; i + 1 < s.points.length; i++) {
            made.push(new RLineEntity(doc, new RLineData(v(s.points[i]), v(s.points[i + 1]))));
        }
    } else if (s.cmd === "circle") {
        made.push(new RCircleEntity(doc, new RCircleData(v(s.center), s.radius)));
    } else if (s.cmd === "rectang" || s.cmd === "pline") {
        var a = s.p1, b = s.p2, corners = s.vertices || [a, [b[0], a[1]], b, [a[0], b[1]]];
        var p = new RPolylineEntity(doc, new RPolylineData());
        corners.forEach(function(c) { p.appendVertex(v(c.p || c), c.bulge || 0); });
        p.setClosed(s.cmd === "rectang" || Boolean(s.closed));
        made.push(p);
    } else if (s.cmd === "text") {
        made.push(new RTextEntity(doc, new RTextData(v(s.at), v(s.at), s.height, 0, RS.VAlignBase, RS.HAlignLeft, RS.LeftToRight, RS.Exact, 1, s.text, "Standard", false, false, 0, true)));
    } else {
        throw new Error("no such command: " + s.cmd);
    }
    var before = doc.queryAllEntities();
    op = new RAddObjectsOperation();
    made.forEach(function(e) { op.addObject(e, false); });
    di.applyOperation(op);
    if (s.id) {
        names[s.id] = doc.queryAllEntities().filter(function(id) { return before.indexOf(id) < 0; }).map(String);
    }
};

// Runs lists of commands on a drawing that is never shown. Returns the objects and the names after each list.
bench.replay = function(parts, save) {
    var doc = new RDocument(new RMemoryStorage(), new RSpatialIndexSimple()), di = new RDocumentInterface(doc);
    var names = {}, out = {states: [], names: []};
    parts.forEach(function(part) {
        part.forEach(function(s) { bench.step(doc, di, s, names); });
        out.states.push(bench.entities(doc));
        out.names.push(JSON.parse(JSON.stringify(names)));
    });
    if (save && !di.exportFile(save, "DXF 2000")) { throw new Error("the start file was not written"); }
    return out;
};

bench.open = function(path) {
    if (!isNull(EAction.getDocument())) {
        EAction.getDocument().setModified(false);  // or it asks whether to save
    }
    var area = RMainWindowQt.getMainWindow().getMdiArea();
    area.closeAllSubWindows();
    NewFile.createMdiChild(path);
};

bench.view = function() { return EAction.getGraphicsView(); };

bench.windows = function() {
    return QApplication.topLevelWidgets().filter(function(w) { return w.visible && w.windowTitle; });
};

// Fills the screen. The Property Editor starts as a loose window on a small screen, so it is put in its usual place.
bench.windows_ready = function() {
    var main = RMainWindowQt.getMainWindow(), dock = main.findChild("PropertyEditorDock");
    dock.floating = false;
    main.showMaximized();
    return true;
};

bench.drawn = function() {
    var doc = EAction.getDocument();
    return isNull(doc) ? [] : bench.entities(doc);
};

bench.zoom = function(p1, p2) {
    bench.view().zoomTo(new RBox(new RVector(p1[0], p1[1]), new RVector(p2[0], p2[1])), 0);
};

bench.middle = function(w, x, y) {
    var g = w.mapToGlobal(new QPoint(x, y));
    return [g.x(), g.y()];
};

// The middle of a control, by the name the app gives it. An open dialog comes first.
bench.control = function(name) {
    var all = bench.windows().reverse();
    for (var i = 0; i < all.length; i++) {
        var w = all[i].findChild(name);
        if (w && w.visible) { return bench.middle(w, Math.floor(w.width / 2), Math.floor(w.height / 2)); }
    }
    throw new Error("no control named " + name);
};

bench.pixel = function(x, y) {
    var p = bench.view().mapToView(new RVector(x, y));
    return bench.middle(RMainWindowQt.getMainWindow().findChild("GraphicsView"), Math.round(p.x), Math.round(p.y));
};

// Whatever can be seen to change, cheap enough to ask many times a second.
bench.look = function() {
    var di = EAction.getDocumentInterface(), main = RMainWindowQt.getMainWindow();
    if (isNull(di)) { return {doing: "no drawing", dialogs: [], shown: []}; }
    var doc = di.getDocument(), a = di.getCurrentAction(), box = bench.view().getBox(), gui = isNull(a) ? undefined : a.getGuiAction();
    return {
        doing: isNull(a) || isNull(gui) ? "" : String(gui.text).replace(/&/g, "").split("\t")[0],
        prompt: main.findChild("CommandLabel").text,
        buffer: main.findChild("CommandEdit").text,
        dialogs: bench.windows().map(function(w) { return w.windowTitle; }).filter(function(t) { return t !== main.windowTitle; }),
        menu: isNull(QApplication.activePopupWidget()) ? "" : String(QApplication.activePopupWidget().title),
        selected: doc.querySelectedEntities().length,
        objects: doc.queryAllEntities().length,
        undo: doc.getStorage().getLastTransactionId(),
        view: [box.c1.x, box.c1.y, box.c2.x, box.c2.y],
        history: main.findChild("History").plainText.slice(-600)
    };
};

// The parts of the app in which a model could write programs.
bench.noScripts = function() {
    ["EcmaScriptShell/EcmaScriptShell.js", "RunScript/RunScript.js"].forEach(function(file) {
        var action = RGuiAction.getByScriptFile("scripts/Misc/MiscDevelopment/" + file);
        if (isNull(action)) { throw new Error("no action for " + file); }
        action.setShortcuts([]);
        action.setDefaultCommands([]);
        action.setEnabled(false);
        action.visible = false;
    });
};

bench.timer = new QTimer();
bench.timer.timeout.connect(function() {
    var ask = bench.dir + "/ask", reply;
    if (!QFile.exists(ask)) { return; }
    var q = JSON.parse(bench.read(ask));
    QFile.remove(ask);
    try {
        reply = {ok: true, result: bench[q[0]].apply(bench, q[1])};
    } catch (e) {
        reply = {ok: false, error: String(e) + " in line " + e.lineNumber};
    }
    bench.write(bench.dir + "/answer", JSON.stringify(reply));
});
bench.timer.start(10);

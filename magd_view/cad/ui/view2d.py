"""2D viewers: DXF/DWG drawings, SVG, images and PDF. Pan, zoom to cursor, fit, layers and measuring."""
import os, math
from PySide6.QtCore import QTimer, Qt, QPointF, QRectF, Signal
from PySide6.QtGui import QPainter, QPen, QColor, QTransform, QPixmap, QBrush, QFont
from PySide6.QtWidgets import (QGraphicsView, QGraphicsScene, QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QListWidget,
                               QListWidgetItem, QLabel, QComboBox, QGraphicsLineItem, QGraphicsSimpleTextItem, QToolTip)

from ...ui import theme
from .common import tool, button_row, section_label, info_html


class ZoomView(QGraphicsView):
    """QGraphicsView with wheel zoom to cursor, drag to pan, double-click to fit and an optional measure tool."""
    measured = Signal(float, float, float)
    hovered = Signal(QPointF)

    def __init__(self, scene=None, flip_y=False, parent=None):
        super().__init__(parent)
        self.setScene(scene or QGraphicsScene())
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.SmartViewportUpdate)
        self.setMouseTracking(True)
        self.flip_y = flip_y
        self.measuring = False
        self.unit = "mm"; self.unit_scale = 1.0
        self._m = []; self._mitems = []

    def setScene(self, scene):
        self._scene_ref = scene          # a view doesn't own its scene; keep it alive
        super().setScene(scene)

    def fit(self):
        r = self.scene().itemsBoundingRect()
        if not self.isVisible() or self.viewport().width() < 50 or self.viewport().height() < 50:
            self._fit_pending = True      # 0.6.0 bug: fitting a hidden tab at zero size left a blank canvas
            return
        self._fit_pending = False
        if r.isValid() and r.width() > 0:
            self.resetTransform()
            if self.flip_y:
                self.scale(1, -1)
            self.fitInView(r.adjusted(-r.width() * .03, -r.height() * .03, r.width() * .03, r.height() * .03), Qt.KeepAspectRatio)

    def showEvent(self, e):
        super().showEvent(e)
        if getattr(self, "_fit_pending", False):
            QTimer.singleShot(0, self.fit)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if getattr(self, "_fit_pending", False):
            QTimer.singleShot(0, self.fit)

    def wheelEvent(self, e):
        f = 1.2 if e.angleDelta().y() > 0 else 1 / 1.2
        self.scale(f, f)

    def mouseDoubleClickEvent(self, e):
        self.fit()

    def set_measure(self, on):
        self.measuring = on; self._clear()
        self.setDragMode(QGraphicsView.NoDrag if on else QGraphicsView.ScrollHandDrag)
        self.viewport().setCursor(Qt.CrossCursor if on else Qt.OpenHandCursor)

    def _clear(self):
        for it in self._mitems:
            self.scene().removeItem(it)
        self._mitems, self._m = [], []

    def mousePressEvent(self, e):
        if self.measuring and e.button() == Qt.LeftButton:
            p = self.mapToScene(e.position().toPoint())
            if len(self._m) >= 2:
                self._clear()
            self._m.append(p)
            pen = QPen(QColor(theme.LIMIT)); pen.setCosmetic(True); pen.setWidthF(2)
            r = 6 / max(self.transform().m11(), 1e-9)
            dot = self.scene().addEllipse(p.x() - r, p.y() - r, 2 * r, 2 * r, pen); self._mitems.append(dot)
            if len(self._m) == 2:
                a, b = self._m
                ln = self.scene().addLine(a.x(), a.y(), b.x(), b.y(), pen); self._mitems.append(ln)
                dx, dy = (b.x() - a.x()) * self.unit_scale, (b.y() - a.y()) * self.unit_scale
                d = math.hypot(dx, dy)
                t = self.scene().addSimpleText(f"{d:.3f} {self.unit}"); t.setBrush(QBrush(QColor(theme.LIMIT)))
                t.setFlag(t.GraphicsItemFlag.ItemIgnoresTransformations); t.setPos((a + b) / 2); self._mitems.append(t)
                self.measured.emit(d, abs(dx), abs(dy))
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        self.hovered.emit(self.mapToScene(e.position().toPoint()))
        super().mouseMoveEvent(e)


def svg_item(svg_text):
    """A crisp vector item whose scene units are the SVG's own (mm for KiCad, Gerber and schematic SVGs)."""
    from PySide6.QtSvgWidgets import QGraphicsSvgItem
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtCore import QByteArray
    import re
    r = QSvgRenderer(QByteArray(svg_text.encode()))
    it = QGraphicsSvgItem(); it.setSharedRenderer(r); it._renderer = r
    m = re.search(r'viewBox="([^"]+)"', svg_text)
    if m:
        x, y, w, h = [float(v) for v in m.group(1).split()]
        br = it.boundingRect()
        if br.width() > 0:
            it.setScale(w / br.width())
        it.setPos(x, y)
    it.setCacheMode(it.CacheMode.NoCache)
    return it


class DrawingViewer(QWidget):
    """DXF / DWG with layers and layouts; SVG and images as they are."""
    status = Signal(str)

    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = path; self.doc = None; self.hidden = set(); self.layout_name = "Model"
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        self.view = ZoomView(flip_y=False)
        self.b_measure = tool("MEASURE", "Click two points", checkable=True, cb=self.view.set_measure)
        self.c_layout = QComboBox(); self.c_layout.currentTextChanged.connect(self._layout)
        self.b_bg = tool("WHITE PAPER", "Draw on white instead of black", checkable=True, checked=(theme.NAME == "light"),
                         cb=lambda _: self.redraw())
        lay.addWidget(button_row(tool("FIT", cb=self.view.fit), tool("+", cb=lambda: self.view.scale(1.25, 1.25)),
                                 tool("−", cb=lambda: self.view.scale(0.8, 0.8)), None, self.b_measure, None, QLabel("Sheet"), self.c_layout, self.b_bg))
        split = QSplitter(Qt.Horizontal); split.addWidget(self.view)
        side = QWidget(); v = QVBoxLayout(side); v.setContentsMargins(8, 6, 8, 6)
        v.addWidget(section_label("Layers")); self.layers = QListWidget(); self.layers.itemChanged.connect(self._layer_toggled)
        v.addWidget(self.layers, 1)
        v.addWidget(section_label("Drawing")); self.facts = QLabel(""); self.facts.setWordWrap(True); v.addWidget(self.facts)
        side.setMinimumWidth(240); split.addWidget(side); split.setSizes([1000, 260]); split.setStretchFactor(0, 1)
        lay.addWidget(split, 1)
        self.view.measured.connect(lambda d, dx, dy: self.status.emit(f"Distance {d:.4f} {self.view.unit}   ΔX {dx:.4f}   ΔY {dy:.4f}"))

    def load(self):
        """Read the file (can run off the screen thread)."""
        from .. import draw2d, formats
        e = formats.ext_of(self.path)
        if e in (".dxf", ".dwg"):
            p = draw2d.dwg_to_dxf(self.path) if e == ".dwg" else self.path
            self.doc, self.audit = draw2d.read_dxf(p)
            self.info = draw2d.dxf_facts(self.doc)
        return self

    def show_loaded(self):
        from .. import formats
        e = formats.ext_of(self.path)
        if self.doc is not None:
            self.view.flip_y = True          # DXF y runs up, the screen's runs down
            self.view.unit = self.info["units"] if self.info["units"] not in ("not set", "other") else "units"
            self.layers.blockSignals(True); self.layers.clear()
            for l in self.info["layers"]:
                it = QListWidgetItem(f"{l['name']}   ({l['count']})"); it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Checked if l["on"] else Qt.Unchecked); it.setData(Qt.UserRole, l["name"])
                if not l["on"]: self.hidden.add(l["name"])
                self.layers.addItem(it)
            self.layers.blockSignals(False)
            self.c_layout.blockSignals(True); self.c_layout.clear(); self.c_layout.addItems(self.info["layouts"]); self.c_layout.blockSignals(False)
            self.facts.setText(info_html(os.path.basename(self.path), {"Version": self.info["version"], "Entities": self.info["entities"],
                                                                        "Units": self.info["units"], "Layers": len(self.info["layers"])},
                                         "Colours, layers and text exactly as in the file."))
            self.redraw()
            self.status.emit(f"DXF {self.info['version']}   ·   {self.info['entities']} entities   ·   {len(self.info['layers'])} layers   ·   units: {self.info['units']}")
        else:
            sc = self.view.scene(); sc.clear()
            if e == ".svg":
                import re
                text = open(self.path, encoding="utf-8", errors="replace").read()
                sc.addItem(svg_item(text))
                self.view.unit = "mm" if re.search(r'<svg[^>]*\swidth="[\d.]+mm"', text) else "units"
                self.view.setBackgroundBrush(QColor("#ffffff"))
                self.status.emit("SVG drawing")
            else:
                pm = QPixmap(self.path); sc.addPixmap(pm); self.status.emit(f"Image {pm.width()} × {pm.height()} px")
                self.view.unit = "px"
            self.c_layout.setVisible(False)
            br = self.view.scene().itemsBoundingRect()
            self.facts.setText(info_html(os.path.basename(self.path), {"Size": f"{br.width():.1f} × {br.height():.1f} {self.view.unit}"},
                                         "Shown exactly as the file draws it."))
            self.view.fit()

    def redraw(self):
        from .. import draw2d
        sc = QGraphicsScene(); dark = not self.b_bg.isChecked()
        draw2d.draw_dxf(self.doc, sc, layout=self.layout_name, hidden=self.hidden, dark_bg=dark)
        self.view.setScene(sc)
        self.view.setBackgroundBrush(QColor("#060607" if dark else "#ffffff"))
        self.view.fit()

    def _layout(self, name):
        if name:
            self.layout_name = name; self.redraw()

    def _layer_toggled(self, it):
        n = it.data(Qt.UserRole)
        (self.hidden.discard if it.checkState() == Qt.Checked else self.hidden.add)(n)
        self.redraw()


class PdfViewer(QWidget):
    status = Signal(str)

    def __init__(self, path, parent=None):
        super().__init__(parent)
        from PySide6.QtPdf import QPdfDocument
        from PySide6.QtPdfWidgets import QPdfView
        self.path = path
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        self.doc = QPdfDocument(self); self.view = QPdfView(self); self.view.setDocument(self.doc)
        self.view.setPageMode(QPdfView.PageMode.MultiPage); self.view.setZoomMode(QPdfView.ZoomMode.FitInView)
        def z(f):
            self.view.setZoomMode(QPdfView.ZoomMode.Custom); self.view.setZoomFactor(self.view.zoomFactor() * f)
        lay.addWidget(button_row(tool("FIT PAGE", cb=lambda: self.view.setZoomMode(QPdfView.ZoomMode.FitInView)),
                                 tool("FIT WIDTH", cb=lambda: self.view.setZoomMode(QPdfView.ZoomMode.FitToWidth)),
                                 tool("+", cb=lambda: z(1.25)), tool("−", cb=lambda: z(0.8))))
        lay.addWidget(self.view, 1)

    def load(self):
        return self

    def show_loaded(self):
        self.doc.load(self.path)
        self.status.emit(f"PDF   ·   {self.doc.pageCount()} page{'s' if self.doc.pageCount() != 1 else ''}   ·   vector, zoom stays sharp")

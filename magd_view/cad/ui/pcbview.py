"""PCB viewer: layout (realistic or per-layer colours, top or bottom), the 3D board, and the schematic."""
import os
from PySide6.QtCore import Qt, Signal, QPointF
from PySide6.QtGui import QColor, QCursor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QStackedWidget, QListWidget, QListWidgetItem, QLabel,
                               QComboBox, QLineEdit, QToolTip, QGraphicsScene)

from ...ui import theme
from .common import tool, button_row, segmented, section_label, info_html
from .view2d import ZoomView, svg_item


def _pixmap_item(img, vb):
    """The board picture as a scene item in mm, sharp when zoomed in (smooth scaling)."""
    from PySide6.QtGui import QImage, QPixmap
    from PySide6.QtWidgets import QGraphicsPixmapItem
    h, w = img.shape[:2]
    qi = QImage(img.tobytes(), w, h, 3 * w, QImage.Format_RGB888).copy()
    it = QGraphicsPixmapItem(QPixmap.fromImage(qi))
    it.setTransformationMode(Qt.SmoothTransformation)
    it.setScale(vb[2] / w); it.setPos(vb[0], vb[1])
    return it


def render_sheets(path):
    from .. import schematic
    return [(f, schematic.render(f)) for f in schematic.sheets_of(path)]


class SchematicViewer(QWidget):
    status = Signal(str)

    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = path; self.sheets = []; self.cur = None
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        self.view = ZoomView(); self.view.setBackgroundBrush(QColor("#f5f4ef"))
        self.c_sheet = QComboBox(); self.c_sheet.currentIndexChanged.connect(self._sheet)
        self.find = QLineEdit(); self.find.setPlaceholderText("Find part, e.g. U3"); self.find.returnPressed.connect(self._find)
        self.find.setMaximumWidth(200)
        lay.addWidget(button_row(tool("FIT", cb=self.view.fit), tool("+", cb=lambda: self.view.scale(1.25, 1.25)),
                                 tool("−", cb=lambda: self.view.scale(0.8, 0.8)), None, QLabel("Sheet"), self.c_sheet, None, self.find))
        split = QSplitter(Qt.Horizontal); split.addWidget(self.view)
        side = QWidget(); v = QVBoxLayout(side); v.setContentsMargins(8, 6, 8, 6)
        v.addWidget(section_label("Part")); self.info = QLabel("Point at a symbol to see its fields."); self.info.setWordWrap(True)
        self.info.setAlignment(Qt.AlignTop); self.info.setTextInteractionFlags(Qt.TextSelectableByMouse); v.addWidget(self.info, 1)
        side.setMinimumWidth(240); split.addWidget(side); split.setSizes([1000, 260]); split.setStretchFactor(0, 1)
        lay.addWidget(split, 1)
        self.view.hovered.connect(self._hover)

    def load(self):
        self.sheets = render_sheets(self.path)
        return self

    def show_loaded(self):
        self.c_sheet.blockSignals(True); self.c_sheet.clear()
        for f, r in self.sheets:
            self.c_sheet.addItem(os.path.basename(f))
        self.c_sheet.blockSignals(False)
        self._sheet(0)

    def _sheet(self, i):
        if i < 0 or i >= len(self.sheets): return
        f, r = self.sheets[i]; self.cur = r
        sc = QGraphicsScene(); sc.addItem(svg_item(r["svg"])); self.view.setScene(sc); self.view.fit()
        self.status.emit(f"KiCad schematic   ·   {os.path.basename(f)}   ·   {len(r['symbols'])} parts   ·   {len(self.sheets)} sheet(s)"
                         + (f"   ·   {r['title']}" if r["title"] else ""))

    def _sym_at(self, p):
        if not self.cur: return None
        best = None
        for s in self.cur["symbols"]:
            x0, y0, x1, y1 = s["box"]
            if x0 - 0.8 <= p.x() <= x1 + 0.8 and y0 - 0.8 <= p.y() <= y1 + 0.8:
                a = (x1 - x0) * (y1 - y0)
                if best is None or a < best[0]: best = (a, s)
        return best[1] if best else None

    def _hover(self, p):
        s = self._sym_at(p)
        if s:
            html = info_html(s["ref"], s["fields"], "Fields from the schematic file")
            self.info.setText(html); QToolTip.showText(QCursor.pos(), html, self.view)
        else:
            QToolTip.hideText()

    def _find(self):
        t = self.find.text().strip().upper()
        for i, (f, r) in enumerate(self.sheets):
            for s in r["symbols"]:
                if s["ref"].upper() == t:
                    if self.c_sheet.currentIndex() != i: self.c_sheet.setCurrentIndex(i)
                    x0, y0, x1, y1 = s["box"]
                    from PySide6.QtCore import QRectF
                    self.view.fitInView(QRectF(x0 - 15, y0 - 12, x1 - x0 + 30, y1 - y0 + 24), Qt.KeepAspectRatio)
                    self.info.setText(info_html(s["ref"], s["fields"], "Fields from the schematic file")); return
        self.status.emit(f"No part called {t} in this schematic")


class PcbViewer(QWidget):
    """A KiCad board (.kicad_pcb) or a Gerber set: 2D layout, 3D board, and the schematic when one is beside the board."""
    status = Signal(str)

    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = path; self.asm = None; self.stack = None; self.sch_path = None; self._sheets = None
        from PySide6.QtCore import QSettings
        d = QSettings().value("cad/model_dirs", []) or []
        self.model_dirs = [x for x in (d if isinstance(d, list) else [d]) if x]
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        self.mode = segmented(["2D LAYOUT", "3D BOARD", "SCHEMATIC"], self._mode)
        self.side_btn = segmented(["TOP", "BOTTOM"], self._side)
        self.look = segmented(["REALISTIC", "LAYER COLOURS"], self._look)
        self.b_measure = tool("MEASURE", "Click two points", checkable=True)
        self.bar2d = button_row(self.side_btn, None, self.look, None, self.b_measure, stretch=False)
        lay.addWidget(button_row(self.mode, None, self.bar2d))
        self.pages = QStackedWidget(); lay.addWidget(self.pages, 1)
        # 2D
        w2 = QWidget(); h = QHBoxLayout(w2); h.setContentsMargins(0, 0, 0, 0)
        split = QSplitter(Qt.Horizontal)
        self.view = ZoomView(); self.view.setBackgroundBrush(QColor(theme.BG))
        self.b_measure.toggled.connect(self.view.set_measure)
        self.view.measured.connect(lambda d, dx, dy: self.status.emit(f"Distance {d:.3f} mm   ΔX {dx:.3f}   ΔY {dy:.3f}"))
        self.view.hovered.connect(self._hover2d)
        split.addWidget(self.view)
        side = QWidget(); v = QVBoxLayout(side); v.setContentsMargins(8, 6, 8, 6)
        v.addWidget(section_label("Layers")); self.layers = QListWidget(); self.layers.itemChanged.connect(self._layer_toggled); v.addWidget(self.layers, 2)
        v.addWidget(section_label("Board")); self.board_info = QLabel(""); self.board_info.setWordWrap(True); v.addWidget(self.board_info)
        v.addWidget(section_label("Part")); self.part_info = QLabel("Point at a part."); self.part_info.setWordWrap(True)
        self.part_info.setAlignment(Qt.AlignTop); v.addWidget(self.part_info, 1)
        side.setMinimumWidth(250); split.addWidget(side); split.setSizes([1000, 280]); split.setStretchFactor(0, 1)
        h.addWidget(split); self.pages.addWidget(w2)
        self.v3 = None; self.sv = None
        self._items = {}

    def load(self):
        from .. import kicad, gerber, formats
        if formats.ext_of(self.path) == ".kicad_pcb":
            self.asm = kicad.board_assembly(self.path, extra_model_dirs=self.model_dirs)
            self.stack = self.asm.stack
            sch = os.path.splitext(self.path)[0] + ".kicad_sch"
            self.sch_path = sch if os.path.isfile(sch) else None
            self.kind = "kicad"
        else:
            self.stack = gerber.open_set(self.path)
            name = os.path.basename(self.path.rstrip("/\\"))
            self.asm = gerber.board_assembly(self.stack, name=name)
            self.kind = "gerber"
        st = kicad.stackup(self.path) if self.kind == "kicad" else {}
        self.imgs = {side: kicad.board_image(self.stack, side, 6144, st.get("mask"), st.get("silk"), st.get("finish"))
                     for side in ("top", "bottom")}
        self.layer_svgs = kicad.stack_layers(self.stack)
        self._sheets = render_sheets(self.sch_path) if self.sch_path else None
        return self

    def show_loaded(self):
        sc = QGraphicsScene()
        self._items = {side: _pixmap_item(*self.imgs[side]) for side in ("top", "bottom")}
        for it in self._items.values(): sc.addItem(it)
        self._layer_items = []
        self.layers.blockSignals(True); self.layers.clear()
        for name, svg in self.layer_svgs:
            it = svg_item(svg); sc.addItem(it); it.setVisible(False); self._layer_items.append((name, it))
            li = QListWidgetItem(name); li.setFlags(li.flags() | Qt.ItemIsUserCheckable); li.setCheckState(Qt.Checked); self.layers.addItem(li)
        self.layers.blockSignals(False)
        self.view.setScene(sc)
        self._side(0); self._look(0)
        b = self.asm.parts[0].props
        self.board_info.setText(info_html("Board", {k: v for k, v in b.items() if k != "Name"}, "From the board file" if self.kind == "kicad" else "From the Gerbers"))
        from .view3d import Viewer3D
        self.v3 = Viewer3D(); self.v3.status.connect(self.status); self.pages.addWidget(self.v3)
        self._3d_ready = False
        if self._sheets:
            self.sv = SchematicViewer(self.sch_path); self.sv.sheets = self._sheets
            self.sv.status.connect(self.status); self.pages.addWidget(self.sv); self.sv.show_loaded()
        else:
            self.mode.buttons[2].setEnabled(False)
            self.mode.buttons[2].setToolTip("No schematic: put the .kicad_sch next to the board file" if self.kind == "kicad"
                                            else "Gerbers don't contain a schematic")
        self.view.fit()
        self._facts2d()

    def _facts2d(self):
        b = self.asm.parts[0].props
        bits = ["KiCad board" if self.kind == "kicad" else "Gerber + drill set", b.get("Size", ""), b.get("Thickness", "")]
        if self.kind == "kicad":
            parts = self.asm.parts[1:]
            real = sum(1 for p in parts if p.props.get("3D model") and "(not found)" not in p.props["3D model"]
                       and p.props["3D model"] != "none in file")
            bits.append(f"{len(parts)} parts, {real} with a 3D model")
        self.status.emit("   ·   ".join(x for x in bits if x))

    def _mode(self, i):
        self.bar2d.setVisible(i == 0)
        if i == 1 and not getattr(self, "_3d_ready", False):
            self.v3.set_assembly(self.asm); self._3d_ready = True
        self.pages.setCurrentIndex(min(i, self.pages.count() - 1) if i < 2 else (2 if self.sv is not None else 0))
        if i == 0: self._facts2d()
        elif i == 1: self.status.emit(self.v3._facts())
        elif self.sv is not None: self.sv._sheet(self.sv.c_sheet.currentIndex())

    def _side(self, i):
        self.cur_side = "top" if i == 0 else "bottom"
        self.view.resetTransform()
        if self.cur_side == "bottom":
            self.view.scale(-1, 1)
        self._look(getattr(self, "_look_i", 0)); self.view.fit()

    def _look(self, i):
        self._look_i = i
        for k, it in self._items.items():
            it.setVisible(i == 0 and k == self.cur_side)
        rows = {self.layers.item(r).text(): self.layers.item(r) for r in range(self.layers.count())}
        for name, it in getattr(self, "_layer_items", []):
            on_side = name.startswith(self.cur_side) or not name.startswith(("top", "bottom"))
            it.setVisible(i == 1 and on_side and rows[name].checkState() == Qt.Checked)
            it.setZValue({"copper": 1, "mask": 2, "paste": 3, "silk": 4, "outline": 5, "drill": 6}.get(name.split()[-1], 3) + (0 if on_side else -10))
        self.layers.setEnabled(i == 1)
        self.view.setBackgroundBrush(QColor(theme.BG if i == 0 else "#0b0b0c"))

    def _layer_toggled(self, li):
        self._look(self._look_i)

    def _hover2d(self, p):
        if self.kind != "kicad" or self.asm is None:
            return
        # scene (SVG) y runs down from the board's top edge; board 3D y is minus KiCad y
        x, y = p.x(), -p.y()
        best = None
        for part in self.asm.parts[1:]:
            b = part.mesh.bounds
            if b[0] <= x <= b[1] and b[2] <= y <= b[3]:
                a = (b[1] - b[0]) * (b[3] - b[2])
                if best is None or a < best[0]: best = (a, part)
        if best:
            pr = best[1]; html = info_html(pr.name, pr.props, "From the board file")
            self.part_info.setText(html); QToolTip.showText(QCursor.pos(), info_html(pr.name, {k: pr.props.get(k) for k in ("Value", "Footprint", "Side")}), self.view)
        else:
            QToolTip.hideText()

    def close_view(self):
        if self.v3 is not None: self.v3.close_view()

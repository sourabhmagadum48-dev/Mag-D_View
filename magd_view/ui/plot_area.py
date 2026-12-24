"""Stacked strips sharing one time axis, cursors and the overview bar."""
import math
import time
from dataclasses import dataclass, field

import pyqtgraph as pg
from PySide6.QtCore import QPoint, QPointF, Qt, QTimer, Signal
from PySide6.QtWidgets import QComboBox, QLabel, QVBoxLayout, QWidget

from ..model import marks
from ..model.channel import samples_axis, x_text
from ..view.decimate import decimate
from . import theme

RAW_DOTS = 0.25  # with sample dots on, draw them when fewer than this many samples per pixel
COUNT_CAP = 20_000_000  # count limit crossings only when this few samples are in view
NEAR_PX = 8  # a marker or limit this close to the pointer counts as "this one"


class StripViewBox(pg.ViewBox):
    """Left drag: zoom to the dragged time span. Shift+drag: pan.
    Wheel: zoom time around the pointer. Ctrl+wheel: zoom this strip's Y.
    Double-click: fit all. Right-click: plot menu. Click: clear the measure."""
    sigZoomRequest = Signal(float, float)
    sigFitRequest = Signal()
    sigUserY = Signal()
    sigContext = Signal(float, float, QPoint)   # time, value, screen position
    sigClick = Signal()

    def __init__(self):
        super().__init__(enableMenu=False)
        self.setMouseEnabled(x=True, y=False)
        self.disableAutoRange()

    def mouseDragEvent(self, ev, axis=None):
        if ev.button() != Qt.LeftButton:
            ev.ignore()
            return
        ev.accept()
        if ev.modifiers() & Qt.ShiftModifier:
            p0 = self.mapToView(ev.lastPos())
            p1 = self.mapToView(ev.pos())
            self.translateBy(x=p0.x() - p1.x())
            return
        x0, x1 = ev.buttonDownPos().x(), ev.pos().x()
        if ev.isFinish():
            self.rbScaleBox.hide()
            if abs(x1 - x0) > 4:
                a = self.mapToView(QPointF(min(x0, x1), 0)).x()
                b = self.mapToView(QPointF(max(x0, x1), 0)).x()
                self.sigZoomRequest.emit(a, b)
        else:
            self.updateScaleBox(QPointF(x0, 0), QPointF(x1, self.height()))

    def wheelEvent(self, ev, axis=None):
        if ev.modifiers() & Qt.ControlModifier:
            s = 1.15 ** (-ev.delta() / 120)
            self.scaleBy(y=s, center=self.mapToView(ev.pos()))
            self.sigUserY.emit()
            ev.accept()
        else:
            super().wheelEvent(ev, axis)

    def mouseClickEvent(self, ev):
        if ev.double() and ev.button() == Qt.LeftButton:
            ev.accept()
            self.sigFitRequest.emit()
        elif ev.button() == Qt.RightButton:
            ev.accept()
            p = self.mapSceneToView(ev.scenePos())
            sp = ev.screenPos()
            self.sigContext.emit(p.x(), p.y(), QPoint(int(sp.x()), int(sp.y())))
        elif ev.button() == Qt.LeftButton:
            ev.accept()
            self.sigClick.emit()
        else:
            ev.ignore()


@dataclass
class Strip:
    plot: pg.PlotItem
    vb: StripViewBox
    chans: list
    curves: dict = field(default_factory=dict)
    lines: list = field(default_factory=list)
    yauto: bool = True
    limit_items: list = field(default_factory=list)   # (Limit, InfiniteLine)

    @property
    def sid(self):
        return self.chans[0].strip if self.chans else -1


def strip_units(chans):
    """The units of a strip's channels, each once, in order: "bar" or "bar, K"."""
    seen = []
    for c in chans:
        u = (c.unit or "").strip()
        if u and u not in seen:
            seen.append(u)
    return ", ".join(seen)


def _tick_font(px=11):
    from .icons import num_font
    return num_font(px)


class Overview(pg.PlotWidget):
    """The whole record in a thin bar under the strips. A dropdown on its left picks the channel."""
    sigJump = Signal(float)
    PICK_W = 236   # width kept free on the left for the dropdown

    def __init__(self):
        super().__init__()
        self.setFixedHeight(56)
        self.hideAxis("left")
        self.hideAxis("bottom")
        self.setMouseEnabled(False, False)
        self.setMenuEnabled(False)
        self.hideButtons()
        self.getPlotItem().setContentsMargins(self.PICK_W + 10, 2, 4, 2)
        self.cap = QLabel("OVERVIEW", self)
        self.cap.move(10, 3)
        self.pick = QComboBox(self)
        self.pick.setToolTip("Channel shown in the overview")
        self.pick.setGeometry(8, 22, self.PICK_W - 8, 26)
        self.curve = self.plot()
        self.region = pg.LinearRegionItem()
        self.addItem(self.region)
        self.apply_theme()
        self.scene().sigMouseClicked.connect(self._click)
        self.ch = None

    def apply_theme(self):
        self.setBackground(theme.BG)
        self.curve.setPen(pg.mkPen(theme.MUTE, width=1))
        self.region.setBrush(pg.mkBrush(theme.ACC + "1c"))
        self.region.setHoverBrush(pg.mkBrush(theme.ACC + "33"))
        for ln in self.region.lines:
            ln.setPen(pg.mkPen(theme.ACC, width=1.5))
            ln.setHoverPen(pg.mkPen(theme.ACC, width=3))
        self.cap.setStyleSheet(f"background:transparent; color:{theme.DISABLED}; font-size:10px; "
                               f"letter-spacing:2px; font-family:{theme.MONO};")
        self.cap.adjustSize()

    def set_channel(self, ch, ta, tb):
        self.ch = ch
        if ch is None:
            self.curve.setData([], [])
            return
        d = decimate(ch, ta, tb, max(300, self.width()))
        self.curve.setData(d.x, d.y)
        self.setXRange(ta, tb, padding=0)
        if math.isfinite(d.ymin):
            pad = (d.ymax - d.ymin) * 0.1 or 0.5
            self.setYRange(d.ymin - pad, d.ymax + pad, padding=0)
        self.region.setBounds([ta, tb])

    def _click(self, ev):
        if ev.button() == Qt.LeftButton:
            p = self.getPlotItem().vb.mapSceneToView(ev.scenePos())
            self.sigJump.emit(p.x())


class PlotArea(QWidget):
    viewChanged = Signal(dict)
    cursorsChanged = Signal(float, float)
    contextRequested = Signal(int, float, float, QPoint)   # strip index, time, value, screen pos

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.glw = pg.GraphicsLayoutWidget()
        self.glw.ci.layout.setSpacing(6)
        self.glw.ci.setContentsMargins(4, 10, 14, 4)
        self.ov = Overview()
        lay.addWidget(self.glw, 1)
        lay.addWidget(self.ov)
        self.channels = []
        self.strips = []
        self.hist = []
        self.samples = False
        self.cur = [0.0, 0.0]
        self.cur_on = True
        self.t_min, self.t_max, self.min_dt = 0.0, 1.0, 1.0
        self._busy = False
        self._csync = False
        self.last = {}
        self.markers = []        # marks.Marker
        self.limits = []         # marks.Limit
        self.measure = None      # (channel keys of the strip, time, value)
        self.grid_on = True
        self.dots_on = False     # View > Show sample dots (off by default)
        self.hover = None        # (strip index, time, value) under the pointer
        self._mitems, self._meas_items = [], []
        self._timer = QTimer(self, singleShot=True, interval=0, timeout=self.redraw)
        self.glw.scene().sigMouseMoved.connect(self._mouse_moved)
        self.ov.region.sigRegionChanged.connect(self._region_moved)
        self.ov.sigJump.connect(self._jump)
        self.ov_key = None        # channel shown in the overview (None: first shown)
        self.ov.pick.activated.connect(self._ov_picked)

    # ----- data and layout
    def set_channels(self, channels):
        self.channels = channels
        self.hist.clear()
        self.markers, self.limits, self.measure = [], [], None
        self.samples = samples_axis(channels)
        self.ov_key = None
        if channels:
            self.t_min = min(c.t0 for c in channels)
            self.t_max = max(c.t_end for c in channels)
            self.min_dt = min(c.dt for c in channels)
            span = self.t_max - self.t_min
            self.cur = [self.t_min + span / 3, self.t_min + 2 * span / 3]
        self.rebuild((self.t_min, self.t_max))

    def update_channels(self, channels):
        """New channel list (calculated channels added or removed): keeps the view, cursors and marks."""
        xr = self.view_range() if self.strips else None
        self.channels = channels
        keys = {c.key for c in channels}
        self.limits = [lim for lim in self.limits if lim.anchor in keys]
        if self.ov_key not in keys:
            self.ov_key = None
        if channels:
            self.t_min = min(c.t0 for c in channels)
            self.t_max = max(c.t_end for c in channels)
            self.min_dt = min(c.dt for c in channels)
        if xr is not None:
            xr = (max(xr[0], self.t_min), min(xr[1], self.t_max))
            if xr[1] <= xr[0]:
                xr = (self.t_min, self.t_max)
        self.rebuild(xr or (self.t_min, self.t_max))

    def view_range(self):
        if self.strips:
            return tuple(self.strips[0].vb.viewRange()[0])
        return (self.t_min, self.t_max)

    def rebuild(self, xr=None):
        xr = xr or self.view_range()
        self._mitems, self._meas_items = [], []   # these go with the old plots
        self.glw.clear()
        self.strips = []
        vis = [c for c in self.channels if c.visible]
        ids = sorted({c.strip for c in vis})
        first = None
        for r, sid in enumerate(ids):
            vb = StripViewBox()
            plot = self.glw.addPlot(row=r, col=0, viewBox=vb)
            plot.hideButtons()
            plot.setMenuEnabled(False)
            plot.showGrid(x=self.grid_on, y=self.grid_on, alpha=0.10 if theme.DARK_FRAME else 0.08)
            plot.getAxis("left").setWidth(74)
            vb.setBorder(pg.mkPen(theme.LINE2 if theme.DARK_FRAME else theme.LINE, width=1))
            for ax in ("left", "bottom"):
                a = plot.getAxis(ax)
                a.setPen(pg.mkPen(theme.LINE2))
                a.setTextPen(pg.mkPen(theme.AXIS))
                a.setTickFont(_tick_font())
                a.label.setFont(_tick_font(12))
            if r < len(ids) - 1:
                plot.getAxis("bottom").setStyle(showValues=False)
                plot.getAxis("bottom").setHeight(4)
            else:
                if self.samples:
                    plot.setLabel("bottom", "Samples (no time column in the file)")
                    plot.getAxis("bottom").enableAutoSIPrefix(False)
                else:
                    plot.setLabel("bottom", "Time", units="s")
            # No legend on the plot: names, units and colours are in the channel list.
            strip = Strip(plot, vb, [c for c in vis if c.strip == sid])
            plot.setLabel("left", strip_units(strip.chans))   # the strip's unit
            plot.getAxis("left").enableAutoSIPrefix(False)    # numbers as in the file, no "(x0.001)"
            for c in strip.chans:
                strip.curves[c.key] = plot.plot([], [], pen=pg.mkPen(c.color, width=1.4), symbol=None)
            for k, col in enumerate((theme.FLAME, theme.ACC_SOFT)):
                ln = pg.InfiniteLine(self.cur[k], movable=True,
                                     pen=pg.mkPen(col, style=Qt.DashLine),
                                     hoverPen=pg.mkPen(col, width=2),
                                     label=f"C{k + 1}" if r == 0 else None,
                                     labelOpts={"position": 0.93, "color": theme.BG,
                                                "fill": col, "movable": False})
                ln.setBounds([self.t_min, self.t_max])
                ln.setVisible(self.cur_on)
                ln.setZValue(50)
                ln.sigPositionChanged.connect(lambda line, k=k: self._cursor_moved(k, line))
                plot.addItem(ln, ignoreBounds=True)
                strip.lines.append(ln)
            vb.setLimits(xMin=self.t_min, xMax=self.t_max, minXRange=self.min_dt * 4)
            if first is None:
                first = plot
            else:
                plot.setXLink(first)
            vb.sigXRangeChanged.connect(self._x_changed)
            vb.sigZoomRequest.connect(lambda a, b: self.set_x(a, b, True))
            vb.sigFitRequest.connect(self.fit_all)
            vb.sigUserY.connect(lambda s=strip: setattr(s, "yauto", False))
            vb.sigFitRequest.connect(lambda s=strip: setattr(s, "yauto", True))
            vb.sigContext.connect(lambda t, y, sp, r=r: self.contextRequested.emit(r, t, y, sp))
            vb.sigClick.connect(self.clear_measure)
            self.strips.append(strip)
        self._draw_marks()
        if self.strips:
            self.strips[0].vb.setXRange(*xr, padding=0)
        self._update_overview()
        self._sync_region()
        self._timer.start()

    # ----- overview channel
    def overview_channel(self):
        vis = [c for c in self.channels if c.visible]
        for c in vis:
            if c.key == self.ov_key:
                return c
        return vis[0] if vis else None

    def _update_overview(self):
        vis = [c for c in self.channels if c.visible]
        ch = self.overview_channel()
        pick = self.ov.pick
        pick.blockSignals(True)
        pick.clear()
        for c in vis:
            pick.addItem(f"{c.name} ({c.unit})" if c.unit else c.name, c.key)
        pick.setCurrentIndex(vis.index(ch) if ch is not None else -1)
        pick.setEnabled(bool(vis))
        pick.blockSignals(False)
        self.ov.set_channel(ch, self.t_min, self.t_max)
        self._sync_region()

    def _ov_picked(self, i):
        self.set_overview(self.ov.pick.itemData(i))

    def set_overview(self, key):
        """Show channel `key` in the overview. It stays there while others are ticked or unticked."""
        self.ov_key = key
        self._update_overview()

    # ----- look
    def apply_theme(self):
        """Redraw in the current look (theme.set_palette has been called)."""
        self.glw.setBackground(theme.BG)
        self.ov.apply_theme()
        self.rebuild()

    # ----- view
    def _x_changed(self, *_):
        self._sync_region()
        self._timer.start()

    def set_x(self, a, b, push=True):
        if not self.strips:
            return
        if push:
            self.hist.append(self.view_range())
        a, b = max(self.t_min, a), min(self.t_max, b)
        if b - a < self.min_dt * 4:
            m = (a + b) / 2
            a, b = m - 2 * self.min_dt, m + 2 * self.min_dt
        self.strips[0].vb.setXRange(a, b, padding=0)

    def fit_all(self):
        for s in self.strips:
            s.yauto = True
        self.set_x(self.t_min, self.t_max, True)
        self._timer.start()

    def zoom_back(self):
        if self.hist:
            a, b = self.hist.pop()
            self.set_x(a, b, False)

    def _jump(self, t):
        a, b = self.view_range()
        h = (b - a) / 2
        self.hist.append((a, b))
        if t - h < self.t_min:
            t = self.t_min + h
        if t + h > self.t_max:
            t = self.t_max - h
        self.set_x(t - h, t + h, False)

    def _sync_region(self):
        a, b = self.view_range()
        self._busy = True
        self.ov.region.setRegion((a, b))
        self._busy = False

    def _region_moved(self):
        if self._busy or not self.strips:
            return
        a, b = self.ov.region.getRegion()
        self.strips[0].vb.setXRange(a, b, padding=0)

    def redraw(self):
        t_start = time.perf_counter()
        if not self.strips:
            self.last = {}
            self.viewChanged.emit(self.last)
            return
        a, b = self.view_range()
        width = max(50, int(self.strips[0].vb.width()))
        pts = read = 0
        for s in self.strips:
            lo, hi = math.inf, -math.inf
            for c in s.chans:
                d = decimate(c, a, b, width)
                dots = self.dots_on and d.raw and len(d.x) < width * RAW_DOTS
                s.curves[c.key].setData(d.x, d.y, symbol="o" if dots else None, symbolSize=4,
                                        symbolBrush=c.color, symbolPen=None)
                pts += len(d.x)
                read += d.read
                if math.isfinite(d.ymin):
                    lo, hi = min(lo, d.ymin), max(hi, d.ymax)
            if s.yauto and math.isfinite(lo):
                pad = (hi - lo) * 0.08 or max(abs(hi) * 0.05, 0.5)
                s.vb.setYRange(lo - pad, hi + pad, padding=0)
        self._update_limit_labels(a, b)
        self._update_measure()
        self.last = {"t0": a, "t1": b, "ms": (time.perf_counter() - t_start) * 1000,
                     "points": pts, "read": read, "in_view": int((b - a) / self.min_dt) + 1,
                     "width": width}
        self.viewChanged.emit(self.last)

    # ----- cursors
    def _cursor_moved(self, k, line):
        if self._csync:
            return
        self._csync = True
        x = line.value()
        self.cur[k] = x
        for s in self.strips:
            if s.lines[k] is not line:
                s.lines[k].setValue(x)
        self._csync = False
        self.cursorsChanged.emit(*self.cur)

    def set_cursors(self, c1, c2):
        self.cur = [c1, c2]
        self._csync = True
        for s in self.strips:
            s.lines[0].setValue(c1)
            s.lines[1].setValue(c2)
        self._csync = False
        self.cursorsChanged.emit(c1, c2)

    def cursors_into_view(self):
        a, b = self.view_range()
        self.set_cursors(a + (b - a) / 3, a + 2 * (b - a) / 3)

    def show_cursors(self, on):
        self.cur_on = on
        for s in self.strips:
            for ln in s.lines:
                ln.setVisible(on)

    # ----- pointer
    def _mouse_moved(self, pos):
        self.hover = None
        for i, s in enumerate(self.strips):
            if s.vb.sceneBoundingRect().contains(pos):
                p = s.vb.mapSceneToView(pos)
                self.hover = (i, p.x(), p.y())
                return

    def strip_index_of(self, key):
        for i, s in enumerate(self.strips):
            if any(c.key == key for c in s.chans):
                return i
        return None

    # ----- y range, grid, colours
    def fit_y(self, i):
        self.strips[i].yauto = True
        self._timer.start()

    def set_y(self, i, lo, hi):
        s = self.strips[i]
        s.yauto = False
        s.vb.setYRange(min(lo, hi), max(lo, hi), padding=0)

    def set_yauto(self, i, on):
        self.strips[i].yauto = on
        self._timer.start()

    def set_grid(self, on):
        self.grid_on = on
        for s in self.strips:
            s.plot.showGrid(x=on, y=on, alpha=0.18)

    def set_dots(self, on):
        """Show sample dots on the traces when zoomed in far enough to see single samples."""
        self.dots_on = on
        self._timer.start()

    def set_colors(self, keys):
        """Repaint the traces of these channels in their new colours."""
        keys = set(keys)
        for s in self.strips:
            for c in s.chans:
                if c.key in keys:
                    s.curves[c.key].setPen(pg.mkPen(c.color, width=1.4))
        if self.measure is not None:
            self._draw_measure()

    # ----- markers and limits
    def add_marker(self, t, label=""):
        self.markers.append(marks.Marker(float(t), label))
        self._draw_marks()

    def add_limit(self, i, value, label=""):
        anchor = self.strips[i].chans[0].key
        self.limits.append(marks.Limit(anchor, float(value), label))
        self._draw_marks()
        self._timer.start()

    def set_marks(self, markers, limits):
        self.markers, self.limits = list(markers), list(limits)
        self._draw_marks()
        self._timer.start()

    def clear_marks(self):
        self.set_marks([], [])

    def near_mark(self, i, t, y):
        """The marker or limit within a few pixels of (t, y) on strip i, or None."""
        s = self.strips[i]
        pw, ph = s.vb.viewPixelSize()
        best, dist = None, NEAR_PX
        for m in self.markers:
            d = abs(m.t - t) / pw if pw else math.inf
            if d <= dist:
                best, dist = m, d
        keys = {c.key for c in s.chans}
        for lim in self.limits:
            if lim.anchor in keys:
                d = abs(lim.value - y) / ph if ph else math.inf
                if d <= dist:
                    best, dist = lim, d
        return best

    def remove_mark(self, mark):
        if mark in self.markers:
            self.markers.remove(mark)
        elif mark in self.limits:
            self.limits.remove(mark)
        self._draw_marks()
        self._timer.start()

    def _draw_marks(self):
        for plot, it in self._mitems:
            plot.removeItem(it)
        self._mitems = []
        for s in self.strips:
            s.limit_items = []
        for k, m in enumerate(self.markers):
            for r, s in enumerate(self.strips):
                ln = pg.InfiniteLine(m.t, pen=pg.mkPen(theme.MARK, width=1.2, style=Qt.DotLine),
                                     label=(m.label or f"M{k + 1}") if r == 0 else None,
                                     labelOpts={"position": 0.80, "color": theme.BG,
                                                "fill": theme.MARK, "movable": False})
                ln.setZValue(40)
                s.plot.addItem(ln, ignoreBounds=True)
                self._mitems.append((s.plot, ln))
        for lim in self.limits:
            i = self.strip_index_of(lim.anchor)
            if i is None:
                continue  # its channel is hidden
            s = self.strips[i]
            ln = pg.InfiniteLine(lim.value, angle=0,
                                 pen=pg.mkPen(theme.LIMIT, width=1.2, style=Qt.DashDotLine),
                                 label=self._limit_text(lim, None),
                                 labelOpts={"position": 0.72, "color": theme.BG,
                                            "fill": theme.LIMIT, "movable": False})
            ln.setZValue(40)
            s.plot.addItem(ln, ignoreBounds=True)
            s.limit_items.append((lim, ln))
            self._mitems.append((s.plot, ln))
        self._draw_measure()

    @staticmethod
    def _limit_text(lim, n):
        head = f"{lim.label}  {lim.value:.6g}" if lim.label else f"{lim.value:.6g}"
        if n is None:
            return head
        if n < 0:
            return f"{head}  ·  zoom in to count crossings"
        return f"{head}  ·  {n} crossing{'' if n == 1 else 's'} in view"

    def limit_crossings(self, i, lim, a=None, b=None):
        """Crossings of a limit by every channel on strip i in the view, or -1 if too many samples."""
        if a is None:
            a, b = self.view_range()
        chans = self.strips[i].chans
        if sum(marks.samples_between(c, a, b) for c in chans) > COUNT_CAP:
            return -1
        return sum(marks.crossings(c, lim.value, a, b) for c in chans)

    def _update_limit_labels(self, a, b):
        for i, s in enumerate(self.strips):
            for lim, ln in s.limit_items:
                ln.label.setFormat(self._limit_text(lim, self.limit_crossings(i, lim, a, b)))

    # ----- measure here
    def set_measure(self, i, t, y):
        self.measure = ([c.key for c in self.strips[i].chans], float(t), float(y))
        self._draw_measure()

    def clear_measure(self):
        if self.measure is not None:
            self.measure = None
            self._draw_measure()

    def measure_values(self):
        """[(channel, time of nearest sample, value)] for the measured strip."""
        if self.measure is None:
            return []
        keys, t, _ = self.measure
        by = {c.key: c for s in self.strips for c in s.chans}
        out = []
        for k in keys:
            c = by.get(k)
            if c is not None:
                j = c.index(t)
                out.append((c, c.t0 + j * c.dt, float(c.data[j])))
        return out

    def _draw_measure(self):
        for plot, it in self._meas_items:
            plot.removeItem(it)
        self._meas_items = []
        if self.measure is None:
            return
        keys, t, y = self.measure
        i = self.strip_index_of(keys[0]) if keys else None
        if i is None:
            self.measure = None
            return
        plot = self.strips[i].plot
        pen = pg.mkPen(theme.TEXT, width=1, style=Qt.DashLine)
        v = pg.InfiniteLine(t, pen=pen)
        h = pg.InfiniteLine(y, angle=0, pen=pen)
        dots = pg.ScatterPlotItem(size=8, pen=pg.mkPen(theme.BG, width=1))
        box = pg.TextItem(anchor=(0, 0), fill=pg.mkBrush(theme.PANEL + "e8"),
                          border=pg.mkPen(theme.LINE))
        for it in (v, h, dots, box):
            it.setZValue(60)
            plot.addItem(it, ignoreBounds=True)
            self._meas_items.append((plot, it))
        self._meas = (v, h, dots, box)
        self._update_measure()

    def _update_measure(self):
        if self.measure is None or not self._meas_items:
            return
        v, h, dots, box = self._meas
        vals = self.measure_values()
        if not vals:
            return
        t = vals[0][1]
        rows = [f"<span style='color:{theme.MUTE}'>{'x' if self.samples else 't'}</span> "
                f"{x_text(t, self.samples)}"]
        spots = []
        for c, tc, val in vals:
            rows.append(f"<span style='color:{c.color}'>■</span> {c.name}  <b>{val:.6g}</b> {c.unit}")
            spots.append({"pos": (tc, val), "brush": pg.mkBrush(c.color)})
        box.setHtml(f"<div style='font-family:'JetBrains Mono',Consolas,monospace; font-size:9pt; color:{theme.TEXT}'>"
                    + "<br>".join(rows) + "</div>")
        dots.setData(spots)
        a, b = self.view_range()
        box.setAnchor((1, 0) if t > (a + b) / 2 else (0, 0))
        lo, hi = self.strips[self.strip_index_of(vals[0][0].key)].vb.viewRange()[1]
        box.setPos(t, hi - (hi - lo) * 0.02)

"""A pop-up plot window made by a script's figure("title")."""
import csv

import numpy as np
import pyqtgraph as pg
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout, QWidget)

from . import theme


class FigureWindow(QWidget):
    def __init__(self, fig, script_name, parent=None):
        super().__init__(parent)
        from PySide6.QtCore import Qt
        self.setWindowFlag(Qt.Window, True)
        self.fig = fig
        self.setWindowTitle(f"{fig.title} · {script_name}")
        self.setWindowIcon(theme.app_icon())
        self.resize(720, 460)
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 6, 6, 6)
        head = QLabel(f"{fig.title}      script plot · {script_name}")
        head.setObjectName("hud")
        v.addWidget(head)
        self.pw = pg.PlotWidget()
        self.series = []        # (plot item, kind, colour slot)
        self.pw.setBackground(theme.BG)
        self.pw.showGrid(x=True, y=True, alpha=0.18)
        if fig.xlabel:
            self.pw.setLabel("bottom", fig.xlabel)
        if fig.ylabel:
            self.pw.setLabel("left", fig.ylabel)
        for ax in ("left", "bottom"):
            self.pw.getAxis(ax).enableAutoSIPrefix(False)
        if any(it["name"] for it in fig.items):
            self.pw.addLegend(offset=(10, 10))
        for k, it in enumerate(fig.items):
            col = theme.TRACE_COLORS[(k + 1) % len(theme.TRACE_COLORS)]
            x, y = it["x"], it["y"]
            if it["kind"] == "dots":
                c = self.pw.plot(x, y, pen=None, symbol="o", symbolSize=4, symbolPen=None,
                                 symbolBrush=pg.mkBrush(col), name=it["name"] or None)
                self.series.append((c, "dots", k + 1))
            else:
                c = self.pw.plot(x, y, pen=pg.mkPen(col, width=1.6), name=it["name"] or None)
                c.setZValue(10)                       # lines over dots
                self.series.append((c, "line", k + 1))
                if x.size > 2 and np.all(np.diff(x) >= 0):   # thinning needs x in order
                    c.setDownsampling(auto=True, method="peak")
                    c.setClipToView(True)
        v.addWidget(self.pw, 1)
        row = QHBoxLayout()
        for text, slot in (("Copy picture", self.copy_picture), ("Export PNG…", self.export_png),
                           ("Export CSV…", self.export_csv)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)

    def apply_theme(self):
        """Redraw in the current look."""
        self.pw.setBackground(theme.BG)
        for ax in ("left", "bottom"):
            a = self.pw.getAxis(ax)
            a.setPen(pg.mkPen(theme.MUTE))
            a.setTextPen(pg.mkPen(theme.MUTE))
        for c, kind, slot in self.series:
            col = theme.TRACE_COLORS[slot % len(theme.TRACE_COLORS)]
            if kind == "dots":
                c.setSymbolBrush(pg.mkBrush(col))
            else:
                c.setPen(pg.mkPen(col, width=1.6))
        theme.dark_title_bar(self)

    def copy_picture(self):
        QApplication.clipboard().setPixmap(self.pw.grab())

    def export_png(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export picture", f"{self.fig.title}.png", "PNG (*.png)")
        if path:
            self.pw.grab().save(path)

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export plot data", f"{self.fig.title}.csv", "CSV (*.csv)")
        if path:
            write_csv(path, self.fig)


def write_csv(path, fig):
    """Each line or set of dots as two columns (x, y), side by side."""
    cols, heads = [], []
    for k, it in enumerate(fig.items):
        nm = it["name"] or f"series {k + 1}"
        heads += [f"{nm} x" + (f" ({fig.xlabel})" if fig.xlabel else ""),
                  f"{nm} y" + (f" ({fig.ylabel})" if fig.ylabel else "")]
        cols += [it["x"], it["y"]]
    n = max((len(c) for c in cols), default=0)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(heads)
        for i in range(n):
            w.writerow([f"{c[i]:.9g}" if i < len(c) and np.isfinite(c[i]) else "" for c in cols])
    return n

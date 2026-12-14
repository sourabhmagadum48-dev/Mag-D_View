"""Values at the two cursors and statistics between them."""
import math

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from ..model.channel import samples_axis, x_text
from .channel_panel import swatch

COLS = ["Channel", "Unit", "At C1", "At C2", "C2 minus C1", "Min", "Max", "Mean"]


def fmt(v):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return ""
    return f"{v:.6g}"


class Readout(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 4)
        self.head = QLabel("")
        self.head.setObjectName("muted")
        self.table = QTableWidget(0, len(COLS))
        self.table.setHorizontalHeaderLabels(COLS)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        lay.addWidget(self.head)
        lay.addWidget(self.table)
        self.channels, self.c = [], (0.0, 0.0)
        self._t = QTimer(self, singleShot=True, interval=30, timeout=self.refresh)

    def update_values(self, channels, c1, c2):
        self.channels, self.c = channels, (c1, c2)
        self._t.start()

    def refresh(self):
        c1, c2 = self.c
        vis = [c for c in self.channels if c.visible]
        n_between = None
        self.table.setRowCount(len(vis))
        for r, ch in enumerate(vis):
            v1, v2 = ch.value_at(c1), ch.value_at(c2)
            lo, hi, mean, n = ch.stats(c1, c2)
            if n_between is None:
                n_between = n
            vals = [ch.name, ch.unit, fmt(v1), fmt(v2), fmt(v2 - v1), fmt(lo), fmt(hi), fmt(mean)]
            for k, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if k == 0:
                    it.setIcon(swatch(ch.color))
                else:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, k, it)
        sm = samples_axis(self.channels)
        d = f"{c2 - c1:.0f} samples" if sm else f"{c2 - c1:.6f} s"
        self.head.setText(f"C1 {x_text(c1, sm)}    C2 {x_text(c2, sm)}    C2 minus C1 {d}"
                          + (f"    {n_between:,} samples between" if n_between else ""))

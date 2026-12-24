"""Values at the two cursors and statistics between them."""
import math

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from ..model.channel import samples_axis, x_text
from .channel_panel import swatch

COLS = ["Channel", "Unit", "At C1", "At C2", "C2 − C1", "Min", "Max", "Mean"]


def fmt(v):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return ""
    return f"{v:.6g}"


class Readout(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("readout")
        self.setAttribute(Qt.WA_StyledBackground, True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 4)
        lay.setSpacing(6)
        cap = QLabel("CURSORS")
        cap.setObjectName("hud")
        self.c1chip, self.c2chip, self.dchip = QLabel(), QLabel(), QLabel()
        self.head = QLabel("")               # samples between the cursors
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(cap)
        row.addSpacing(6)
        for w in (self.c1chip, self.c2chip, self.dchip, self.head):
            w.setObjectName("chip")
            row.addWidget(w)
        row.addStretch(1)
        self.table = QTableWidget(0, len(COLS))
        self.table.setHorizontalHeaderLabels(COLS)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.setAlternatingRowColors(False)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(26)
        from .icons import num_font
        self.table.setFont(num_font(13))
        lay.addLayout(row)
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
                    it.setIcon(swatch(ch.color, 12, 12))
                else:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, k, it)
        from . import theme
        sm = samples_axis(self.channels)
        d = f"{c2 - c1:.0f} samples" if sm else f"{c2 - c1:.3f} s"
        dot = "<span style='color:{}'>●</span> "
        self.c1chip.setText(dot.format(theme.FLAME) + f"C1 {x_text(c1, sm) if sm else f'{c1:.3f} s'}")
        self.c2chip.setText(dot.format(theme.ACC_SOFT) + f"C2 {x_text(c2, sm) if sm else f'{c2:.3f} s'}")
        self.dchip.setText(f"Δ {d}")
        self.head.setText(f"{n_between:,} samples between" if n_between else
                          (f"C1 {x_text(c1, sm)}" if sm else "no samples between"))

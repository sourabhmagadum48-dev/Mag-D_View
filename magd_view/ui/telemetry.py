"""The live readout strip above the plots (0.7 Console look): the time at cursor C1 and the value
of the shown channels there, in large figures, so the key numbers read at a glance."""
import math

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..model.channel import samples_axis
from . import theme

MAX_CELLS = 5


def big(v):
    """About five figures: 39.574, 287.41, -0.341, 12345."""
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "—"
    a = abs(v)
    digits = len(str(int(a))) if a >= 1 else 1
    dec = min(3, max(0, 5 - digits))
    return f"{v:.{dec}f}".replace("-", "−")


def rate_text(chans):
    dts = [c.dt for c in chans if getattr(c, "dt", 0)]
    if not dts:
        return "—", ""
    r = 1.0 / min(dts)
    if r >= 1000 and abs(r - round(r)) < 1e-6:
        return f"{round(r)}", "S/s"
    return f"{r:.4g}", "S/s"


class Cell(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background:transparent;")
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 6, 18, 6)
        v.setSpacing(0)
        self.k = QLabel()
        self.k.setObjectName("tk")
        row = QHBoxLayout()
        row.setSpacing(6)
        self.v = QLabel()
        self.v.setObjectName("tv")
        self.u = QLabel()
        self.u.setObjectName("tu")
        row.addWidget(self.v)
        row.addWidget(self.u)
        row.addStretch(1)
        v.addWidget(self.k)
        v.addLayout(row)

    def set(self, key, value, unit, color=None):
        self.k.setText(key.upper())
        self.v.setText(value)
        self.u.setText(unit)
        self.v.setStyleSheet(f"color:{color};" if color else "")


class Telemetry(QWidget):
    """C1 time, up to five channel values at C1 (the first channel of each strip first), sample rate."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("tele")
        self.setAttribute(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.WA_StyledBackground, True)
        self.h = QHBoxLayout(self)
        self.h.setContentsMargins(0, 0, 0, 0)
        self.h.setSpacing(0)
        self.time = Cell()
        self.h.addWidget(self.time)
        self.cells, self.seps = [], []
        for _ in range(MAX_CELLS):
            s = QFrame()
            s.setObjectName("teles")
            c = Cell()
            self.h.addWidget(s)
            self.h.addWidget(c)
            self.seps.append(s)
            self.cells.append(c)
        self.h.addStretch(1)
        s = QFrame()
        s.setObjectName("teles")
        self.h.addWidget(s)
        self.rate = Cell()
        self.h.addWidget(self.rate)
        self.setToolTip("Values at cursor C1. The first channel of each strip is shown first; "
                        "untick channels in the list to change which ones appear.")
        self.channels, self.c1 = [], 0.0
        self._t = QTimer(self, singleShot=True, interval=30, timeout=self.refresh)
        self.refresh()

    def update_values(self, channels, c1, c2=None):
        self.channels, self.c1 = channels, c1
        self._t.start()

    def apply_theme(self):
        self.refresh()

    def pick(self):
        vis = [c for c in self.channels if c.visible]
        firsts, seen = [], set()
        for c in sorted(vis, key=lambda c: c.strip):
            if c.strip not in seen:
                seen.add(c.strip)
                firsts.append(c)
        rest = [c for c in vis if c not in firsts]
        return (firsts + rest)[:MAX_CELLS]

    def refresh(self):
        sm = samples_axis(self.channels) if self.channels else False
        if sm:
            self.time.set("x · C1", f"{self.c1:.0f}", "", theme.FLAME)
        else:
            self.time.set("T · C1", big(self.c1) if self.channels else "—", "s", theme.FLAME)
        chans = self.pick()
        for k, cell in enumerate(self.cells):
            on = k < len(chans)
            cell.setVisible(on)
            self.seps[k].setVisible(on)
            if on:
                c = chans[k]
                cell.set(c.name, big(c.value_at(self.c1)), c.unit)
        r, u = rate_text(self.channels)
        self.rate.set("Rate", r, u, theme.ACC)

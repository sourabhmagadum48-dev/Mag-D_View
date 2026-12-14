"""Pick channels and a time range before loading, with a memory estimate."""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QHBoxLayout,
                               QHeaderView, QLabel, QProgressBar, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)

from .sysinfo import gb, total_ram

BYTES_PER_SAMPLE = 4 * 1.032  # float32 plus the min/max pyramid


def rate_text(dt):
    f = 1 / dt
    if f >= 1000:
        return f"{f / 1000:g} kHz"
    return f"{f:g} Hz"


class OpenDialog(QDialog):
    def __init__(self, path, infos, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Open test data")
        self.resize(780, 560)
        self.infos = infos
        self.limit = total_ram() / 2
        lay = QVBoxLayout(self)
        name = QLabel(path)
        name.setObjectName("muted")
        name.setWordWrap(True)
        lay.addWidget(name)
        t0 = min(i.t0 for i in infos)
        t1 = max(i.t0 + i.n * i.dt for i in infos)
        rates = sorted({rate_text(i.dt) for i in infos})
        approx = "about " if any(i.approx for i in infos) else ""
        ng = len({i.group for i in infos})
        facts = QLabel(f"<b>{gb(os.path.getsize(path))}</b> file    <b>{len(infos)}</b> channels in "
                       f"<b>{ng}</b> {'group' if ng == 1 else 'groups'}    <b>{', '.join(rates)}</b>    "
                       f"<b>{approx}{t1 - t0:.3f} s</b> long")
        facts.setObjectName("facts")
        lay.addWidget(facts)
        self.all = QCheckBox("Select all")
        self.all.setChecked(True)
        lay.addWidget(self.all)
        self.table = QTableWidget(len(infos), 6)
        self.table.setHorizontalHeaderLabels(["Channel", "Group", "Unit", "Rate", "Samples", "In memory"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for r, i in enumerate(infos):
            it = QTableWidgetItem(i.name)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked)
            self.table.setItem(r, 0, it)
            for k, v in enumerate([i.group, i.unit, rate_text(i.dt),
                                   ("~" if i.approx else "") + f"{i.n:,}", gb(i.n * BYTES_PER_SAMPLE)], 1):
                self.table.setItem(r, k, QTableWidgetItem(v))
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.addWidget(QLabel("Time range"))
        self.t_from = QDoubleSpinBox(decimals=4, minimum=t0, maximum=t1, value=t0, suffix=" s")
        self.t_to = QDoubleSpinBox(decimals=4, minimum=t0, maximum=t1, value=t1, suffix=" s")
        for w in (self.t_from, QLabel("to"), self.t_to):
            row.addWidget(w)
        row.addStretch(1)
        lay.addLayout(row)
        self.est = QLabel()
        self.meter = QProgressBar(maximum=1000, textVisible=False)
        lay.addWidget(self.est)
        lay.addWidget(self.meter)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Open | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Open).setDefault(True)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)
        self.all.toggled.connect(self._all)
        self.table.itemChanged.connect(self.estimate)
        self.t_from.valueChanged.connect(self.estimate)
        self.t_to.valueChanged.connect(self.estimate)
        self.estimate()

    def _all(self, on):
        self.table.blockSignals(True)
        for r in range(self.table.rowCount()):
            self.table.item(r, 0).setCheckState(Qt.Checked if on else Qt.Unchecked)
        self.table.blockSignals(False)
        self.estimate()

    def chosen(self):
        return [i for r, i in enumerate(self.infos) if self.table.item(r, 0).checkState() == Qt.Checked]

    def estimate(self, *_):
        ch = self.chosen()
        ta, tb = self.t_from.value(), self.t_to.value()
        need = sum(i.n_between(ta, tb)[0] for i in ch) * BYTES_PER_SAMPLE
        self.est.setText(f"{len(ch)} channels selected · about {gb(need)} in memory, of a {gb(self.limit)} "
                         f"limit (half of this PC's {gb(self.limit * 2)})")
        self.meter.setValue(int(min(1.0, need / self.limit) * 1000))
        ok = bool(ch) and need <= self.limit and tb > ta
        self.buttons.button(QDialogButtonBox.Open).setEnabled(ok)
        if need > self.limit:
            self.est.setText(self.est.text() + ". Untick channels or narrow the time range to open it.")

    def selection(self):
        """Chosen channels and time range. A range end left at the file's own start or end
        is returned as None, so the whole file is read (the boxes round to 4 decimals and
        the length of a CSV is only estimated here)."""
        ta, tb = self.t_from.value(), self.t_to.value()
        ta = None if ta <= self.t_from.minimum() else ta
        tb = None if tb >= self.t_to.maximum() else tb
        return self.chosen(), ta, tb

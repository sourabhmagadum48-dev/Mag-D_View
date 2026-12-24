"""New or edit a formula channel: name, unit, formula, time base, strip, check line and preview."""
import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QDoubleSpinBox, QFormLayout,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from ..calc import formula as F
from ..calc import timebase as tb
from ..view.decimate import decimate
from . import theme
from .plot_area import strip_units

MONO = "Consolas,'DejaVu Sans Mono',monospace"


def _ref(c, chans):
    """How a channel is written in a formula: [Name], or [Group/Name] when two share a name."""
    same = [x for x in chans if x.name == c.name]
    return f"[{c.key}]" if len(same) > 1 else f"[{c.name}]"


class FormulaDialog(QDialog):
    """`chans`: every channel (file and calculated). `edit`: the formula channel being edited,
    or None for a new one. After accept(), self.result is the new Channel and self.strip the
    chosen strip (None: a new strip; -1: same-unit strip)."""

    def __init__(self, chans, edit=None, strips=None, parent=None, copy_of=None):
        super().__init__(parent)
        self.all = list(chans)
        self.edit = edit
        self.inputs = F.usable_inputs(self.all, edit.key if edit else None)
        self.result = None
        self.strip = -1
        self.taken = {c.name for c in self.all if edit is None or c.key != edit.key}
        src = edit or copy_of
        self.setWindowTitle("Edit calculated channel" if edit else "New calculated channel")
        self.resize(1000, 700)
        v = QVBoxLayout(self)
        head = QLabel("[ EDIT CALCULATED CHANNEL ]" if edit else "[ NEW CALCULATED CHANNEL ]")
        head.setObjectName("hud")
        v.addWidget(head)

        top = QGridLayout()
        self.name = QLineEdit()
        self.unit = QLineEdit()
        self.unit.setFixedWidth(100)
        top.addWidget(QLabel("Name"), 0, 0)
        top.addWidget(self.name, 0, 1)
        top.addWidget(QLabel("Unit"), 0, 2)
        top.addWidget(self.unit, 0, 3)
        top.setColumnStretch(1, 1)
        v.addLayout(top)
        v.addWidget(QLabel("Formula"))
        self.text = QPlainTextEdit()
        self.text.setFixedHeight(56)
        self.text.setStyleSheet(f"font-family:{MONO}; font-size:10.5pt;")
        self.text.setPlaceholderText("for example  [P tank LOX] - [Pc chamber]    or    Thrust * 1000 / g0")
        v.addWidget(self.text)
        self.check_line = QLabel(" ")
        self.check_line.setWordWrap(True)
        self.check_line.setStyleSheet(f"font-family:{MONO};")
        v.addWidget(self.check_line)

        mid = QHBoxLayout()
        lc = QVBoxLayout()
        h1 = QLabel("CHANNELS  (double-click to insert)")
        h1.setObjectName("hud")
        lc.addWidget(h1)
        self.filter = QLineEdit(placeholderText="Filter channels")
        lc.addWidget(self.filter)
        self.chlist = QListWidget()
        for c in self.inputs:
            it = QListWidgetItem(f"{_ref(c, self.all)}   {c.unit}   {tb.rate_text(c.dt)}")
            it.setData(Qt.UserRole, _ref(c, self.all))
            self.chlist.addItem(it)
        lc.addWidget(self.chlist)
        fc = QVBoxLayout()
        h2 = QLabel("FUNCTIONS  (double-click to insert)")
        h2.setObjectName("hud")
        fc.addWidget(h2)
        self.funcs = QListWidget()
        self.funcs.setStyleSheet(f"font-family:{MONO}; font-size:9pt;")
        for sym, what in F.OPS_HELP:
            it = QListWidgetItem(f"{sym:<24}{what}")
            it.setData(Qt.UserRole, "")
            self.funcs.addItem(it)
        for name, (_, sig, what) in F.FUNC_HELP.items():
            it = QListWidgetItem(f"{sig:<24}{what}")
            it.setData(Qt.UserRole, name + "(")
            self.funcs.addItem(it)
        fc.addWidget(self.funcs)
        mid.addLayout(lc, 4)
        mid.addLayout(fc, 6)
        v.addLayout(mid, 1)

        opts = QFormLayout()
        row = QHBoxLayout()
        self.tbase = QComboBox()
        self.tbase.addItems(["Fastest input", "Slowest input", "Same as a channel", "Fixed rate"])
        self.tb_chan = QComboBox()
        for c in self.inputs:
            self.tb_chan.addItem(f"{c.name}  ({tb.rate_text(c.dt)})", c.key)
        self.tb_rate = QDoubleSpinBox()
        self.tb_rate.setRange(0.001, 10_000_000)
        self.tb_rate.setDecimals(3)
        self.tb_rate.setValue(1000)
        self.tb_rate.setSuffix(" Hz")
        row.addWidget(self.tbase, 1)
        row.addWidget(self.tb_chan, 1)
        row.addWidget(self.tb_rate)
        tbw = QWidget()
        tbw.setLayout(row)
        row.setContentsMargins(0, 0, 0, 0)
        self.put = QComboBox()
        self.put.addItem("Strip with the same unit, else a new strip", -1)
        self.put.addItem("New strip", None)
        for i, ch_in_strip in enumerate(strips or []):
            self.put.addItem(f"Strip {i + 1} ({strip_units(ch_in_strip) or 'no unit'})", i)
        opts.addRow("Time base", tbw)
        opts.addRow("Put on", self.put)
        v.addLayout(opts)
        note = QLabel("Inputs at other rates are interpolated onto the time base. The channel covers the "
                      "time where all inputs have data. Formulas can't run code: only channels, numbers "
                      "and the functions listed.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        v.addWidget(note)
        h3 = QLabel("PREVIEW")
        h3.setObjectName("hud")
        v.addWidget(h3)
        self.preview = pg.PlotWidget()
        self.preview.setBackground(theme.BG)
        self.preview.showGrid(x=True, y=True, alpha=0.18)
        self.preview.hideButtons()
        self.preview.setMenuEnabled(False)
        self.preview.setFixedHeight(120)
        self.curve = self.preview.plot([], [], pen=pg.mkPen(theme.TRACE_COLORS[2], width=1))
        v.addWidget(self.preview)
        bb = QHBoxLayout()
        bb.addStretch(1)
        self.b_prev = QPushButton("Preview")
        self.b_add = QPushButton("Save changes" if edit else "Add channel")
        self.b_add.setDefault(True)
        b_cancel = QPushButton("Cancel")
        for b in (self.b_prev, self.b_add, b_cancel):
            bb.addWidget(b)
        v.addLayout(bb)

        if src is not None:
            self.name.setText(src.name if edit else self._free_name(src.name + " copy"))
            self.unit.setText(src.unit)
            self.text.setPlainText(src.formula)
            self._set_spec(src.calc.get("timebase", "fastest"))
        else:
            self.name.setText(self._free_name("Calc 1"))
        self._timer = QTimer(self, singleShot=True, interval=250)
        self._timer.timeout.connect(self.run_check)
        self.text.textChanged.connect(self._timer.start)
        self.name.textChanged.connect(self._timer.start)
        self.tbase.currentIndexChanged.connect(self._tb_changed)
        self.tb_chan.currentIndexChanged.connect(self._timer.start)
        self.tb_rate.valueChanged.connect(self._timer.start)
        self.filter.textChanged.connect(self._filter)
        self.chlist.itemDoubleClicked.connect(lambda it: self.insert(it.data(Qt.UserRole)))
        self.funcs.itemDoubleClicked.connect(lambda it: it.data(Qt.UserRole) and self.insert(it.data(Qt.UserRole)))
        self.b_prev.clicked.connect(self.do_preview)
        self.b_add.clicked.connect(self.do_add)
        b_cancel.clicked.connect(self.reject)
        self._tb_changed()
        self.run_check()

    # ----- helpers
    def _free_name(self, base):
        name, k = base, 2
        while name in self.taken:
            stem = base.rsplit(" ", 1)[0] if base.rsplit(" ", 1)[-1].isdigit() else base
            name = f"{stem} {k}"
            k += 1
        return name

    def _set_spec(self, spec):
        if spec == "slowest":
            self.tbase.setCurrentIndex(1)
        elif isinstance(spec, dict) and "channel" in spec:
            self.tbase.setCurrentIndex(2)
            for i in range(self.tb_chan.count()):
                key = self.tb_chan.itemData(i)
                if key == spec["channel"] or key.split("/", 1)[-1] == spec["channel"]:
                    self.tb_chan.setCurrentIndex(i)
        elif isinstance(spec, dict) and "rate" in spec:
            self.tbase.setCurrentIndex(3)
            self.tb_rate.setValue(float(spec["rate"]))
        else:
            self.tbase.setCurrentIndex(0)

    def spec(self):
        i = self.tbase.currentIndex()
        if i == 1:
            return "slowest"
        if i == 2 and self.tb_chan.count():
            return {"channel": self.tb_chan.currentData()}
        if i == 3:
            return {"rate": self.tb_rate.value()}
        return "fastest"

    def _tb_changed(self):
        self.tb_chan.setVisible(self.tbase.currentIndex() == 2)
        self.tb_rate.setVisible(self.tbase.currentIndex() == 3)
        self._timer.start()

    def _filter(self, text):
        text = text.lower()
        for i in range(self.chlist.count()):
            it = self.chlist.item(i)
            it.setHidden(text not in it.text().lower())

    def insert(self, s):
        cur = self.text.textCursor()
        cur.insertText(s)
        self.text.setTextCursor(cur)
        self.text.setFocus()

    def _say(self, text, ok):
        col = "#7bd88f" if ok else theme.LIMIT
        if theme.NAME == "light":
            col = "#2e7d32" if ok else "#c62828"
        self.check_line.setStyleSheet(f"font-family:{MONO}; color:{col};")
        self.check_line.setText(("✓  " if ok else "✗  ") + text)

    # ----- check, preview, add
    def run_check(self):
        name = self.name.text().strip()
        try:
            if name in self.taken:
                raise F.FormulaError(f"There's already a channel called {name}.")
            _, pl = F.check(self.text.toPlainText(), self.inputs, self.spec())
        except F.FormulaError as e:
            self._say(str(e), False)
            self.b_add.setEnabled(False)
            self.b_prev.setEnabled(False)
            return False
        self._say(pl.summary(), True)
        self.b_add.setEnabled(bool(name))
        self.b_prev.setEnabled(True)
        return True

    def _compute(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            return F.compute(self.name.text(), self.unit.text(), self.text.toPlainText(),
                             self.inputs, self.spec())
        finally:
            QApplication.restoreOverrideCursor()

    def do_preview(self):
        if not self.run_check():
            return None
        try:
            ch = self._compute()
        except F.FormulaError as e:
            self._say(str(e), False)
            return None
        d = decimate(ch, ch.t0, ch.t_end, max(200, self.preview.width()))   # min/max per pixel
        self.curve.setData(d.x, d.y)
        self.preview.enableAutoRange()
        return ch

    def do_add(self):
        if self.name.text().strip() in self.taken:
            self.run_check()
            return
        try:
            ch = self._compute()
        except F.FormulaError as e:
            self._say(str(e), False)
            return
        self.result = ch
        self.strip = self.put.currentData()
        self.accept()

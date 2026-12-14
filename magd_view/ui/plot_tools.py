"""Small dialogs behind the plot menu: typed values, raw samples table, statistics."""
import math

import numpy as np
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QPushButton, QTableView, QVBoxLayout)

from ..model import marks


def fmt(v, digits=9):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return ""
    return f"{v:.{digits}g}"


class FieldsDialog(QDialog):
    """A few labelled text boxes. Boxes named in `numbers` must hold a number."""

    def __init__(self, title, fields, numbers=(), note="", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.numbers = set(numbers)
        lay = QVBoxLayout(self)
        if note:
            n = QLabel(note)
            n.setObjectName("muted")
            n.setWordWrap(True)
            lay.addWidget(n)
        form = QFormLayout()
        self.edits = {}
        for name, value in fields:
            e = QLineEdit(value)
            e.textChanged.connect(self._check)
            form.addRow(name, e)
            self.edits[name] = e
        lay.addLayout(form)
        self.err = QLabel("")
        self.err.setObjectName("muted")
        lay.addWidget(self.err)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.accepted.connect(self.accept)
        self.bb.rejected.connect(self.reject)
        lay.addWidget(self.bb)
        self.setMinimumWidth(340)
        self._check()

    def _num(self, text):
        try:
            v = float(text.replace(",", ".").strip())
            return v if math.isfinite(v) else None
        except ValueError:
            return None

    def _check(self):
        bad = [n for n in self.numbers if self._num(self.edits[n].text()) is None]
        self.err.setText(f"{bad[0]} must be a number." if bad else "")
        self.bb.button(QDialogButtonBox.Ok).setEnabled(not bad)

    def values(self):
        return {n: (self._num(e.text()) if n in self.numbers else e.text().strip())
                for n, e in self.edits.items()}


def ask(parent, title, fields, numbers=(), note=""):
    d = FieldsDialog(title, fields, numbers, note, parent)
    parent._last_dialog = d   # tests reach the open dialog through this
    return d.values() if d.exec() else None


class ArrayModel(QAbstractTableModel):
    """Read-only table over columns of possibly different lengths.
    A column is a numpy array of numbers or a list of strings."""

    def __init__(self, heads, cols):
        super().__init__()
        self.heads, self.cols = heads, cols
        self.n = max((len(c) for c in cols), default=0)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self.n

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.cols)

    def text(self, r, c):
        col = self.cols[c]
        if r >= len(col):
            return ""
        v = col[r]
        if isinstance(v, str):
            return v
        # data is float32 (about 7 good digits); times keep more
        return fmt(float(v), 10 if self.heads[c].startswith("Time") else 7)

    def data(self, index, role=Qt.DisplayRole):
        if role == Qt.DisplayRole:
            return self.text(index.row(), index.column())
        if role == Qt.TextAlignmentRole:
            if isinstance(self.cols[index.column()], list):
                return int(Qt.AlignLeft | Qt.AlignVCenter)
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None

    def headerData(self, section, orient, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        return self.heads[section] if orient == Qt.Horizontal else str(section + 1)

    def tsv(self, rows=None, cols=None):
        rows = range(self.n) if rows is None else rows
        cols = range(len(self.cols)) if cols is None else cols
        out = ["\t".join(self.heads[c] for c in cols)]
        out += ["\t".join(self.text(r, c) for c in cols) for r in rows]
        return "\n".join(out)


class TableDialog(QDialog):
    """A table with a note on top and a Copy button."""

    def __init__(self, title, note, heads, cols, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(760, 520)
        lay = QVBoxLayout(self)
        self.note = QLabel(note)
        self.note.setObjectName("muted")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self.model = ArrayModel(heads, cols)
        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.setAlternatingRowColors(True)
        self.view.setSelectionMode(QAbstractItemView.ExtendedSelection)
        hh = self.view.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Stretch)
        for k, c in enumerate(cols):
            if isinstance(c, list):
                hh.setSectionResizeMode(k, QHeaderView.ResizeToContents)
        self.view.verticalHeader().setDefaultSectionSize(20)
        lay.addWidget(self.view)
        row = QHBoxLayout()
        cp = QPushButton("Copy")
        cp.setToolTip("Copies the selected cells, or the whole table when nothing is selected, "
                      "with headers, ready to paste into Excel.")
        cp.clicked.connect(self.copy)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        row.addStretch(1)
        row.addWidget(cp)
        row.addWidget(close)
        lay.addLayout(row)

    def copy(self):
        sel = self.view.selectionModel().selectedIndexes()
        if sel:
            text = self.model.tsv(sorted({i.row() for i in sel}), sorted({i.column() for i in sel}))
        else:
            text = self.model.tsv()
        QGuiApplication.clipboard().setText(text)
        return text


def samples_dialog(chans, ta, tb, parent=None, cap=100_000):
    heads, cols, cut = marks.samples_table(chans, ta, tb, cap)
    n = max((len(c) for c in cols), default=0)
    note = f"Raw samples from {ta:.6g} to {tb:.6g} s: {n:,} rows."
    if cut:
        note += f" Only the first {cap:,} rows are shown; zoom in to see the rest."
    return TableDialog("Show as table", note, heads, cols, parent)


STAT_HEADS = ["Channel", "Unit", "Samples", "Min", "Max", "Mean", "RMS", "Std dev"]


def stats_dialog(chans, ta, tb, parent=None):
    rows = [marks.view_stats(c, ta, tb) for c in chans]
    cols = [[c.name for c in chans], [c.unit for c in chans]]
    cols += [np.array([r[k] for r in rows], float) for k in ("n", "min", "max", "mean", "rms", "std")]
    d = TableDialog("Statistics of the view", f"Visible channels from {ta:.6g} to {tb:.6g} s.",
                    STAT_HEADS, cols, parent)
    d.rows = rows
    return d

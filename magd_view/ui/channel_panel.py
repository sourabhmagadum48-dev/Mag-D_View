"""Channel list: tick to show, click a colour to change it, right-click to move between strips."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QColorDialog, QHBoxLayout, QLabel, QLineEdit, QMenu, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

MAX_STRIPS = 8
COL_NAME, COL_COLOUR, COL_UNIT, COL_STRIP = range(4)


def swatch(color, w=14, h=6):
    """The channel's colour as a round dot (0.7), centred in a w x h icon."""
    from PySide6.QtGui import QPainter
    dpr = 2
    pm = QPixmap(w * dpr, h * dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    d = min(w, h, 10) * dpr
    p.drawEllipse((w * dpr - d) // 2, (h * dpr - d) // 2, d, d)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return QIcon(pm)


class ChannelPanel(QWidget):
    changed = Signal()  # visibility or strip changed
    colorChanged = Signal(list)  # keys of channels whose colour changed
    overviewRequested = Signal(str)  # key of a channel to show in the overview
    editRequested = Signal(object)       # a formula channel to edit
    duplicateRequested = Signal(object)  # a formula channel to copy into a new one
    recalcRequested = Signal(object)     # a formula channel to work out again
    deleteRequested = Signal(list)       # calculated channels to delete

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 10)
        lay.setSpacing(8)
        self.card = FileCard()
        self.title = QLabel("CHANNELS")
        self.title.setObjectName("hud")
        self.count = QLabel("")
        self.count.setObjectName("pill")
        head = QHBoxLayout()
        head.setContentsMargins(0, 6, 0, 0)
        head.addWidget(self.title)
        head.addWidget(self.count)
        head.addStretch(1)
        self.filter = QLineEdit(placeholderText="Filter channels")
        self.filter.setClearButtonEnabled(True)
        self._search = self.filter.addAction(QIcon(), QLineEdit.LeadingPosition)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Channel", "", "Unit", "Strip"])
        self.tree.setRootIsDecorated(True)
        self.tree.setIndentation(14)
        self.tree.setColumnWidth(COL_NAME, 138)
        self.tree.setColumnWidth(COL_COLOUR, 26)
        self.tree.setColumnWidth(COL_UNIT, 80)
        self.tree.setColumnWidth(COL_STRIP, 50)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tree.headerItem().setToolTip(COL_COLOUR, "Colour: click a dot to change it")
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        hint = QLabel("Tick to show · click a dot for its colour · right-click to move strips · Ctrl+B hides this list")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(self.card)
        lay.addLayout(head)
        for w in (self.filter, self.tree, hint):
            lay.addWidget(w)
        self.apply_theme()
        self.channels = []
        self.items = {}
        self._quiet = False
        self.filter.textChanged.connect(self._filter)
        self.tree.itemChanged.connect(self._item_changed)
        self.tree.itemClicked.connect(self._item_clicked)
        self.tree.customContextMenuRequested.connect(self._menu)

    def populate(self, channels):
        self._quiet = True
        self.channels = channels
        self.tree.clear()
        self.items = {}
        groups = {}
        for c in channels:
            g = groups.get(c.group)
            if g is None:
                g = QTreeWidgetItem(self.tree, [c.group])
                g.setFlags(g.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate)
                g.setExpanded(True)
                groups[c.group] = g
            it = QTreeWidgetItem(g, [self._name(c), "", c.unit, str(c.strip + 1)])
            self._paint(it, c)
            if c.calculated:
                f = it.font(0)
                f.setItalic(True)
                it.setFont(0, f)
                it.setToolTip(0, self._calc_tip(c))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(0, Qt.Checked if c.visible else Qt.Unchecked)
            it.setData(0, Qt.UserRole, c)
            self.items[c.key] = it
        self._quiet = False
        self._title()

    @staticmethod
    def _name(c):
        if c.kind == "formula":
            return f"ƒ {c.name}"
        if c.kind == "script":
            return f"py {c.name}"
        return c.name

    @staticmethod
    def _calc_tip(c):
        from ..calc import timebase as tb
        head = f"{c.name} ({c.unit})" if c.unit else c.name
        rate = f"{tb.rate_text(c.dt)}, {c.t0:.6g} to {c.t_end:.6g} s"
        if c.kind == "formula":
            return f"{head}\nFormula: {c.formula}\nTime base: {tb.describe(c.calc.get('timebase'))}\n{rate}"
        return f"{head}\nMade by script {c.formula}\n{rate}\nRun the script again to bring it back next time."

    def apply_theme(self):
        from . import icons, theme
        self._search.setIcon(icons.icon("search", theme.DISABLED))
        self.card.apply_theme()

    def set_file(self, path, chans):
        self.card.set_file(path, chans)

    def _paint(self, it, c):
        it.setIcon(COL_COLOUR, swatch(c.color, 14, 14))
        it.setToolTip(COL_COLOUR, f"{c.color}: click to change the colour of {c.name}")

    def _item_clicked(self, item, col):
        c = item.data(0, Qt.UserRole)
        if c is not None and col == COL_COLOUR:
            self.change_color([c])

    def _ask_color(self, initial, title):
        col = QColorDialog.getColor(QColor(initial), self, title)
        return col.name() if col.isValid() else None

    def change_color(self, chans):
        """Ask for a colour and give it to these channels."""
        if not chans:
            return
        title = f"Colour of {chans[0].name}" if len(chans) == 1 else f"Colour of {len(chans)} channels"
        new = self._ask_color(chans[0].color, title)
        if new:
            self.set_color(chans, new)

    def set_color(self, chans, color):
        for c in chans:
            c.color = color
            it = self.items.get(c.key)
            if it is not None:
                self._paint(it, c)
        self.colorChanged.emit([c.key for c in chans])

    def _title(self):
        shown = sum(c.visible for c in self.channels)
        self.count.setText(f"{shown} of {len(self.channels)}")
        self.title.setText("CHANNELS")

    def _item_changed(self, item, col):
        if self._quiet or col != 0:
            return
        c = item.data(0, Qt.UserRole)
        if c is None:
            return  # group row: its children report their own changes
        vis = item.checkState(0) == Qt.Checked
        if vis != c.visible:
            c.visible = vis
            self._title()
            self.changed.emit()

    def _filter(self, text):
        text = text.lower()
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            any_shown = False
            for k in range(g.childCount()):
                it = g.child(k)
                show = text in it.text(0).lower() or text in g.text(0).lower()
                it.setHidden(not show)
                any_shown |= show
            g.setHidden(not any_shown)

    def selected_channels(self):
        out = []
        for it in self.tree.selectedItems():
            c = it.data(0, Qt.UserRole)
            if c is not None:
                out.append(c)
            else:
                out += [it.child(k).data(0, Qt.UserRole) for k in range(it.childCount())]
        return out

    def _menu(self, pos):
        it = self.tree.itemAt(pos)
        if it is None:
            return
        if not it.isSelected():
            self.tree.clearSelection()
            it.setSelected(True)
        chans = self.selected_channels()
        if not chans:
            return
        used = sorted({c.strip for c in self.channels})
        m = QMenu(self)
        calc = [c for c in chans if c.calculated]
        if len(chans) == 1 and chans[0].kind == "formula":
            c = chans[0]
            m.addAction("Edit formula…", lambda: self.editRequested.emit(c))
            m.addAction("Duplicate", lambda: self.duplicateRequested.emit(c))
            m.addAction("Recalculate", lambda: self.recalcRequested.emit(c))
        if calc:
            m.addAction("Delete calculated channel" if len(calc) == 1 else
                        f"Delete {len(calc)} calculated channels", lambda: self.deleteRequested.emit(calc))
            m.addSeparator()
        m.addAction("Change colour…" if len(chans) == 1 else f"Change colour of {len(chans)} channels…",
                    lambda: self.change_color(chans))
        if len(chans) == 1:
            m.addAction("Show in overview", lambda: self.show_in_overview(chans[0]))
        m.addSeparator()
        for s in range(min(MAX_STRIPS, max(used) + 2)):
            label = f"Move to strip {s + 1}" if s in used else "Move to a new strip"
            m.addAction(label, lambda s=s: self.move(chans, s))
        m.addSeparator()
        m.addAction("Show only these", lambda: self.show_only(chans))
        m.addAction("Show all", self.show_all)
        m.exec(self.tree.viewport().mapToGlobal(pos))

    def move(self, chans, strip):
        for c in chans:
            c.strip = strip
            c.visible = True
        self._compact()
        self.populate(self.channels)
        self.changed.emit()

    def _compact(self):
        order = {s: i for i, s in enumerate(sorted({c.strip for c in self.channels}))}
        for c in self.channels:
            c.strip = order[c.strip]

    def show_only(self, chans):
        keep = {c.key for c in chans}
        for c in self.channels:
            c.visible = c.key in keep
        self.populate(self.channels)
        self.changed.emit()

    def hide_channels(self, chans):  # not hide(): that name is QWidget's own
        keys = {c.key for c in chans}
        for c in self.channels:
            if c.key in keys:
                c.visible = False
        self.populate(self.channels)
        self.changed.emit()

    def show_in_overview(self, c):
        if not c.visible:   # an unticked channel is ticked so it can be shown
            c.visible = True
            self.populate(self.channels)
            self.changed.emit()
        self.overviewRequested.emit(c.key)

    def hide_all(self):
        for c in self.channels:
            c.visible = False
        self.populate(self.channels)
        self.changed.emit()

    def show_all(self):
        for c in self.channels:
            c.visible = True
        self.populate(self.channels)
        self.changed.emit()


class FileCard(QWidget):
    """The open file at the top of the channel list: name, kind, rate, length and time range."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("filecard")
        self.setAttribute(Qt.WA_StyledBackground, True)
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 8, 10, 8)
        h.setSpacing(10)
        self.ic = QLabel()
        v = QVBoxLayout()
        v.setSpacing(1)
        self.name = QLabel("No file open")
        self.name.setObjectName("fname")
        self.meta = QLabel("Open a .tdms, .csv or catman .bin file")
        self.meta.setObjectName("fmeta")
        v.addWidget(self.name)
        v.addWidget(self.meta)
        h.addWidget(self.ic, 0, Qt.AlignTop)
        h.addLayout(v, 1)
        self.path = None

    def apply_theme(self):
        from . import icons, theme
        self.ic.setPixmap(icons.pixmap("file-chart-line", theme.ACC, 18))

    def set_file(self, path, chans):
        import os
        self.path = path
        name = os.path.basename(path)
        self.name.setText(name)
        self.name.setToolTip(path)
        kind = os.path.splitext(name)[1].lstrip(".").upper() or "File"
        bits = [kind if kind != "BIN" else "catman"]
        raw = [c for c in chans if not getattr(c, "calculated", False)] or chans
        if raw:
            dt = min(c.dt for c in raw if c.dt) if any(c.dt for c in raw) else 0
            if dt:
                r = 1 / dt
                bits.append(f"{r / 1000:g} kS/s" if r >= 1000 else f"{r:g} S/s")
            t0 = min(c.t0 for c in raw)
            t1 = max(c.t_end for c in raw)
            bits.append(f"{t1 - t0:.3f} s")
            bits.append(f"{t0:.3f} to {t1:.3f} s".replace("-", "−"))
        self.meta.setText(" · ".join(bits))

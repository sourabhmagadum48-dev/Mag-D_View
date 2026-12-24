"""Channel list: tick to show, click a colour to change it, right-click to move between strips."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QColorDialog, QLabel, QLineEdit, QMenu, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

MAX_STRIPS = 8
COL_NAME, COL_COLOUR, COL_UNIT, COL_STRIP = range(4)


def swatch(color, w=14, h=6):
    pm = QPixmap(w, h)
    pm.fill(QColor(color))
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
        lay.setContentsMargins(6, 6, 6, 6)
        self.title = QLabel("[ CHANNELS ]")
        self.title.setObjectName("hud")
        self.filter = QLineEdit(placeholderText="Filter channels")
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Channel", "Colour", "Unit", "Strip"])
        self.tree.setRootIsDecorated(True)
        self.tree.setColumnWidth(COL_NAME, 132)
        self.tree.setColumnWidth(COL_COLOUR, 44)
        self.tree.setColumnWidth(COL_UNIT, 62)
        self.tree.setColumnWidth(COL_STRIP, 34)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        hint = QLabel("Tick to show. Click a colour to change it. View > Hide all channels unticks every channel. "
                      "Right-click to change colour or move a channel to another strip.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        for w in (self.title, self.filter, self.tree, hint):
            lay.addWidget(w)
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

    def _paint(self, it, c):
        it.setIcon(COL_COLOUR, swatch(c.color, 28, 10))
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
        self.title.setText(f"[ CHANNELS ]  {shown}/{len(self.channels)}")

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

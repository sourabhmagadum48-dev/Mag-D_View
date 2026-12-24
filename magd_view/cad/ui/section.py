"""The CAD section: a library of opened files on the left, one tab per file, view only."""
import os
from PySide6.QtCore import Qt, QSettings, Signal
from PySide6.QtGui import QColor
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QListWidget, QListWidgetItem, QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QTabWidget, QTreeWidget, QTreeWidgetItem, QLabel,
                               QFileDialog, QStackedWidget, QMessageBox, QFrame)

from ...ui import theme
from .. import formats
from .common import tool, button_row, section_label, run_in_thread, short

KIND_NAMES = {"3d": "3D models", "2d": "2D drawings", "pcb": "PCB boards", "sch": "Schematics"}
RECENT_KEY = "cad/recent"


class Model3DViewer(QWidget):
    """Any 3D file (STEP, IGES, BREP, STL, OBJ, PLY, 3MF, glTF, OFF, VTK, VRML, COLLADA) in the studio viewer."""
    status = Signal(str)

    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = path; self.asm = None
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0)
        from .view3d import Viewer3D
        self.v3 = Viewer3D(); self.v3.status.connect(self.status); lay.addWidget(self.v3)

    def load(self):
        from .. import load3d
        self.asm = load3d.load(self.path)
        return self

    def show_loaded(self):
        self.v3.set_assembly(self.asm)

    def refresh_theme(self):
        self.v3.refresh_theme()

    def close_view(self):
        self.v3.close_view()


def viewer_for(path):
    kind, fmt = formats.kind_of(path)
    if kind is None:
        return None, fmt
    if kind == "3d":
        return Model3DViewer(path), fmt
    if kind == "pcb":
        from .pcbview import PcbViewer
        return PcbViewer(path), fmt
    if kind == "sch":
        from .pcbview import SchematicViewer
        return SchematicViewer(path), fmt
    from .view2d import DrawingViewer, PdfViewer
    if formats.ext_of(path) == ".pdf":
        return PdfViewer(path), fmt
    return DrawingViewer(path), fmt


class CadSection(QWidget):
    """Shown when you pick CAD in the Data | CAD switch. Nothing here edits a file."""
    status = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._statuses = {}
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        split = QSplitter(Qt.Horizontal); lay.addWidget(split, 1)
        # library
        lib = QWidget(); v = QVBoxLayout(lib); v.setContentsMargins(8, 8, 8, 8); v.setSpacing(6)
        v.addWidget(button_row(tool("OPEN FILES", "Open CAD files (Ctrl+O)", cb=self.open_files),
                               tool("FOLDER", "Open a folder: a Gerber set or a folder of CAD files", cb=self.open_folder), stretch=True))
        self.open_label = section_label("Open files"); v.addWidget(self.open_label)
        self.open_list = QListWidget(); self.open_list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.open_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.open_list.setTextElideMode(Qt.ElideMiddle)
        self.open_list.currentRowChanged.connect(lambda r: r >= 0 and self.tabs.setCurrentIndex(r))
        self.open_list.setContextMenuPolicy(Qt.ActionsContextMenu)
        self.open_list.setStyleSheet(f"QListWidget::item {{ border-bottom: 1px solid {theme.LINE}; }}"
                                     f"QListWidget::item:selected {{ background: {theme.PANEL2}; border-left: 3px solid {theme.ACC}; }}")
        a_close = QAction("Close", self.open_list); a_close.triggered.connect(lambda: self.close_tab()); self.open_list.addAction(a_close)
        v.addWidget(self.open_list, 3)
        self.b_close = tool("CLOSE FILE", "Close the selected file (Ctrl+W)", cb=lambda: self.close_tab())
        self.b_close_all = tool("CLOSE ALL", "Close every open file", cb=self.close_all)
        v.addWidget(button_row(self.b_close, self.b_close_all))
        v.addWidget(section_label("Library (recent)"))
        self.tree = QTreeWidget(); self.tree.setHeaderHidden(True); self.tree.itemActivated.connect(self._tree_open)
        self.tree.itemDoubleClicked.connect(self._tree_open); v.addWidget(self.tree, 2)
        self.b_clear = tool("CLEAR LIST", "Forget the recent files (the files stay where they are)", cb=self.clear_recent)
        v.addWidget(button_row(self.b_clear))
        lib.setMinimumWidth(220); split.addWidget(lib)
        # tabs
        self.stack = QStackedWidget()
        self.tabs = QTabWidget(); self.tabs.setDocumentMode(True)
        self.tabs.tabBar().hide()          # open files are listed at the side, with a scroll bar
        self.tabs.tabCloseRequested.connect(self.close_tab); self.tabs.currentChanged.connect(self._tab_changed)
        self.empty = self._empty_page()
        self.stack.addWidget(self.empty); self.stack.addWidget(self.tabs)
        split.addWidget(self.stack); split.setSizes([250, 1100]); split.setStretchFactor(1, 1)
        # status line
        bar = QFrame(); bar.setObjectName("cadStatus"); h = QHBoxLayout(bar); h.setContentsMargins(10, 3, 10, 3)
        self.st = QLabel("CAD · view only · nothing is changed or uploaded"); h.addWidget(self.st, 1)
        lay.addWidget(bar)
        self.status.connect(self.st.setText)
        self._fill_tree()

    def _empty_page(self):
        w = QWidget(); v = QVBoxLayout(w); v.addStretch(1)
        t = QLabel("Drop CAD files here, or use Open files / Open folder")
        t.setAlignment(Qt.AlignCenter); t.setStyleSheet("font-size:14pt;")
        f = QLabel(
            "<b>3D</b>: STEP, IGES, BREP, STL, OBJ, PLY, 3MF, glTF/GLB, OFF, VTK, VRML, COLLADA<br>"
            "<b>2D</b>: DXF, DWG (with ODA File Converter), PDF, SVG, PNG/JPG/TIFF<br>"
            "<b>PCB</b>: KiCad board + schematic, Gerber and drill sets (folder or zip)<br><br>"
            "View only. Files are read on this computer and never changed.")
        f.setAlignment(Qt.AlignCenter); f.setStyleSheet(f"color:{theme.MUTE};")
        v.addWidget(t); v.addWidget(f); v.addStretch(2)
        return w

    # ---------------------------------------------------------------- library
    def _recent(self):
        r = QSettings().value(RECENT_KEY, []) or []
        return [x for x in (r if isinstance(r, list) else [r]) if x]

    def _remember(self, path):
        r = [path] + [x for x in self._recent() if x != path]
        QSettings().setValue(RECENT_KEY, r[:40]); self._fill_tree()

    def clear_recent(self):
        QSettings().setValue(RECENT_KEY, []); self._fill_tree()

    def _fill_tree(self):
        self.tree.clear(); groups = {}
        for p in self._recent():
            kind, fmt = formats.kind_of(p) if os.path.exists(p) else (None, "")
            if kind is None:
                continue
            g = groups.get(kind)
            if g is None:
                g = groups[kind] = QTreeWidgetItem([KIND_NAMES[kind]]); g.setFlags(Qt.ItemIsEnabled)
            it = QTreeWidgetItem(g, [os.path.basename(p.rstrip("/\\")) or p]); it.setData(0, Qt.UserRole, p)
            it.setToolTip(0, f"{fmt}\n{p}")
        for k in ("3d", "pcb", "sch", "2d"):
            if k in groups:
                self.tree.addTopLevelItem(groups[k]); groups[k].setExpanded(True)
        self.tree.expandAll()
        self.b_clear.setEnabled(bool(groups))

    def _tree_open(self, item, col=0):
        p = item.data(0, Qt.UserRole)
        if p: self.open_path(p)

    # ---------------------------------------------------------------- opening
    def open_files(self):
        pats = " ".join("*" + e for e in formats.ALL_OPEN_EXTS)
        files, _ = QFileDialog.getOpenFileNames(self, "Open CAD files", self._last_dir(), f"CAD files ({pats});;All files (*)")
        self._open_many(files)

    def open_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Open a folder (Gerber set or CAD files)", self._last_dir())
        if d: self.open_path(d)

    def model_folders(self):
        """Folders where boards look for their parts' 3D models (besides the board's own folder and KiCad's library)."""
        d = QSettings().value("cad/model_dirs", []) or []
        d = [x for x in (d if isinstance(d, list) else [d]) if x]
        box = QMessageBox(self); box.setWindowTitle("3D model folders for boards")
        box.setText("Boards look for their parts' 3D models (STEP or WRL) in the board's own folder, in KiCad's "
                    "3D library when KiCad is installed, and in these folders:\n\n" + ("\n".join(d) if d else "(none yet)"))
        add = box.addButton("Add folder…", QMessageBox.ActionRole); clear = box.addButton("Clear list", QMessageBox.ResetRole)
        box.addButton(QMessageBox.Close); box.exec()
        if box.clickedButton() is add:
            f = QFileDialog.getExistingDirectory(self, "Folder with 3D models", self._last_dir())
            if f and f not in d:
                QSettings().setValue("cad/model_dirs", d + [f]); self.status.emit(f"Boards will also look in {f} (open the board again)")
        elif box.clickedButton() is clear:
            QSettings().setValue("cad/model_dirs", [])

    def _last_dir(self):
        r = self._recent()
        return os.path.dirname(r[0]) if r else os.path.expanduser("~")

    def _open_many(self, paths):
        # Several Gerber files picked together open as one board.
        gb = [p for p in paths if formats.is_gerber_name(p)]
        rest = [p for p in paths if p not in gb]
        if len(gb) >= 2:
            self.open_path(os.path.dirname(gb[0]))
        else:
            rest += gb
        for p in rest:
            self.open_path(p)

    def open_path(self, path):
        path = os.path.abspath(path)
        for i in range(self.tabs.count()):
            if getattr(self.tabs.widget(i), "path", None) == path:
                self.tabs.setCurrentIndex(i); return
        if os.path.isdir(path) and not formats.gerber_files(path):
            found = formats.scan_folder(path)
            if not found:
                self._say("Nothing to open", "That folder has no files Mag-D View can show."); return
            for p in found[:20]:
                self.open_path(p)
            return
        w, fmt = viewer_for(path)
        if w is None:
            self._say("Can't open this file", fmt); return
        name = os.path.basename(path.rstrip("/\\")) or path
        i = self.tabs.addTab(w, f"{name}  ·  {fmt}"); self.tabs.setTabToolTip(i, path)
        it = QListWidgetItem(); it.setToolTip(path); self.open_list.insertItem(i, it)
        lab = QLabel(f"<div style='font-weight:600'>{short(name, 34)}</div>"
                     f"<div style='color:{theme.MUTE}; font-size:11px'>{fmt} · {short(os.path.dirname(path), 30)}</div>")
        lab.setContentsMargins(8, 5, 8, 5); lab.setAttribute(Qt.WA_TransparentForMouseEvents)
        it.setSizeHint(lab.sizeHint()); self.open_list.setItemWidget(it, lab)
        self.open_label.setText(f"OPEN FILES ({self.open_list.count()})")
        self.tabs.setCurrentIndex(i); self.stack.setCurrentIndex(1)
        w.status.connect(lambda s, w=w: self._status_of(w, s))
        self._status_of(w, f"Opening {name} …")
        run_in_thread(self, w.load, lambda _r, w=w, p=path: self._loaded(w, p), lambda m, w=w, n=name, p=path: self._failed(w, n, p, m))

    def _loaded(self, w, path):
        try:
            w.show_loaded()
            self._remember(path)
        except Exception as e:
            import traceback; traceback.print_exc()
            self._failed(w, os.path.basename(path), path, str(e))

    def _failed(self, w, name, path, msg):
        i = self.tabs.indexOf(w)
        if i >= 0:
            self.close_tab(i)
        self._say(f"Couldn't open {name}", f"{msg}\n\n{path}")

    def _say(self, title, text):
        self.status.emit(f"{title}: {text.splitlines()[0]}")
        QMessageBox.information(self, title, text)

    def _status_of(self, w, s):
        self._statuses[id(w)] = s
        if self.tabs.currentWidget() is w:
            self.status.emit(s)

    def _tab_changed(self, i):
        self.open_list.blockSignals(True); self.open_list.setCurrentRow(i); self.open_list.blockSignals(False)
        w = self.tabs.widget(i)
        if w is not None:
            self.status.emit(self._statuses.get(id(w), ""))
        else:
            self.stack.setCurrentIndex(0); self.status.emit("CAD · view only · nothing is changed or uploaded")

    def close_tab(self, i=None):
        i = self.tabs.currentIndex() if i is None else i
        w = self.tabs.widget(i)
        if w is None: return
        self.tabs.removeTab(i)
        self.open_list.takeItem(i)
        self.open_label.setText(f"OPEN FILES ({self.open_list.count()})" if self.open_list.count() else "OPEN FILES")
        if hasattr(w, "close_view"):
            try: w.close_view()
            except Exception: pass
        w.deleteLater()
        if self.tabs.count() == 0:
            self.stack.setCurrentIndex(0)

    def close_all(self):
        while self.tabs.count():
            self.close_tab(0)

    def refresh_theme(self):
        for i in range(self.tabs.count()):
            w = self.tabs.widget(i)
            for target in (w, getattr(w, "v3", None)):
                if target is not None and hasattr(target, "refresh_theme"):
                    target.refresh_theme()
            if hasattr(w, "view") and hasattr(w, "_look"):
                w._look(getattr(w, "_look_i", 0))
        self.empty.deleteLater(); self.empty = self._empty_page(); self.stack.insertWidget(0, self.empty)
        if self.tabs.count() == 0: self.stack.setCurrentIndex(0)

    # ---------------------------------------------------------------- drag and drop
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls(): e.acceptProposedAction()

    def dropEvent(self, e):
        self._open_many([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

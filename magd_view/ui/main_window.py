"""The main window: channel list, strips, readout, status bar."""
import os

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QAction, QActionGroup, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (QApplication, QFileDialog, QLabel, QMainWindow, QMenu, QMessageBox,
                               QProgressDialog, QSizePolicy, QSplitter, QWidget, QWidgetAction)

from .. import APP_NAME, __version__
from ..io.base import Cancelled, reader_for
from ..io.export import export_csv
from ..model import marks
from ..model.channel import x_text
from . import plot_tools, theme
from .channel_panel import MAX_STRIPS, ChannelPanel
from .open_dialog import OpenDialog
from .plot_area import PlotArea
from .readout import Readout
from .sysinfo import gb, total_ram

FILE_FILTER = ("Test data (*.tdms *.csv *.txt *.bin);;TDMS (*.tdms);;CSV (*.csv *.txt);;"
               "catman binary (*.bin);;All files (*)")


def assign_layout(channels):
    """Colours in order; channels with the same unit share a strip."""
    strips = {}
    for k, c in enumerate(channels):
        c.color = theme.TRACE_COLORS[k % len(theme.TRACE_COLORS)]
        u = c.unit.strip().lower()
        if u not in strips:
            strips[u] = min(len(strips), MAX_STRIPS - 1)
        c.strip = strips[u]
        c.visible = True


class LoadWorker(QObject):
    progress = Signal(int, str)
    done = Signal(list)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, path, infos, ta, tb):
        super().__init__()
        self.args = (path, infos, ta, tb)
        self.stop = False

    def run(self):
        path, infos, ta, tb = self.args
        try:
            chans = reader_for(path).load(path, infos, ta, tb,
                                          progress=lambda f, m: self.progress.emit(int(f * 100), m),
                                          cancelled=lambda: self.stop)
            self.done.emit(chans)
        except Cancelled:
            self.cancelled.emit()
        except Exception as e:  # shown to the user, with the error's kind when it has no text
            self.failed.emit(str(e) or type(e).__name__)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1440, 880)
        self.setAcceptDrops(True)
        self.channels = []
        self.path = None
        self.load_seconds = None
        self._thread = None
        self._prog = None

        self.panel = ChannelPanel()
        self.plot = PlotArea()
        self.readout = Readout()
        right = QSplitter(Qt.Vertical)
        right.addWidget(self.plot)
        right.addWidget(self.readout)
        right.setSizes([680, 170])
        self.right = right
        self._ctx = None
        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.panel)
        split.addWidget(right)
        split.setSizes([290, 1150])
        split.setStretchFactor(1, 1)
        self.setCentralWidget(split)
        self._actions()
        self._status()
        self.panel.changed.connect(self._layout_changed)
        self.panel.colorChanged.connect(self._colors_changed)
        self.panel.overviewRequested.connect(self.plot.set_overview)
        self.plot.glw.scene().sigMouseClicked.connect(self._plot_clicked)
        self.split = split
        self._plot_only = None     # what to bring back when leaving plot only
        self._peek = False
        self._make_hint()
        self.plot.viewChanged.connect(self._view_changed)
        self.plot.cursorsChanged.connect(lambda a, b: self.readout.update_values(self.channels, a, b))
        self.plot.contextRequested.connect(self.plot_menu)
        theme.dark_title_bar(self)

    # ----- menus, toolbar, status bar
    def _act(self, text, slot, key=None, checkable=False):
        a = QAction(text, self, checkable=checkable)
        if key:
            a.setShortcut(QKeySequence(key))
        a.triggered.connect(slot)
        return a

    def _actions(self):
        A = self._act
        self.a_open = A("Open…", lambda: self.open_file(), QKeySequence.Open)
        self.a_csv = A("Export range to CSV…", self.export_csv, "Ctrl+E")
        self.a_png = A("Export picture (PNG)…", self.export_png, "Ctrl+P")
        self.a_exit = A("Exit", self.close, "Ctrl+Q")
        # zoom
        self.a_fit = A("Fit all", self.plot.fit_all, "Home")
        self.a_back = A("Zoom back", self.plot.zoom_back, "Backspace")
        self.a_range = A("Set time range…", self.set_time_range, "Ctrl+R")
        self.a_fity = A("Fit Y of this strip", self.fit_y, "Y")
        # measure and cursors
        self.a_measure = A("Measure here", self.measure_here, "M")
        self.a_unmeasure = A("Clear measure", self.escape, "Esc")
        self.a_c1 = A("Put C1 here", lambda: self.put_cursor(0), "1")
        self.a_c2 = A("Put C2 here", lambda: self.put_cursor(1), "2")
        self.a_cutab = A("Measure C1 to C2 (table)", self.cursor_table)
        self.a_cur = A("Cursors on or off", self.toggle_cursors, "C", checkable=True)
        self.a_cur.setIconText("Cursors")
        self.a_cur.setChecked(True)
        self.a_curview = A("Bring cursors into view", self.plot.cursors_into_view, "V")
        self.a_c1max = A("Put C1 on the max in view", lambda: self.cursor_to_extreme("max"))
        self.a_c1min = A("Put C1 on the min in view", lambda: self.cursor_to_extreme("min"))
        # marks
        self.a_marker = A("Add marker here…", self.add_marker, "K")
        self.a_limit = A("Add limit line on this strip…", self.add_limit, "L")
        self.a_remove = A("Remove this marker or limit", self.remove_mark)
        self.a_clear = A("Clear all markers and limits", self.clear_marks)
        self.a_savem = A("Save markers and limits with the file", self.save_marks)
        self.a_loadm = A("Load markers and limits", self.load_marks)
        # data
        self.a_samples = A("Show as table", self.show_table, "T")
        self.a_stats = A("Statistics of the view…", self.show_stats)
        self.a_copypic = A("Copy picture of the plots", self.copy_picture, "Ctrl+Shift+C")
        self.a_copycur = A("Copy values at cursors", self.copy_cursor_values)
        # look
        self.a_grid = A("Grid on or off", self.plot.set_grid, "G", checkable=True)
        self.a_grid.setChecked(True)
        self.a_dots = A("Show sample dots", self.plot.set_dots, checkable=True)
        self.a_dots.setToolTip("Mark each sample with a dot when zoomed in far enough to see single samples")
        self.a_sety = A("Set Y range of this strip…", self.set_y_range)
        self.a_yauto = A("Y range: auto (untick for fixed)", self.set_yauto, checkable=True)
        self.a_hide = A("Hide this strip", self.hide_strip)
        self.a_showall = A("Show all channels", lambda: self.panel.show_all())
        self.a_hideall = A("Hide all channels", lambda: self.panel.hide_all())
        # theme and layout
        self.theme_group = QActionGroup(self)
        self.a_dark = A("Dark", lambda: self.set_theme("dark"), checkable=True)
        self.a_light = A("Light", lambda: self.set_theme("light"), checkable=True)
        for a in (self.a_dark, self.a_light):
            self.theme_group.addAction(a)
        (self.a_light if theme.NAME == "light" else self.a_dark).setChecked(True)
        self.a_theme = A("Switch dark or light", self.toggle_theme, "Ctrl+Shift+T")
        self.a_chlist = A("Channel list", self.set_channel_list, "Ctrl+B", checkable=True)
        self.a_chlist.setChecked(True)
        self.a_plotonly = A("Plot only (full screen)", self.set_plot_only, "F11", checkable=True)
        self.a_peek = A("Show channels over the plot", self.peek_channels, "F2")
        self.a_live = QAction("Live streaming (on hold)", self)
        self.a_live.setEnabled(False)
        self.a_about = A(f"About {APP_NAME}", self.about)

        mb = self.menuBar()

        def menu(title, items):
            m = mb.addMenu(title)
            for a in items:
                m.addSeparator() if a is None else m.addAction(a)
            return m
        menu("File", (self.a_open, None, self.a_csv, self.a_png, None, self.a_exit))
        menu("Edit", (self.a_copypic, self.a_copycur, None, self.a_remove, self.a_clear))
        vm = menu("View", (self.a_back, self.a_fit, self.a_range, None, self.a_fity, self.a_sety,
                           self.a_yauto, None, self.a_grid, self.a_dots, None, self.a_hide, self.a_showall,
                           self.a_hideall, None, self.a_chlist, self.a_plotonly, self.a_peek, None))
        tm = vm.addMenu("Theme")
        tm.addAction(self.a_dark)
        tm.addAction(self.a_light)
        tm.addSeparator()
        tm.addAction(self.a_theme)
        vm.aboutToShow.connect(self._sync_strip_actions)
        menu("Measure", (self.a_measure, self.a_unmeasure, None, self.a_cur, self.a_curview, self.a_c1,
                         self.a_c2, self.a_cutab, None, self.a_c1max, self.a_c1min))
        menu("Mark", (self.a_marker, self.a_limit, None, self.a_savem, self.a_loadm))
        menu("Data", (self.a_samples, self.a_stats))
        mb.addMenu("Live").addAction(self.a_live)
        mb.addMenu("Help").addAction(self.a_about)
        tb = self.addToolBar("Main")
        tb.setMovable(False)
        self.toolbar = tb
        from .brand import logo_pixmap
        lg = QLabel()
        lg.setPixmap(logo_pixmap(96))
        lg.setStyleSheet("padding:0 10px 0 4px; background:transparent;")
        tb.addWidget(lg)
        for a in (self.a_open, self.a_fit, self.a_back, self.a_cur, self.a_csv):
            tb.addAction(a)
        sp = QWidget()
        sp.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(sp)
        hint = QLabel("Drag: zoom   Shift+drag: pan   Wheel: zoom time   Ctrl+wheel: zoom Y   "
                      "Double-click: fit   Right-click: menu")
        hint.setObjectName("muted")
        tb.addWidget(hint)

    # ----- theme
    def set_theme(self, name):
        """Switch the whole app to the dark or light look and remember it."""
        old = theme.NAME
        theme.apply(QApplication.instance(), name)
        theme.save_theme(theme.NAME)
        (self.a_light if theme.NAME == "light" else self.a_dark).setChecked(True)
        if theme.NAME != old:
            for c in self.channels:   # stock colours follow the look; colours you picked stay
                k = theme.trace_index(c.color)
                if k is not None:
                    c.color = theme.TRACE_COLORS[k]
            self.panel.populate(self.channels)
            self.plot.apply_theme()
            self.readout.update_values(self.channels, *self.plot.cur)
            self._style_hint()
            theme.dark_title_bar(self)

    def toggle_theme(self):
        self.set_theme("light" if theme.NAME == "dark" else "dark")

    # ----- channel list, plot only, peek
    def _make_hint(self):
        self.hint = QLabel("PLOT ONLY   F2 channels   Esc back", self.plot)
        self.hint.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._style_hint()
        self.hint.hide()

    def _style_hint(self):
        self.hint.setStyleSheet(f"background:{theme.PANEL2}; color:{theme.ACC}; border:1px solid {theme.LINE};"
                                "padding:4px 10px; font-family:Consolas,'DejaVu Sans Mono',monospace;")
        self.hint.adjustSize()

    def _place_overlays(self):
        self.hint.move(max(0, self.plot.width() - self.hint.width() - 16), 6)
        if self._peek:
            self.panel.setGeometry(0, 0, min(self.panel.sizeHint().width() + 60, 360),
                                   max(200, self.plot.height() - self.plot.ov.height()))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._place_overlays()

    def set_channel_list(self, on):
        if self._peek:
            self._unpeek()
        self.panel.setVisible(on)
        self.a_chlist.setChecked(on)

    def set_plot_only(self, on):
        """F11: only the plots, full screen. Esc or F11 again brings back the view as it was."""
        if on and self._plot_only is None:
            self._plot_only = dict(panel=self.panel.isVisible(), readout=self.readout.isVisible(),
                                   toolbar=self.toolbar.isVisible(), status=self.statusBar().isVisible(),
                                   full=self.isFullScreen(), max=self.isMaximized())
            self.panel.setVisible(False)
            self.readout.setVisible(False)
            self.toolbar.setVisible(False)
            if not self.isFullScreen():
                self.showFullScreen()
            self.hint.show()
            self.hint.raise_()
        elif not on and self._plot_only is not None:
            if self._peek:
                self._unpeek()
            st, self._plot_only = self._plot_only, None
            self.panel.setVisible(st["panel"])
            self.readout.setVisible(st["readout"])
            self.toolbar.setVisible(st["toolbar"])
            if not st["full"]:
                self.showMaximized() if st["max"] else self.showNormal()
            self.hint.hide()
        self.a_plotonly.setChecked(self._plot_only is not None)
        self.a_chlist.setChecked(self.panel.isVisible() or self._peek)
        self._place_overlays()

    def peek_channels(self):
        """F2: in plot only, the channel list over the plot for a quick change (F2 again to hide).
        Otherwise it shows or hides the channel list."""
        if self._plot_only is None:
            self.set_channel_list(not self.panel.isVisible())
            return
        if self._peek:
            self._unpeek()
            return
        self._peek = True
        self.panel.setParent(self.plot)
        self.panel.setAttribute(Qt.WA_StyledBackground, True)
        self.panel.setStyleSheet(f"ChannelPanel {{ background:{theme.PANEL}; border-right:1px solid {theme.ACC}; }}")
        self._place_overlays()
        self.panel.show()
        self.panel.raise_()
        self.hint.raise_()

    def _unpeek(self):
        if not self._peek:
            return
        self._peek = False
        self.panel.setStyleSheet("")
        self.panel.setVisible(False)
        self.split.insertWidget(0, self.panel)
        self.split.setSizes([290, max(400, self.split.width() - 290)])
        if self._plot_only is None:
            self.panel.setVisible(True)

    def _plot_clicked(self, ev):
        if self._peek:
            self._unpeek()

    def escape(self):
        """Esc: hide the channels shown over the plot, else clear the measure box, else leave plot only."""
        if self._peek:
            self._unpeek()
        elif self.plot.measure is not None:
            self.plot.clear_measure()
        elif self._plot_only is not None:
            self.set_plot_only(False)

    def _status(self):
        self.s = [QLabel() for _ in range(5)]
        for lab in self.s:
            self.statusBar().addWidget(lab)
        self.s[0].setText("Open a .tdms, .csv or catman .bin file, or drop one on the window.")

    def _view_changed(self, d):
        if not d:
            return
        if self.plot.samples:
            self.s[0].setText(f"View samples {d['t0']:.0f} to {d['t1']:.0f} (no time column)")
        else:
            self.s[0].setText(f"View {d['t0']:.6g} to {d['t1']:.6g} s")
        self.s[1].setText(f"{d['in_view']:,} samples per channel in view")
        self.s[2].setText(f"{d['points']:,} points drawn, {d['read']:,} values read")
        self.s[3].setText(f"Redraw {d['ms']:.1f} ms")

    # ----- files
    def open_file(self, path=None, ask=True):
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Open test data", "", FILE_FILTER)
            if not path:
                return
        try:
            infos = reader_for(path).list_channels(path)
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, f"Couldn't read {os.path.basename(path)}.\n\n{e}")
            return
        if not infos:
            QMessageBox.warning(self, APP_NAME, "No numeric channels found in this file.")
            return
        ta = tb = None
        need = sum(i.n for i in infos) * 4.13
        if ask or need > total_ram() / 2:
            dlg = OpenDialog(path, infos, self)
            if not dlg.exec():
                return
            infos, ta, tb = dlg.selection()
        self._start_load(path, infos, ta, tb)

    def _start_load(self, path, infos, ta, tb):
        import time
        self._t_load = time.perf_counter()
        self._load_path = path
        self._prog = QProgressDialog("Reading…", "Cancel", 0, 100, self)
        self._prog.setWindowTitle(APP_NAME)
        self._prog.setWindowModality(Qt.WindowModal)
        self._prog.setMinimumDuration(300)
        th = QThread(self)
        w = LoadWorker(path, infos, ta, tb)
        w.moveToThread(th)
        th.started.connect(w.run)
        # slots on this window, so they run on the UI thread (queued)
        w.progress.connect(self._load_progress)
        w.done.connect(self._load_done)
        w.failed.connect(self._load_failed)
        w.cancelled.connect(self._load_finish)
        self._prog.canceled.connect(self._load_cancel)
        self._thread = (th, w)
        th.start()

    def _load_progress(self, v, msg):
        # setValue on a modal dialog runs pending events, and the load can finish (and close
        # the dialog) inside it, so hold our own reference and set the label first.
        prog = self._prog
        if prog is not None:
            prog.setLabelText(msg)
            prog.setValue(v)

    def _load_cancel(self):
        if self._thread:
            self._thread[1].stop = True

    def _load_finish(self):
        if self._prog:
            self._prog.close()
            self._prog = None
        if self._thread:
            th, _ = self._thread
            th.quit()
            th.wait()
            self._thread = None

    def _load_done(self, chans):
        self._load_finish()
        self.set_channels(chans, self._load_path)

    def _load_failed(self, err):
        self._load_finish()
        QMessageBox.warning(self, APP_NAME, f"Couldn't load the file.\n\n{err}")

    def load_now(self, path, infos=None, ta=None, tb=None):
        """Load on this thread (tests and scripts)."""
        import time
        t = time.perf_counter()
        r = reader_for(path)
        chans = r.load(path, infos or r.list_channels(path), ta, tb)
        self._t_load = t
        self.set_channels(chans, path)
        return chans

    def set_channels(self, chans, path):
        import time
        self.load_seconds = time.perf_counter() - getattr(self, "_t_load", time.perf_counter())
        assign_layout(chans)
        self.channels = chans
        self.path = path
        self.panel.populate(chans)
        self.plot.set_channels(chans)
        self.readout.update_values(chans, *self.plot.cur)
        self.setWindowTitle(f"{APP_NAME} · {os.path.basename(path)}")
        mem = sum(c.nbytes for c in chans)
        notes = {getattr(c, "note", "") for c in chans} - {""}
        self.s[4].setText(f"{len(chans)} channels, {gb(mem)} in memory, loaded in {self.load_seconds:.2f} s"
                          + (f" · {', '.join(notes)}" if notes else ""))
        if os.path.exists(marks.sidecar_path(path)):
            self.statusBar().showMessage("This file has saved markers and limits: "
                                         "Mark > Load markers and limits", 10000)

    def _colors_changed(self, keys):
        self.plot.set_colors(keys)
        self.readout.update_values(self.channels, *self.plot.cur)

    def _layout_changed(self):
        self.plot.rebuild()
        self.readout.update_values(self.channels, *self.plot.cur)

    # ----- the plot menu (right-click) and the actions behind it
    def _where(self):
        """(strip index, time, value) the plot actions work on: the right-click spot,
        else the pointer, else the middle of the first strip."""
        if not self.plot.strips:
            return None
        if self._ctx is not None:
            return self._ctx
        h = self.plot.hover
        if h is not None and h[0] < len(self.plot.strips):
            return h
        a, b = self.plot.view_range()
        lo, hi = self.plot.strips[0].vb.viewRange()[1]
        return (0, (a + b) / 2, (lo + hi) / 2)

    @staticmethod
    def _header(menu, text):
        lab = QLabel(text)
        lab.setStyleSheet(f"color:{theme.MUTE}; font-family:Consolas,'DejaVu Sans Mono',monospace;"
                          "font-size:8pt; letter-spacing:2px; padding:5px 10px 2px 10px; background:transparent;")
        wa = QWidgetAction(menu)
        wa.setDefaultWidget(lab)
        wa.setEnabled(False)
        menu.addAction(wa)

    def _sync_strip_actions(self):
        w = self._where()
        on = w is not None
        for a in (self.a_fity, self.a_sety, self.a_yauto, self.a_hide):
            a.setEnabled(on)
        if on:
            self.a_yauto.setChecked(self.plot.strips[w[0]].yauto)

    def build_plot_menu(self, i, t, y):
        """The right-click menu for strip i at time t, value y."""
        self._ctx = (i, t, y)
        strip = self.plot.strips[i]
        near = marks.nearest_channel(strip.chans, t, y)
        m = QMenu(self)
        self._header(m, "ZOOM")
        for a in (self.a_back, self.a_fit, self.a_range, self.a_fity):
            m.addAction(a)
        self._header(m, "MEASURE")
        m.addAction(self.a_measure)
        if self.plot.measure is not None:
            m.addAction(self.a_unmeasure)
        for a in (self.a_c1, self.a_c2, self.a_cutab):
            m.addAction(a)
        self._header(m, "MARK")
        for a in (self.a_marker, self.a_limit, self.a_samples):
            m.addAction(a)
        m.addSeparator()

        ed = m.addMenu("Edit")
        for a in (self.a_copypic, self.a_copycur, None, self.a_csv, self.a_png, None):
            ed.addSeparator() if a is None else ed.addAction(a)
        mk = self.plot.near_mark(i, t, y)
        if mk is not None:
            name = mk.label or ("marker" if isinstance(mk, marks.Marker) else f"limit {mk.value:.6g}")
            ed.addAction(f"Remove {name}", lambda mk=mk: self.plot.remove_mark(mk))
        else:
            ra = ed.addAction("Remove this marker or limit")
            ra.setEnabled(False)
            ra.setToolTip("Right-click on a marker or limit line to remove it.")
        ed.addAction(self.a_clear)
        self.a_clear.setEnabled(bool(self.plot.markers or self.plot.limits))

        vw = m.addMenu("View")
        self._sync_strip_actions()
        for a in (self.a_cur, self.a_grid, self.a_dots, None, self.a_sety, self.a_yauto):
            vw.addSeparator() if a is None else vw.addAction(a)
        mv = vw.addMenu("Move channel to strip")
        used = sorted({c.strip for c in self.channels if c.visible})
        for c in strip.chans:
            sub = mv.addMenu(c.name)
            for sid in range(min(MAX_STRIPS, max(used) + 2)):
                if sid == c.strip:
                    continue
                label = f"Strip {used.index(sid) + 1}" if sid in used else "A new strip"
                sub.addAction(label, lambda c=c, sid=sid: self.panel.move([c], sid))
        vw.addAction(self.a_hide)
        vw.addAction(self.a_showall)
        vw.addAction(self.a_hideall)

        ex = m.addMenu("Extras")
        mx = ex.addAction(f"Put C1 on the max in view ({near.name})", lambda: self.cursor_to_extreme("max"))
        mn = ex.addAction(f"Put C1 on the min in view ({near.name})", lambda: self.cursor_to_extreme("min"))
        mx.setToolTip("Uses the trace closest to where you right-clicked.")
        mn.setToolTip(mx.toolTip())
        ex.addAction(self.a_stats)
        ex.addSeparator()
        ex.addAction(self.a_savem)
        ex.addAction(self.a_loadm)
        has_file = bool(self.path)
        self.a_savem.setEnabled(has_file and bool(self.plot.markers or self.plot.limits))
        self.a_loadm.setEnabled(has_file and os.path.exists(marks.sidecar_path(self.path)))
        return m

    def plot_menu(self, i, t, y, screen_pos):
        m = self.build_plot_menu(i, t, y)
        try:
            m.exec(screen_pos)
        finally:
            self._ctx = None
            for a in (self.a_clear, self.a_savem, self.a_loadm):
                a.setEnabled(True)

    # zoom
    def set_time_range(self):
        if not self.plot.strips:
            return
        a, b = self.plot.view_range()
        v = plot_tools.ask(self, "Set time range", [("From (s)", f"{a:.9g}"), ("To (s)", f"{b:.9g}")],
                           numbers=("From (s)", "To (s)"),
                           note=f"The record runs from {self.plot.t_min:.6g} to {self.plot.t_max:.6g} s.")
        if v and v["From (s)"] != v["To (s)"]:
            self.plot.set_x(*sorted((v["From (s)"], v["To (s)"])))

    def fit_y(self):
        w = self._where()
        if w:
            self.plot.fit_y(w[0])

    def set_y_range(self):
        w = self._where()
        if not w:
            return
        lo, hi = self.plot.strips[w[0]].vb.viewRange()[1]
        v = plot_tools.ask(self, "Set Y range", [("Top", f"{hi:.6g}"), ("Bottom", f"{lo:.6g}")],
                           numbers=("Top", "Bottom"))
        if v and v["Top"] != v["Bottom"]:
            self.plot.set_y(w[0], v["Bottom"], v["Top"])
            self.a_yauto.setChecked(False)

    def set_yauto(self, on):
        w = self._where()
        if w:
            self.plot.set_yauto(w[0], on)

    def hide_strip(self):
        w = self._where()
        if w:
            self.panel.hide_channels(self.plot.strips[w[0]].chans)

    # measure and cursors
    def measure_here(self):
        w = self._where()
        if w:
            self.plot.set_measure(*w)

    def _cursors_on(self):
        if not self.a_cur.isChecked():
            self.a_cur.setChecked(True)
            self.plot.show_cursors(True)

    def toggle_cursors(self, on):
        self.plot.show_cursors(on)

    def put_cursor(self, k):
        w = self._where()
        if not w:
            return
        self._cursors_on()
        cur = list(self.plot.cur)
        cur[k] = min(max(w[1], self.plot.t_min), self.plot.t_max)
        self.plot.set_cursors(*cur)

    def cursor_table(self):
        self._cursors_on()
        a, b = self.plot.view_range()
        if not any(a <= c <= b for c in self.plot.cur):
            self.plot.cursors_into_view()
        sizes = self.right.sizes()
        if sizes[1] < 80:
            self.right.setSizes([max(200, sum(sizes) - 200), 200])
        self.readout.refresh()
        self.readout.table.setFocus()

    def cursor_to_extreme(self, which):
        w = self._where()
        if not w:
            return
        ch = marks.nearest_channel(self.plot.strips[w[0]].chans, w[1], w[2])
        a, b = self.plot.view_range()
        t = marks.extreme_time(ch, a, b, which)
        if t is None:
            return
        self._cursors_on()
        self.plot.set_cursors(t, self.plot.cur[1])
        self.statusBar().showMessage(f"C1 on the {which} of {ch.name} in view: "
                                     f"{ch.value_at(t):.6g} {ch.unit} at {x_text(t, self.plot.samples)}", 8000)

    # marks
    def add_marker(self):
        w = self._where()
        if not w:
            return
        n = len(self.plot.markers) + 1
        v = plot_tools.ask(self, "Add marker", [("Time (s)", f"{w[1]:.9g}"), ("Label", f"M{n}")],
                           numbers=("Time (s)",), note="A labelled line across every strip.")
        if v:
            self.plot.add_marker(v["Time (s)"], v["Label"])

    def add_limit(self):
        w = self._where()
        if not w:
            return
        chans = self.plot.strips[w[0]].chans
        unit = chans[0].unit
        val = f"Value ({unit})" if unit else "Value"
        v = plot_tools.ask(self, "Add limit line", [(val, f"{w[2]:.6g}"), ("Label", "")], numbers=(val,),
                           note="A labelled level on the strip with " + ", ".join(c.name for c in chans)
                           + ". It counts how often the traces cross it in view.")
        if v:
            self.plot.add_limit(w[0], v[val], v["Label"])

    def remove_mark(self):
        w = self._where()
        mk = self.plot.near_mark(*w) if w else None
        if mk is None:
            self.statusBar().showMessage("Point at a marker or limit line first.", 5000)
        else:
            self.plot.remove_mark(mk)

    def clear_marks(self):
        self.plot.clear_marks()

    def save_marks(self):
        if not self.path:
            return
        if not (self.plot.markers or self.plot.limits):
            self.statusBar().showMessage("No markers or limits to save.", 5000)
            return
        try:
            p = marks.save_marks(self.path, self.plot.markers, self.plot.limits)
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, f"Couldn't save the markers.\n\n{e}")
            return
        self.statusBar().showMessage(f"Saved {len(self.plot.markers)} markers and {len(self.plot.limits)} "
                                     f"limits to {os.path.basename(p)}", 8000)

    def load_marks(self):
        if not self.path:
            return
        try:
            ms, ls = marks.load_marks(self.path)
        except FileNotFoundError:
            QMessageBox.information(self, APP_NAME, "No saved markers or limits next to this file.")
            return
        except (OSError, ValueError, KeyError, TypeError) as e:
            QMessageBox.warning(self, APP_NAME, f"Couldn't read the saved markers.\n\n{e}")
            return
        self.plot.set_marks(ms, ls)
        self.statusBar().showMessage(f"Loaded {len(ms)} markers and {len(ls)} limits", 6000)

    # data
    def show_table(self):
        w = self._where()
        if not w:
            return
        a, b = self.plot.view_range()
        d = plot_tools.samples_dialog(self.plot.strips[w[0]].chans, a, b, self)
        self._last_dialog = d
        d.show()

    def show_stats(self):
        vis = [c for c in self.channels if c.visible]
        if not vis:
            return
        a, b = self.plot.view_range()
        d = plot_tools.stats_dialog(vis, a, b, self)
        self._last_dialog = d
        d.show()

    def copy_picture(self):
        QGuiApplication.clipboard().setPixmap(self.plot.grab())
        self.statusBar().showMessage("Copied a picture of the plots", 4000)

    def cursor_values_text(self):
        c1, c2 = self.plot.cur
        rows = [f"C1 (s)\t{c1:.9g}", f"C2 (s)\t{c2:.9g}", "",
                "\t".join(["Channel", "Unit", "At C1", "At C2", "C2 minus C1", "Min", "Max", "Mean"])]
        for ch in (c for c in self.channels if c.visible):
            v1, v2 = ch.value_at(c1), ch.value_at(c2)
            lo, hi, mean, _ = ch.stats(c1, c2)
            rows.append("\t".join([ch.name, ch.unit] + [plot_tools.fmt(x) for x in (v1, v2, v2 - v1, lo, hi, mean)]))
        return "\n".join(rows)

    def copy_cursor_values(self):
        QGuiApplication.clipboard().setText(self.cursor_values_text())
        self.statusBar().showMessage("Copied the values at the cursors", 4000)

    # ----- export
    def _range(self):
        if self.plot.cur_on:
            return sorted(self.plot.cur)
        return self.plot.view_range()

    def export_csv(self):
        vis = [c for c in self.channels if c.visible]
        if not vis:
            return
        a, b = self._range()
        what = "between the cursors" if self.plot.cur_on else "in view"
        path, _ = QFileDialog.getSaveFileName(self, f"Export the range {what}", "", "CSV (*.csv)")
        if not path:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            n = export_csv(path, vis, a, b)
        finally:
            QApplication.restoreOverrideCursor()
        self.statusBar().showMessage(f"Wrote {n:,} rows to {os.path.basename(path)}", 6000)

    def export_png(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export picture", "", "PNG (*.png)")
        if path:
            self.plot.grab().save(path)

    def about(self):
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QVBoxLayout
        from .brand import logo_pixmap
        d = QDialog(self)
        d.setWindowTitle(f"About {APP_NAME}")
        lay = QVBoxLayout(d)
        lay.setContentsMargins(24, 24, 24, 16)
        lay.setSpacing(14)
        art = QLabel()
        art.setPixmap(logo_pixmap(360))
        lay.addWidget(art)
        txt = QLabel(f"<b>{APP_NAME}</b> {__version__}<br>A fast viewer for large test data files."
                     "<br>Live streaming is on hold.")
        lay.addWidget(txt)
        bb = QDialogButtonBox(QDialogButtonBox.Ok)
        bb.accepted.connect(d.accept)
        lay.addWidget(bb)
        self._about = d
        d.exec()

    # ----- drag and drop
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if urls:
            self.open_file(urls[0])

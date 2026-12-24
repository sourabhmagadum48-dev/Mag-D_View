"""The DATA | CAD switch. The Data section is the main window as it always was; the CAD section is
built the first time you pick CAD, so its 3D and CAD libraries load only then."""
import os

from PySide6.QtCore import Qt, QSettings
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QWidgetAction
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QStackedWidget, QWidget, QVBoxLayout

from . import theme

DATA, CAD = 0, 1
# Data files always open in the Data section, even where an ending is also used by some CAD tool.
DATA_EXTS = {".csv", ".tdms", ".bin", ".txt", ".dat", ".tsv"}


def is_cad_path(path):
    from ..cad import formats
    if os.path.isdir(path):
        return True
    e = formats.ext_of(path)
    if e in DATA_EXTS:
        return False
    return e in formats.ALL_OPEN_EXTS or e in formats.NOT_SUPPORTED


class Sections:
    def __init__(self, mw):
        self.mw = mw
        self.cad = None
        self.mode = DATA
        self._saved = None
        data = mw.takeCentralWidget()
        self.stack = QStackedWidget()
        self.stack.addWidget(data)
        self.placeholder = QWidget()
        v = QVBoxLayout(self.placeholder)
        self.wait = QLabel("Starting the CAD viewer …"); self.wait.setAlignment(Qt.AlignCenter)
        v.addWidget(self.wait)
        self.stack.addWidget(self.placeholder)
        mw.setCentralWidget(self.stack)
        self._switch_widget()
        self._cad_menu()
        self._wrap()

    # ------------------------------------------------------------ toolbar switch
    def _switch_widget(self):
        from ..cad.ui.common import segmented
        tb = self.mw.toolbar
        acts = tb.actions()
        self.switch = segmented(["Data", "CAD"], self.ask_show, icons=["chart-line", "box"])
        self.switch.setObjectName("sectionSwitch")
        for b in self.switch.buttons:
            b.setMinimumWidth(58)
        self.switch.buttons[0].setToolTip("Data section: test data plots (Ctrl+1)")
        self.switch.buttons[1].setToolTip("CAD section: 3D models, 2D drawings, PCB boards and schematics, view only (Ctrl+2)")
        first = acts[1] if len(acts) > 1 else None
        self.switch_action = tb.insertWidget(first, self.switch) if first else tb.addWidget(self.switch)
        sep = tb.insertSeparator(first) if first else None
        self.data_tb = [a for a in tb.actions() if a not in (acts[0], self.switch_action, sep, getattr(self.mw, "a_hint", None))]
        # the theme switch and help, added below, stay in both sections
        self.a_data = QAction("Data section", self.mw); self.a_data.setShortcut(QKeySequence("Ctrl+1"))
        self.a_cad = QAction("CAD section", self.mw); self.a_cad.setShortcut(QKeySequence("Ctrl+2"))
        self.a_data.triggered.connect(lambda: self.ask_show(DATA)); self.a_cad.triggered.connect(lambda: self.ask_show(CAD))
        self.mw.addAction(self.a_data); self.mw.addAction(self.a_cad)
        # Theme switch (sun, half, moon) and help at the right end of the toolbar, in both sections.
        names = list(theme.THEMES)
        self.theme_switch = segmented(["", "", ""], lambda i: self.mw.set_theme(names[i]),
                                      names.index(theme.NAME) if theme.NAME in names else 2,
                                      icons=["sun", "sun-moon", "moon"])
        self.theme_switch.setObjectName("seg"); self.theme_switch.setProperty("icons", True)
        for b, n in zip(self.theme_switch.buttons, names):
            b.setToolTip(f"{theme.LABELS[n]} look for the whole app (Ctrl+Shift+T steps through Light, Slate and Dark)")
        tb.addSeparator().setVisible(True)
        self.theme_action = tb.addWidget(self.theme_switch)
        from ..cad.ui.common import tool
        self.help_btn = tool("", f"About {self.mw.windowTitle()}", icon="circle-help", cb=self.mw.about)
        self.help_action = tb.addWidget(self.help_btn)

    def _cad_menu(self):
        mb = self.mw.menuBar()
        self.cad_menu = m = mb.addMenu("CAD")
        A = self.mw._act
        self.a_copen = A("Open CAD files…", lambda: self._with_cad(lambda c: c.open_files()), QKeySequence.Open)
        self.a_cfolder = A("Open folder (Gerber set or CAD files)…", lambda: self._with_cad(lambda c: c.open_folder()), "Ctrl+Shift+O")
        self.a_cmodels = A("3D model folders for boards…", lambda: self._with_cad(lambda c: c.model_folders()))
        self.a_cclose = A("Close tab", lambda: self._with_cad(lambda c: c.close_tab()), "Ctrl+W")
        self.a_cclear = A("Clear recent list", lambda: self._with_cad(lambda c: c.clear_recent()))
        self.a_cback = A("Back to Data", lambda: self.ask_show(DATA))
        for a in (self.a_copen, self.a_cfolder, None, self.a_cmodels, None, self.a_cclose, self.a_cclear, None, self.a_cback):
            m.addSeparator() if a is None else m.addAction(a)
        self.cad_actions = [self.a_copen, self.a_cfolder, self.a_cmodels, self.a_cclose, self.a_cclear, self.a_cback]
        # The Data menus' last entry, Help, stays last.
        help_menu = [x for x in mb.actions() if x.text() == "Help"]
        if help_menu:
            mb.insertMenu(help_menu[0], m)
        m.menuAction().setVisible(False)
        for a in self.cad_actions:
            a.setEnabled(False)

    def _with_cad(self, fn):
        self.show(CAD)
        if self.cad is not None:
            fn(self.cad)

    # ------------------------------------------------------------ hooks into the main window
    def _wrap(self):
        mw = self.mw
        set_theme = mw.set_theme

        def themed(name):
            set_theme(name)
            names = list(theme.THEMES)
            if theme.NAME in names:
                self.theme_switch.buttons[names.index(theme.NAME)].setChecked(True)
            from ..cad.ui.common import retint_icons
            retint_icons()
            if self.cad is not None:
                self.cad.refresh_theme()
        mw.set_theme = themed

        open_file = mw.open_file

        def opener(path=None, ask=True):
            if path and is_cad_path(path):
                self.open_cad(path)
            else:
                if self.mode != DATA:
                    self.show(DATA)
                open_file(path, ask)
        mw.open_file = opener

        drop = mw.dropEvent

        def dropped(e):
            urls = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
            if urls and (self.mode == CAD or all(is_cad_path(u) for u in urls)):
                self.show(CAD)
                if self.cad is not None:
                    self.cad._open_many(urls)
                e.acceptProposedAction()
            else:
                drop(e)
        mw.dropEvent = dropped

    def open_cad(self, path):
        self.show(CAD)
        if self.cad is not None:
            self.cad.open_path(path)

    # ------------------------------------------------------------ switching
    def ask_show(self, which):
        """Switch when the person asks (button, Ctrl+1/2, menu): confirm first."""
        if which == self.mode:
            self.switch.buttons[which].setChecked(True)
            return
        st = QSettings()
        if st.value("ui/confirm_section_switch", True, type=bool):
            from PySide6.QtWidgets import QMessageBox, QCheckBox
            name = "CAD" if which == CAD else "Data"
            other = "Data" if which == CAD else "CAD"
            box = QMessageBox(self.mw)
            box.setWindowTitle("Switch section")
            box.setIcon(QMessageBox.Question)
            box.setText(f"Switch to the {name} section?")
            box.setInformativeText(f"Your open {other} files stay open. You can come back any time.")
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.Cancel)
            box.setDefaultButton(QMessageBox.Yes)
            box.button(QMessageBox.Yes).setText(f"Switch to {name}")
            cb = QCheckBox("Don't ask again", box); box.setCheckBox(cb)
            ok = box.exec() == QMessageBox.Yes
            skip = cb.isChecked()
            from shiboken6 import delete as _delete
            _delete(box)
            if ok and skip:
                st.setValue("ui/confirm_section_switch", False)
            if not ok:
                self.switch.buttons[self.mode].setChecked(True)
                return
        self.show(which)

    def show(self, which):
        mw = self.mw
        if which == self.mode:
            self.switch.buttons[which].setChecked(True)
            return
        if which == CAD and self.cad is None:
            self.stack.setCurrentIndex(CAD)
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QApplication.processEvents()
            try:
                from ..cad import create_section
                self.cad = create_section(mw)
            except Exception as e:
                QApplication.restoreOverrideCursor()
                import traceback; traceback.print_exc()
                self.wait.setText(f"The CAD viewer couldn't start on this computer:\n{e}\n\n"
                                  "The Data section works as before. Install the CAD parts with "
                                  "pip install -r requirements.txt")
                self.mode = CAD
                self._enter_cad()
                return
            QApplication.restoreOverrideCursor()
            self.stack.addWidget(self.cad)
        self.mode = which
        self.switch.buttons[which].setChecked(True)
        if which == CAD:
            self.stack.setCurrentWidget(self.cad if self.cad is not None else self.placeholder)
            self._enter_cad()
        else:
            self.stack.setCurrentIndex(DATA)
            self._leave_cad()
        self._hint_text()

    def _hint_text(self):
        h = getattr(self.mw, "_hint_w", None)
        if h is None:
            return
        if self.mode == CAD:
            h.setText("Drag orbit · Right-drag pan · Wheel zoom · Double-click a part to frame it")
        else:
            h.setText("Drag zoom · Shift+drag pan · Ctrl+wheel Y · Right-click menu")
        self.mw._fit_toolbar()

    def _data_menus(self):
        keep = {"View", "Help", "CAD"}
        return [a for a in self.mw.menuBar().actions() if a.text().replace("&", "") not in keep]

    def _enter_cad(self):
        mw = self.mw
        if self._saved is not None:
            return
        own = set(self.cad_actions) | {self.a_data, self.a_cad, mw.a_exit, mw.a_about, mw.a_theme, *mw.a_themes.values()}
        # Only real commands: a toolbar's widget actions (logo, the DATA | CAD switch itself, hints) stay enabled,
        # or the switch would be disabled and DATA could not be clicked.
        acts = [a for a in mw.findChildren(QAction) if a not in own and a.menu() is None and a.isEnabled()
                and not isinstance(a, QWidgetAction)]
        menus = self._data_menus()
        self._saved = dict(acts=acts, menus=[m for m in menus if m.isVisible()], tb=[a for a in self.data_tb if a.isVisible()],
                           status=mw.statusBar().isVisible(), script=mw.script.isVisible())
        for a in acts:
            a.setEnabled(False)
        for m in menus:
            m.setVisible(False)
        for a in self.data_tb:
            a.setVisible(False)
        mw.statusBar().setVisible(False)
        mw.script.hide()
        # View menu: only the theme entries make sense in CAD
        self._view_hidden = []
        for m in mw.menuBar().actions():
            if m.text().replace("&", "") == "View" and m.menu():
                for a in m.menu().actions():
                    if a.isVisible() and not (a.menu() and a.text().replace("&", "") == "Theme"):
                        a.setVisible(False); self._view_hidden.append(a)
        self.cad_menu.menuAction().setVisible(True)
        for a in self.cad_actions:
            a.setEnabled(True)
        self._title = mw.windowTitle()
        from .. import APP_NAME
        mw.setWindowTitle(f"{APP_NAME} · CAD")

    def _leave_cad(self):
        mw = self.mw
        s = self._saved
        if s is None:
            return
        for a in s["acts"]:
            try:
                a.setEnabled(True)
            except RuntimeError:          # a menu's action deleted while in CAD
                pass
        for m in s["menus"]:
            m.setVisible(True)
        for a in s["tb"]:
            a.setVisible(True)
        for a in self._view_hidden:
            a.setVisible(True)
        mw.statusBar().setVisible(s["status"])
        if s["script"]:
            mw.script.show()
        self.cad_menu.menuAction().setVisible(False)
        for a in self.cad_actions:
            a.setEnabled(False)
        self._saved = None
        mw.setWindowTitle(getattr(self, "_title", mw.windowTitle()))


def install(mw):
    mw.sections = Sections(mw)
    return mw.sections

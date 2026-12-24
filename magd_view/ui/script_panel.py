"""The script panel: a Python editor docked under the plots, Run / Stop, Output, and the trust prompt.

The script runs on a background thread (calc/script.py). New channels and plots are handed to the
main window only when it finishes without an error.
"""
import glob
import os
import re
import threading

from PySide6.QtCore import QObject, QSettings, QStandardPaths, Qt, QThread, Signal
from PySide6.QtGui import (QColor, QFont, QKeySequence, QShortcut, QSyntaxHighlighter, QTextCharFormat,
                           QTextCursor, QTextFormat)
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDockWidget, QFileDialog, QHBoxLayout,
                               QLabel, QMessageBox, QPlainTextEdit, QPushButton, QSplitter,
                               QTextEdit, QVBoxLayout, QWidget)

from ..calc import script as S
from . import theme

MONO = "'JetBrains Mono',Consolas,'DejaVu Sans Mono',monospace"
EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "calc", "examples")
NEW_TEXT = ("# Mag-D View script. ch[\"name\"] gives a channel (.t .y .dt .unit), C1 and C2 are the cursors.\n"
            "# add_channel(name, values, like=channel) adds a channel; figure(\"title\") opens a plot.\n\n")
DATA_RANGES = [("Whole record", "all"), ("Time in view", "view"), ("C1 to C2", "cursors")]


def scripts_folder():
    docs = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or os.path.expanduser("~")
    return os.path.join(docs, "Mag-D View", "scripts")


SETTINGS = ("Mag-D", "Mag-D View")     # tests use their own place


def _settings():
    return QSettings(*SETTINGS)


def trusted_hashes():
    v = _settings().value("scripts/trusted", [])
    if isinstance(v, str):
        v = [v]
    return set(v or [])


def trust(code):
    s = trusted_hashes()
    s.add(S.code_hash(code))
    _settings().setValue("scripts/trusted", sorted(s))


def example_hashes():
    out = set()
    for p in glob.glob(os.path.join(EXAMPLES, "*.py")):
        with open(p, encoding="utf-8") as fh:
            out.add(S.code_hash(fh.read()))
    return out


def needs_asking(code, origin):
    """True when the script came from a file that hasn't been trusted on this PC."""
    if origin != "file":
        return False
    h = S.code_hash(code)
    return h not in trusted_hashes() and h not in example_hashes()


class PyHighlighter(QSyntaxHighlighter):
    KW = (r"\b(import|from|def|class|return|for|in|if|else|elif|while|and|or|not|None|True|False|"
          r"with|as|try|except|finally|raise|lambda|pass|break|continue|global|yield|is|del|assert)\b")
    API = r"\b(np|ch|C1|C2|VIEW|align|add_channel|figure|print)\b"

    def __init__(self, doc):
        super().__init__(doc)
        self.restyle(False)

    def restyle(self, redo=True):
        """Colours of the current look (theme.CODE); redo=True colours the text again."""
        def fmt(color, italic=False):
            f = QTextCharFormat()
            f.setForeground(QColor(color))
            f.setFontItalic(italic)
            return f
        c = theme.CODE
        self.rules = [(re.compile(self.KW), fmt(c["keyword"])),
                      (re.compile(self.API), fmt(c["api"])),
                      (re.compile(r"\b\d+(\.\d+)?([eE][-+]?\d+)?\b"), fmt(c["number"])),
                      (re.compile(r"[rbf]?(\"[^\"]*\"|'[^']*')"), fmt(c["string"])),
                      (re.compile(r"#.*$"), fmt(c["comment"], True))]
        if redo:
            self.rehighlight()

    def highlightBlock(self, text):
        for rx, f in self.rules:
            for m in rx.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), f)


class Editor(QPlainTextEdit):
    def __init__(self):
        super().__init__()
        f = QFont("JetBrains Mono")
        f.setStyleHint(QFont.Monospace)
        f.setPointSizeF(10)
        self.setFont(f)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.hl = PyHighlighter(self.document())

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Tab:
            self.insertPlainText("    ")
            return
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):   # keep the indent of the line above
            line = self.textCursor().block().text()
            indent = re.match(r"\s*", line).group(0)
            if line.rstrip().endswith(":"):
                indent += "    "
            super().keyPressEvent(e)
            self.insertPlainText(indent)
            return
        super().keyPressEvent(e)

    def mark_line(self, line):
        if not line:
            self.setExtraSelections([])
            return
        block = self.document().findBlockByNumber(line - 1)
        sel = QTextEdit.ExtraSelection()
        c = QColor(theme.FLAME)
        c.setAlpha(70)
        sel.format.setBackground(c)
        sel.format.setProperty(QTextFormat.FullWidthSelection, True)
        sel.cursor = self.textCursor()
        sel.cursor.setPosition(block.position())
        self.setExtraSelections([sel])
        cur = self.textCursor()
        cur.setPosition(block.position())
        self.setTextCursor(cur)
        self.centerCursor()


class TrustDialog(QDialog):
    """Asked before a script from a file that isn't trusted on this PC. self.choice: 'once' or 'trust'."""

    def __init__(self, name, where, parent=None):
        super().__init__(parent)
        self.choice = None
        self.setWindowTitle("Run this script?")
        v = QVBoxLayout(self)
        h = QLabel("[ RUN THIS SCRIPT? ]")
        h.setObjectName("hud")
        v.addWidget(h)
        nm = QLabel(f"{name}   from  {where}   (not trusted on this PC yet)")
        nm.setStyleSheet(f"font-family:{MONO};")
        nm.setWordWrap(True)
        v.addWidget(nm)
        warn = QLabel("A script is a Python program. It can do anything a program on this PC can do: read, "
                      "change or delete your files, and use the network. Run it only if you trust whoever "
                      "wrote it.\n\nFormula channels are different: they can only do arithmetic on channels.")
        warn.setWordWrap(True)
        warn.setStyleSheet(f"color:{theme.LIMIT};")
        v.addWidget(warn)
        self.show_first = QCheckBox("Show me the script first")
        v.addWidget(self.show_first)
        row = QHBoxLayout()
        row.addStretch(1)
        b_cancel = QPushButton("Cancel")
        b_once = QPushButton("Run once")
        b_trust = QPushButton("Trust this file and run")
        for b in (b_cancel, b_once, b_trust):
            row.addWidget(b)
        b_cancel.setDefault(True)
        v.addLayout(row)
        b_cancel.clicked.connect(self.reject)
        b_once.clicked.connect(lambda: self._pick("once"))
        b_trust.clicked.connect(lambda: self._pick("trust"))
        self.resize(600, 260)

    def _pick(self, c):
        self.choice = "show" if self.show_first.isChecked() else c
        self.accept()


class RunWorker(QObject):
    text = Signal(str)
    done = Signal(object)

    def __init__(self, code, chans, cursors, view, data_range, name):
        super().__init__()
        self.args = (code, chans, cursors, view, data_range, name)
        self.ident = None

    def run(self):
        self.ident = threading.get_ident()
        code, chans, cursors, view, data_range, name = self.args
        res = S.run(code, chans, cursors, view, data_range, name, out=self.text.emit)
        self.ident = None
        self.done.emit(res)


class ScriptPanel(QDockWidget):
    """host must give: script_inputs() -> (channels, (C1, C2), (view start, end))
    and apply_script_result(result, script_name)."""
    finished = Signal(object)

    def __init__(self, host):
        super().__init__("Script", host)
        self.setObjectName("script_panel")
        self.host = host
        self.path = None          # file the editor text came from or was saved to
        self.origin = "typed"     # "typed" (written here) or "file" (opened from a file)
        self._thread = None
        self._worker = None
        self._dirty = False
        body = QWidget()
        v = QVBoxLayout(body)
        v.setContentsMargins(6, 4, 6, 6)
        bar = QHBoxLayout()
        head = QLabel("[ SCRIPT ]")
        head.setObjectName("hud")
        bar.addWidget(head)
        self.b_run = QPushButton("▶ Run  F5")
        self.b_stop = QPushButton("■ Stop")
        self.b_stop.setEnabled(False)
        b_new, b_open, b_save = QPushButton("New"), QPushButton("Open…"), QPushButton("Save")
        b_saveas = QPushButton("Save as…")
        for b in (self.b_run, self.b_stop, b_new, b_open, b_save, b_saveas):
            bar.addWidget(b)
        bar.addSpacing(10)
        bar.addWidget(QLabel("Script"))
        self.pick = QComboBox()
        self.pick.setMinimumWidth(200)
        bar.addWidget(self.pick)
        bar.addWidget(QLabel("Data"))
        self.range = QComboBox()
        for text, key in DATA_RANGES:
            self.range.addItem(text, key)
        self.range.setToolTip("The part of each channel the script gets as ch[...]")
        bar.addWidget(self.range)
        bar.addStretch(1)
        api = QLabel('ch["name"]  C1 C2 VIEW  align()  add_channel()  figure()  print()')
        api.setObjectName("muted")
        api.setToolTip(S.__doc__)
        bar.addWidget(api)
        v.addLayout(bar)
        split = QSplitter(Qt.Horizontal)
        self.editor = Editor()
        self.editor.setPlainText(NEW_TEXT)
        out_box = QWidget()
        ov = QVBoxLayout(out_box)
        ov.setContentsMargins(0, 0, 0, 0)
        oh = QLabel("OUTPUT")
        oh.setObjectName("hud")
        ov.addWidget(oh)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(self.editor.font())
        ov.addWidget(self.output)
        split.addWidget(self.editor)
        split.addWidget(out_box)
        split.setSizes([900, 420])
        v.addWidget(split, 1)
        self.setWidget(body)
        self.b_run.clicked.connect(self.run_script)
        self.b_stop.clicked.connect(self.stop)
        b_new.clicked.connect(self.new_script)
        b_open.clicked.connect(lambda: self.open_script())
        b_save.clicked.connect(lambda: self.save_script(False))
        b_saveas.clicked.connect(lambda: self.save_script(True))
        self.pick.activated.connect(self._picked)
        self.editor.textChanged.connect(self._edited)
        QShortcut(QKeySequence("Ctrl+S"), self.editor, activated=lambda: self.save_script(False))
        self.refresh_list()

    # ----- the list of scripts
    def refresh_list(self):
        self.pick.blockSignals(True)
        self.pick.clear()
        self.pick.addItem("(this script)", None)
        for p in sorted(glob.glob(os.path.join(scripts_folder(), "*.py"))):
            self.pick.addItem(os.path.basename(p), p)
        for p in sorted(glob.glob(os.path.join(EXAMPLES, "*.py"))):
            self.pick.addItem(f"example: {os.path.basename(p)}", p)
        self.pick.addItem("Open scripts folder…", "<folder>")
        self.pick.setCurrentIndex(0)
        self.pick.blockSignals(False)

    def _picked(self, i):
        data = self.pick.itemData(i)
        if data == "<folder>":
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            os.makedirs(scripts_folder(), exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(scripts_folder()))
        elif data:
            self.open_script(data)
        self.pick.setCurrentIndex(0)

    # ----- files
    def name(self):
        return os.path.basename(self.path) if self.path else "untitled script"

    def _title(self):
        self.setWindowTitle(f"Script · {self.name()}{' *' if self._dirty else ''}")

    def _edited(self):
        self._dirty = True
        self.editor.mark_line(0) if self.editor.extraSelections() else None
        self._title()

    def _ok_to_drop(self):
        if not self._dirty or self.editor.toPlainText().strip() in ("", NEW_TEXT.strip()):
            return True
        r = QMessageBox.question(self, "Script", f"Drop the changes to {self.name()}?",
                                 QMessageBox.Discard | QMessageBox.Cancel)
        return r == QMessageBox.Discard

    def new_script(self):
        if not self._ok_to_drop():
            return
        self.path, self.origin = None, "typed"
        self.editor.setPlainText(NEW_TEXT)
        self._dirty = False
        self._title()

    def open_script(self, path=None):
        if not self._ok_to_drop():
            return False
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, "Open script", scripts_folder()
                                                  if os.path.isdir(scripts_folder()) else "",
                                                  "Python (*.py);;All files (*)")
            if not path:
                return False
        try:
            with open(path, encoding="utf-8") as fh:
                code = fh.read()
        except (OSError, UnicodeDecodeError) as e:
            QMessageBox.warning(self, "Script", f"Couldn't open {os.path.basename(path)}.\n\n{e}")
            return False
        self.editor.setPlainText(code)
        self.path, self.origin = path, "file"
        self._dirty = False
        self._title()
        return True

    def save_script(self, ask):
        path = self.path
        if ask or not path or os.path.dirname(os.path.abspath(path)) == EXAMPLES:
            os.makedirs(scripts_folder(), exist_ok=True)
            start = os.path.join(scripts_folder(), os.path.basename(path) if path else "my_script.py")
            path, _ = QFileDialog.getSaveFileName(self, "Save script", start, "Python (*.py)")
            if not path:
                return False
            if not path.endswith(".py"):
                path += ".py"
        code = self.editor.toPlainText()
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(code)
        except OSError as e:
            QMessageBox.warning(self, "Script", f"Couldn't save the script.\n\n{e}")
            return False
        if not needs_asking(code, self.origin):
            trust(code)          # your own script stays trusted after saving
        self.path = path
        self._dirty = False
        self._title()
        self.refresh_list()
        return True

    # ----- running
    def running(self):
        return self._thread is not None

    def run_script(self, ask=True):
        if self.running():
            return False
        code = self.editor.toPlainText()
        if ask and needs_asking(code, self.origin):
            where = os.path.dirname(os.path.abspath(self.path)) if self.path else "a file"
            d = TrustDialog(self.name(), where, self)
            if d.exec() != QDialog.Accepted or d.choice is None:
                self.say(f"Not run: {self.name()} isn't trusted on this PC.\n")
                return False
            if d.choice == "show":
                self.editor.setFocus()
                self.say("Read the script, then press Run again.\n")
                return False
            if d.choice == "trust":
                trust(code)
        chans, cursors, view = self.host.script_inputs()
        if not chans:
            self.say("Open a file first: the script works on its channels.\n")
            return False
        self.editor.mark_line(0)
        from datetime import datetime
        self.say(f">>> {self.name()}   {datetime.now():%H:%M:%S}\n")
        self.b_run.setEnabled(False)
        self.b_stop.setEnabled(True)
        th = QThread(self)
        wk = RunWorker(code, chans, cursors, view, self.range.currentData(), self.name())
        wk.moveToThread(th)
        th.started.connect(wk.run)
        wk.text.connect(self.say)
        wk.done.connect(self._done)
        self._thread, self._worker = th, wk
        th.start()
        return True

    def stop(self):
        if self._worker is not None and self._worker.ident:
            S.interrupt(self._worker.ident)
            self.say("Stopping…\n")

    def wait(self, ms=30000):
        """Wait for a running script (tests)."""
        import time
        from PySide6.QtWidgets import QApplication
        end = time.time() + ms / 1000
        while self.running() and time.time() < end:
            QApplication.processEvents()
            time.sleep(0.005)

    def _done(self, res):
        th = self._thread
        self._thread, self._worker = None, None
        th.quit()
        th.wait()
        self.b_run.setEnabled(True)
        self.b_stop.setEnabled(False)
        if res.error:
            self.say(res.error + "\n")
            self.editor.mark_line(res.error_line)
            if not res.stopped:
                self.say("Nothing was added: fix the line and run again.\n")
        else:
            try:
                notes = self.host.apply_script_result(res, self.name())
            except Exception as e:     # e.g. a channel the app couldn't place
                notes = [f"Couldn't add the results: {e}"]
            for n in notes:
                self.say(n + "\n")
            self.say(f"Done in {res.seconds:.2f} s\n")
        self.finished.emit(res)

    def apply_theme(self):
        """Colour the code in the current look (the rest follows the app's style sheet)."""
        self.editor.hl.restyle()
        sel = self.editor.extraSelections()
        if sel:
            self.editor.mark_line(self.editor.document().findBlock(sel[0].cursor.position()).blockNumber() + 1)

    def say(self, text):
        self.output.moveCursor(QTextCursor.End)
        self.output.insertPlainText(text)
        self.output.ensureCursorVisible()

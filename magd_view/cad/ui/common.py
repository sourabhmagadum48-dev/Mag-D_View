"""Small shared pieces for the CAD screens: theme colours, a background loader, and button rows."""
import os, traceback
from PySide6.QtCore import QObject, QThread, Signal, Qt
from PySide6.QtWidgets import QToolButton, QHBoxLayout, QWidget, QLabel, QFrame, QButtonGroup

from ...ui import theme


def studio_colours(backdrop=None):
    """Viewport background (bottom, top) and floor colour. The default is a light photo studio in every
    theme (like a product shot); backdrop "theme" follows the Mag-D theme instead."""
    if backdrop is None:
        from PySide6.QtCore import QSettings
        backdrop = QSettings().value("cad/backdrop", "light") or "light"
    if backdrop == "light":
        return "#dededb", "#f6f6f4", "#ffffff"
    name = getattr(theme, "NAME", "dark")
    if name == "light":
        return "#dcdfe3", "#f6f7f9", "#e4e6ea"
    if name == "medium":
        return "#8d9197", "#b9bdc2", "#a2a6ab"
    return "#16171a", "#2d2f33", "#1d1f22"


class Worker(QObject):
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, *a, **k):
        super().__init__(); self.fn, self.a, self.k = fn, a, k

    def run(self):
        try:
            self.done.emit(self.fn(*self.a, **self.k))
        except Exception as e:
            traceback.print_exc()
            self.failed.emit(str(e) or type(e).__name__)


class _Relay(QObject):
    """Lives on the screen thread, so results come back there (a plain lambda would run on the worker)."""
    def __init__(self, on_done, on_fail, parent):
        super().__init__(parent); self.on_done, self.on_fail = on_done, on_fail

    def done(self, r):
        self.on_done(r); self.deleteLater()

    def failed(self, m):
        self.on_fail(m); self.deleteLater()


def run_in_thread(owner, fn, on_done, on_fail, *a, **k):
    """Run fn(*a, **k) off the screen thread; call on_done(result) or on_fail(message) back on it."""
    th = QThread(owner); w = Worker(fn, *a, **k); w.moveToThread(th)
    relay = _Relay(on_done, on_fail, owner)
    th.started.connect(w.run)
    w.done.connect(relay.done, Qt.QueuedConnection); w.failed.connect(relay.failed, Qt.QueuedConnection)
    w.done.connect(th.quit); w.failed.connect(th.quit)
    th.finished.connect(w.deleteLater); th.finished.connect(th.deleteLater)
    owner._jobs = [j for j in getattr(owner, "_jobs", []) if _alive(j[0])] + [(th, w, relay)]
    th.start()
    return th


def _alive(o):
    try:
        import shiboken6
        return shiboken6.isValid(o) and o.isRunning()
    except Exception:
        return False


# 0.7: buttons get an icon; the ones whose meaning the icon carries show the icon alone (the words stay
# in the tooltip), and long labels are shortened so they never show cut off.
ICON_FOR = {"FIT": "scan", "+": "plus", "−": "minus", "PICTURE": "camera", "FULL SCREEN": "fullscreen",
            "RESET": "rotate-ccw", "MEASURE": "ruler", "ADD FILE": "file-plus", "OPEN FILES": "folder-open",
            "FOLDER": "folder", "CLOSE FILE": "x", "CLOSE ALL": "x", "CLEAR LIST": "rotate-ccw",
            "STUDIO": "sparkles", "FLOOR": "square", "WHITE PAPER": "file", "FIT PAGE": "scan", "FIT WIDTH": "maximize-2"}
ICON_ONLY = {"FIT", "+", "−", "PICTURE", "FULL SCREEN", "RESET"}
SHORT = {"OPEN FILES": "OPEN", "CLOSE FILE": "CLOSE", "CLEAR LIST": "CLEAR"}


def tool(text, tip="", checkable=False, checked=False, cb=None, icon=None):
    """A button: outlined, text in the caption font (0.7). With `icon` (a Lucide name) the icon shows
    beside the text, or alone when text is empty."""
    if icon is None and text in ICON_FOR:
        icon = ICON_FOR[text]
        tip = tip or text.capitalize()
        text = "" if text in ICON_ONLY else SHORT.get(text, text)
    b = QToolButton(); b.setText(text); b.setToolTip(tip or text); b.setCheckable(checkable); b.setChecked(checked)
    b.setFocusPolicy(Qt.NoFocus)
    if text:
        b.setObjectName("text")
    if icon:
        set_icon(b, icon)
        b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if text else Qt.ToolButtonIconOnly)
    if cb:
        (b.toggled if checkable else b.clicked).connect(cb)
    return b


def button_row(*widgets, stretch=True):
    w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(6, 4, 6, 4); h.setSpacing(4)
    for x in widgets:
        if x is None:
            sep = QFrame(); sep.setFrameShape(QFrame.VLine); sep.setFixedWidth(9); sep.setStyleSheet(f"color:{theme.LINE}; background:transparent;")
            h.addWidget(sep)
        elif x == "stretch":
            h.addStretch(1)
        else:
            h.addWidget(x)
    if stretch:
        h.addStretch(1)
    return w


_iconed = []    # buttons with a Lucide icon, re-tinted when the look changes


def set_icon(b, name):
    from ...ui import icons
    b._icon_name = name
    b.setIcon(icons.icon(name))
    b.setIconSize(__import__("PySide6.QtCore", fromlist=["QSize"]).QSize(16, 16))
    _iconed.append(b)


def retint_icons():
    """Called when the look changes: every button made with an icon gets it in the new colours."""
    import shiboken6
    from ...ui import icons
    alive = []
    for b in _iconed:
        if shiboken6.isValid(b):
            b.setIcon(icons.icon(b._icon_name))
            alive.append(b)
    _iconed[:] = alive


def segmented(names, on_pick, current=0, icons=None):
    """Mutually exclusive buttons, e.g. 2D | 3D | Schematic. `icons`: Lucide names, one per button."""
    w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(2, 2, 2, 2); h.setSpacing(2)
    w.setObjectName("seg"); w.setAttribute(Qt.WA_StyledBackground, True)
    if icons and not any(names):
        w.setProperty("icons", True)
    grp = QButtonGroup(w); grp.setExclusive(True)
    btns = []
    for i, n in enumerate(names):
        b = tool(n, checkable=True, checked=(i == current), icon=icons[i] if icons else None)
        b.setObjectName("")
        grp.addButton(b, i); h.addWidget(b); btns.append(b)
    grp.idClicked.connect(on_pick)
    w.buttons = btns; w.group = grp
    return w


def section_label(text):
    l = QLabel(text.upper()); l.setObjectName("hud"); return l


def info_html(title, props, foot=""):
    rows = "".join(f"<tr><td style='color:{theme.MUTE};padding-right:10px'>{_e(k)}</td><td>{_e(v)}</td></tr>"
                   for k, v in props.items() if v not in (None, ""))
    f = f"<div style='color:{theme.MUTE};font-size:8pt;margin-top:4px'>{_e(foot)}</div>" if foot else ""
    return f"<div style='font-weight:bold;margin-bottom:4px'>{_e(title)}</div><table>{rows}</table>{f}"


def _e(s):
    import html
    return html.escape(str(s))


def short(path, n=34):
    b = os.path.basename(path.rstrip("/\\")) or path
    return b if len(b) <= n else b[: n - 1] + "…"

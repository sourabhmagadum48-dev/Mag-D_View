"""Mag-D View looks (light, medium, dark graphite), applied to the whole app. The colours are in
palettes.py; brand art is in brand.py."""
import sys

from PySide6.QtGui import QColor, QPalette

# The looks live in palettes.py (one place for the whole app, CAD section included).
from .palettes import DEFAULT, LABELS, PALETTES, SYNTAX, THEMES, TRACES, next_theme  # noqa: F401

NAME = "dark"
TRACE_COLORS = list(TRACES["dark"])


BG = PANEL = PANEL2 = ALT = LINE = BTN = BTN_EDGE = TEXT = MUTE = DISABLED = ""
ACC = ACC_SOFT = FLAME = MARK = LIMIT = NAVY = SKY = QSS = ""
OK = BAD = ""
DARK_FRAME = True
CODE = dict(SYNTAX["dark"])


def set_palette(name):
    """Make `name` the current look: sets the colour names above and QSS."""
    global NAME, NAVY, SKY, QSS, OK, BAD, DARK_FRAME
    global BG, PANEL, PANEL2, ALT, LINE, BTN, BTN_EDGE, TEXT, MUTE, DISABLED, ACC, ACC_SOFT, FLAME, MARK, LIMIT
    name = name if name in PALETTES else DEFAULT
    NAME = name
    p = PALETTES[name]
    BG, PANEL, PANEL2, ALT, LINE = p["BG"], p["PANEL"], p["PANEL2"], p["ALT"], p["LINE"]
    BTN, BTN_EDGE, TEXT, MUTE, DISABLED = p["BTN"], p["BTN_EDGE"], p["TEXT"], p["MUTE"], p["DISABLED"]
    ACC, ACC_SOFT, FLAME, MARK, LIMIT = p["ACC"], p["ACC_SOFT"], p["FLAME"], p["MARK"], p["LIMIT"]
    NAVY = BG
    SKY = ACC
    OK, BAD, DARK_FRAME = p["OK"], p["BAD"], p["DARK_FRAME"]
    TRACE_COLORS[:] = TRACES[name]
    CODE.clear()
    CODE.update(SYNTAX[name])
    QSS = _qss()


def default_trace_color(color):
    """True when `color` is one of the stock trace colours of any look."""
    c = (color or "").lower()
    return any(c == x.lower() for t in TRACES.values() for x in t)


def trace_index(color):
    c = (color or "").lower()
    for t in TRACES.values():
        for k, x in enumerate(t):
            if c == x.lower():
                return k
    return None


def _qss():
    return f"""
QWidget {{ background:{PANEL}; color:{TEXT}; font-size:10pt; }}
QMainWindow::separator, QSplitter::handle {{ background:{LINE}; width:1px; height:1px; }}
QMenuBar {{ background:{BG}; border-bottom:1px solid {LINE}; }}
QMenuBar::item:selected, QMenu::item:selected {{ background:{ACC}; color:{BG}; }}
QMenu {{ background:{PANEL2}; border:1px solid {LINE}; }}
QMenu::item:disabled {{ color:{DISABLED}; }}
QToolBar {{ background:{BG}; border-bottom:1px solid {LINE}; spacing:6px; padding:4px; }}
QToolButton {{ background:{BTN}; border:1px solid {BTN_EDGE}; border-radius:2px; padding:4px 10px; font-family:Consolas,"DejaVu Sans Mono",monospace; }}
QToolButton:hover {{ border-color:{ACC}; color:{ACC_SOFT}; }}
QToolButton:checked {{ border-color:{ACC}; color:{ACC}; }}
QPushButton {{ background:{BTN}; border:1px solid {BTN_EDGE}; border-radius:2px; padding:5px 14px; }}
QPushButton:hover {{ border-color:{ACC}; }}
QPushButton:default {{ background:{ACC}; border-color:{ACC}; color:{BG}; font-weight:bold; }}
QPushButton:disabled {{ color:{DISABLED}; background:{PANEL}; }}
QLineEdit, QDoubleSpinBox {{ background:{BG}; border:1px solid {BTN_EDGE}; border-radius:2px; padding:4px 6px; }}
QLineEdit:focus {{ border-color:{ACC}; }}
QTreeWidget, QTableWidget {{ background:{BG}; alternate-background-color:{ALT}; border:none; gridline-color:{LINE}; }}
QHeaderView::section {{ background:{PANEL2}; color:{ACC}; border:none; border-bottom:1px solid {LINE}; padding:4px 6px;
  font-family:Consolas,"DejaVu Sans Mono",monospace; }}
QStatusBar {{ background:{BG}; color:{MUTE}; border-top:1px solid {LINE}; }}
QStatusBar QLabel {{ background:{BG}; color:{MUTE}; padding:0 8px; font-family:Consolas,"DejaVu Sans Mono",monospace; }}
QProgressBar {{ background:{LINE}; border:none; border-radius:1px; height:8px; text-align:center; }}
QProgressBar::chunk {{ background:{ACC}; }}
QLabel#muted {{ color:{MUTE}; }}
QLabel#hud {{ color:{ACC}; font-family:Consolas,"DejaVu Sans Mono",monospace; font-weight:bold; letter-spacing:2px; }}
QLabel#facts {{ background:{BG}; border:1px solid {LINE}; border-radius:2px; padding:6px 10px; }}
QCheckBox::indicator, QTreeWidget::indicator, QTableWidget::indicator {{ width:14px; height:14px; }}
"""


set_palette("dark")


def app_icon():
    from .brand import app_icon as _icon
    return _icon()


def saved_theme():
    from PySide6.QtCore import QSettings
    v = QSettings("Mag-D", "Mag-D View").value("theme", DEFAULT)
    return v if v in PALETTES else DEFAULT


def save_theme(name):
    from PySide6.QtCore import QSettings
    QSettings("Mag-D", "Mag-D View").setValue("theme", name)


def apply(app, name=None):
    """Style the whole app in look `name` (default: the current one)."""
    import pyqtgraph as pg
    set_palette(name or NAME)
    app.setStyle("Fusion")
    pal = QPalette()
    for role, col in ((QPalette.Window, PANEL), (QPalette.WindowText, TEXT), (QPalette.Base, BG),
                      (QPalette.AlternateBase, PANEL2), (QPalette.Text, TEXT), (QPalette.Button, BTN),
                      (QPalette.ButtonText, TEXT), (QPalette.Highlight, ACC),
                      (QPalette.HighlightedText, BG), (QPalette.ToolTipBase, PANEL2),
                      (QPalette.ToolTipText, TEXT)):
        pal.setColor(role, QColor(col))
    app.setPalette(pal)
    app.setStyleSheet(QSS)
    app.setWindowIcon(app_icon())
    pg.setConfigOptions(background=BG, foreground=MUTE, antialias=False)


def dark_title_bar(widget):
    """Windows 10/11: title bar that matches the look (dark frame for dark and medium); Windows 11:
    caption colour."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        hwnd = int(widget.winId())
        dwm = ctypes.windll.dwmapi
        on = ctypes.c_int(1 if DARK_FRAME else 0)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(on), ctypes.sizeof(on))
        r, g, b = (int(BG[i:i + 2], 16) for i in (1, 3, 5))
        colref = ctypes.c_int((b << 16) | (g << 8) | r)  # 0x00BBGGRR
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(colref), ctypes.sizeof(colref))
    except Exception:
        pass

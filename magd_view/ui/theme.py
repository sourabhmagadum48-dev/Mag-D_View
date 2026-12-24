"""Mag-D View looks (0.7 Console: Light, Slate, Dark), applied to the whole app. The colours are in
palettes.py, icons and fonts in icons.py, brand art in brand.py."""
import sys

from PySide6.QtGui import QColor, QPalette

# The looks live in palettes.py (one place for the whole app, CAD section included).
from .palettes import DEFAULT, LABELS, LEGACY_TRACES, PALETTES, SYNTAX, THEMES, TRACES, next_theme  # noqa: F401

NAME = "dark"
TRACE_COLORS = list(TRACES["dark"])


BG = PANEL = PANEL2 = ALT = LINE = BTN = BTN_EDGE = TEXT = MUTE = DISABLED = ""
ACC = ACC_SOFT = FLAME = MARK = LIMIT = NAVY = SKY = QSS = ""
TOP = SURF3 = SURF4 = LINE2 = ACC_TEXT = ACC_WEAK = ALARM = CAUTION = GRID = AXIS = ""
OK = BAD = ""
DARK_FRAME = True
CODE = dict(SYNTAX["dark"])
# For inline style sheets: the number / caption font and the words font.
MONO = '"JetBrains Mono", Consolas, "DejaVu Sans Mono", monospace'
SANS = '"Inter", "Segoe UI", sans-serif'
_KEYS = ("BG", "TOP", "PANEL", "PANEL2", "SURF3", "SURF4", "ALT", "LINE", "LINE2", "BTN", "BTN_EDGE", "TEXT",
         "MUTE", "DISABLED", "ACC", "ACC_TEXT", "ACC_WEAK", "ACC_SOFT", "FLAME", "MARK", "LIMIT", "ALARM",
         "CAUTION", "OK", "BAD", "GRID", "AXIS", "DARK_FRAME")


def set_palette(name):
    """Make `name` the current look: sets the colour names above and QSS."""
    global NAME, NAVY, SKY, QSS
    name = name if name in PALETTES else DEFAULT
    NAME = name
    p = PALETTES[name]
    g = globals()
    for k in _KEYS:
        g[k] = p[k]
    NAVY = p["BG"]
    SKY = p["ACC"]
    TRACE_COLORS[:] = TRACES[name]
    CODE.clear()
    CODE.update(SYNTAX[name])
    QSS = _qss()


def _all_stock():
    for t in TRACES.values():
        yield t
    for t in LEGACY_TRACES:
        yield t


def default_trace_color(color):
    """True when `color` is one of the stock trace colours of any look (0.5 and 0.6 ones too)."""
    c = (color or "").lower()
    return any(c == x.lower() for t in _all_stock() for x in t)


def trace_index(color):
    c = (color or "").lower()
    for t in _all_stock():
        for k, x in enumerate(t):
            if c == x.lower():
                return k
    return None


def qss_alpha(hex_color, a):
    """rgba() text for a style sheet (Qt reads 8-digit hex as #AARRGGBB, so we avoid it)."""
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{a})"


def _qss():
    from .icons import arrow_file, check_file
    chk = check_file(ACC_TEXT)
    down = arrow_file("chevron-down", MUTE)
    right = arrow_file("chevron-right", MUTE)
    down_a = arrow_file("chevron-down", TEXT)
    field = BG if DARK_FRAME else PANEL2
    return f"""
QWidget {{ background:{PANEL}; color:{TEXT}; }}
QMainWindow::separator {{ background:{LINE}; width:1px; height:1px; }}
QSplitter::handle {{ background:{LINE}; }}
QSplitter::handle:horizontal {{ width:1px; }}
QSplitter::handle:vertical {{ height:1px; }}
QMenuBar {{ background:{TOP}; border-bottom:1px solid {LINE}; padding:1px 4px; }}
QMenuBar::item {{ background:transparent; color:{MUTE}; padding:4px 10px; border-radius:2px; }}
QMenuBar::item:selected {{ background:{SURF3}; color:{TEXT}; }}
QMenu {{ background:{PANEL2}; border:1px solid {LINE2}; padding:4px; }}
QMenu::item {{ background:transparent; padding:5px 28px 5px 22px; border-radius:2px; }}
QMenu::item:selected {{ background:{ACC_WEAK}; color:{TEXT}; }}
QMenu::item:disabled {{ color:{DISABLED}; }}
QMenu::separator {{ height:1px; background:{LINE}; margin:4px 6px; }}
QMenu::indicator {{ width:12px; height:12px; left:5px; }}
QMenu::indicator:checked {{ image:url({check_file(ACC)}); }}
QToolBar {{ background:{TOP}; border:none; border-bottom:1px solid {LINE}; spacing:4px; padding:5px 8px; }}
QToolBar::separator {{ background:{LINE}; width:1px; margin:5px 6px; }}
QToolBar QLabel {{ background:transparent; }}
QToolButton {{ background:transparent; color:{MUTE}; border:1px solid {LINE}; border-radius:2px;
  padding:4px 5px; }}
QToolButton:hover {{ background:{SURF3}; color:{TEXT}; border-color:{LINE2}; }}
QToolButton:pressed {{ background:{SURF4}; }}
QToolButton:checked {{ background:{ACC_WEAK}; color:{ACC}; border-color:{ACC}; }}
QToolButton:disabled {{ color:{DISABLED}; border-color:{LINE}; }}
QToolButton#text {{ font-family:{MONO}; font-size:12px; letter-spacing:1px; padding:4px 9px; }}
QToolButton#primary {{ background:{ACC}; color:{ACC_TEXT}; border:1px solid {ACC}; font-family:{MONO};
  font-size:12px; font-weight:600; letter-spacing:1px; padding:4px 12px 4px 8px; }}
QToolButton#primary:hover {{ background:{ACC}; border-color:{TEXT}; }}
QToolButton::menu-indicator {{ image:none; width:0; }}
QWidget#seg {{ background:{PANEL}; border:1px solid {LINE}; border-radius:3px; }}
QWidget#seg QToolButton {{ border:1px solid transparent; border-radius:2px; padding:3px 10px; color:{MUTE};
  font-family:{MONO}; font-size:12px; letter-spacing:1px; background:transparent; }}
QWidget#seg QToolButton:hover {{ color:{TEXT}; background:{SURF3}; }}
QWidget#seg QToolButton:checked {{ border-color:{ACC}; background:{ACC_WEAK}; color:{ACC}; }}
QWidget#seg[icons="true"] QToolButton {{ padding:3px 6px; }}
QPushButton {{ background:{BTN}; color:{TEXT}; border:1px solid {LINE2}; border-radius:2px; padding:5px 14px; }}
QPushButton:hover {{ background:{SURF3}; border-color:{ACC}; }}
QPushButton:pressed {{ background:{SURF4}; }}
QPushButton:default {{ background:{ACC}; border-color:{ACC}; color:{ACC_TEXT}; font-weight:600; }}
QPushButton:disabled {{ color:{DISABLED}; background:{PANEL}; border-color:{LINE}; }}
QLineEdit, QDoubleSpinBox, QSpinBox, QPlainTextEdit, QTextEdit {{ background:{field}; color:{TEXT};
  border:1px solid {LINE}; border-radius:2px; padding:4px 7px; selection-background-color:{ACC};
  selection-color:{ACC_TEXT}; }}
QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border-color:{ACC}; }}
QComboBox {{ background:{field}; color:{TEXT}; border:1px solid {LINE}; border-radius:2px; padding:4px 26px 4px 8px; }}
QComboBox:hover {{ border-color:{LINE2}; }}
QComboBox::drop-down {{ border:none; width:22px; background:transparent; }}
QComboBox::down-arrow {{ image:url({down}); width:12px; height:12px; }}
QComboBox QAbstractItemView {{ background:{PANEL2}; border:1px solid {LINE2}; selection-background-color:{ACC_WEAK};
  selection-color:{TEXT}; outline:0; }}
QTreeWidget, QTreeView, QListWidget, QListView, QTableWidget, QTableView {{ background:{PANEL}; alternate-background-color:{ALT};
  border:none; outline:0; gridline-color:transparent; }}
QTreeView {{ show-decoration-selected:1; }}
QTreeView::item, QListView::item {{ min-height:24px; padding:0 2px; }}
QTreeView::item:hover, QListView::item:hover {{ background:{SURF3}; }}
QTreeView::item:selected, QListView::item:selected, QTableView::item:selected {{ background:palette(highlight); color:{TEXT}; }}
QTreeView::branch {{ background:transparent; }}
QTreeView::branch:selected {{ background:palette(highlight); }}
QTreeView::branch:has-children:!has-siblings:closed, QTreeView::branch:closed:has-children:has-siblings {{ image:url({right}); }}
QTreeView::branch:open:has-children:!has-siblings, QTreeView::branch:open:has-children:has-siblings {{ image:url({down}); }}
QTableView::item {{ border-bottom:1px solid {LINE}; padding:0 8px; }}
QHeaderView {{ background:{PANEL}; }}
QHeaderView::section {{ background:{PANEL}; color:{DISABLED}; border:none; border-bottom:1px solid {LINE};
  padding:6px 8px; font-family:{MONO}; font-size:11px; letter-spacing:1px; }}
QTableCornerButton::section {{ background:{PANEL}; border:none; }}
QCheckBox {{ background:transparent; spacing:7px; }}
QCheckBox::indicator, QTreeView::indicator, QTableView::indicator, QListView::indicator {{ width:14px; height:14px;
  border-radius:3px; border:1px solid {LINE2}; background:{field}; }}
QCheckBox::indicator:hover, QTreeView::indicator:hover {{ border-color:{ACC}; }}
QCheckBox::indicator:checked, QTreeView::indicator:checked, QTableView::indicator:checked, QListView::indicator:checked {{
  background:{ACC}; border-color:{ACC}; image:url({chk}); }}
QTreeView::indicator:indeterminate {{ background:{ACC_WEAK}; border-color:{ACC}; }}
QRadioButton {{ background:transparent; }}
QStatusBar {{ background:{TOP}; color:{DISABLED}; border-top:1px solid {LINE}; }}
QStatusBar::item {{ border:none; }}
QStatusBar QLabel {{ background:transparent; color:{DISABLED}; padding:0 10px; font-size:12px; }}
QStatusBar QLabel#strong {{ color:{MUTE}; }}
QProgressBar {{ background:{SURF4}; border:none; border-radius:2px; height:6px; text-align:center; color:{TEXT}; }}
QProgressBar::chunk {{ background:{ACC}; border-radius:2px; }}
QLabel {{ background:transparent; }}
QLabel#muted {{ color:{MUTE}; }}
QLabel#hint {{ color:{DISABLED}; font-size:12px; }}
QLabel#hud {{ color:{DISABLED}; font-family:{MONO}; font-size:11px; letter-spacing:2px; }}
QLabel#pill {{ color:{MUTE}; font-family:{MONO}; font-size:11px; border:1px solid {LINE2}; border-radius:2px; padding:1px 6px; }}
QLabel#facts {{ background:{BG}; border:1px solid {LINE}; border-radius:2px; padding:6px 10px; }}
QLabel#chip {{ background:{PANEL2}; border:1px solid {LINE}; border-radius:2px; padding:3px 8px; color:{TEXT}; }}
QLabel#tag {{ font-family:{MONO}; font-size:10px; color:{MUTE}; background:{SURF3}; border:1px solid {LINE};
  border-radius:2px; padding:0 4px; }}
QLabel#appname {{ font-family:{SANS}; font-size:16px; font-weight:700; color:{TEXT}; }}
QLabel#appname2 {{ font-family:{SANS}; font-size:16px; color:{MUTE}; }}
QWidget#filecard {{ background:transparent; border:1px solid {LINE2}; border-radius:2px; }}
QWidget#filecard QLabel#fname {{ font-weight:600; }}
QWidget#filecard QLabel#fmeta {{ color:{DISABLED}; font-size:12px; }}
QWidget#tele {{ background:{PANEL2}; border-bottom:1px solid {LINE}; }}
QLabel#tk {{ font-family:{MONO}; font-size:10px; letter-spacing:2px; color:{DISABLED}; }}
QLabel#tv {{ font-family:{MONO}; font-size:22px; color:{TEXT}; }}
QLabel#tu {{ font-family:{MONO}; font-size:12px; color:{DISABLED}; }}
QFrame#teles {{ background:{LINE}; min-width:1px; max-width:1px; }}
QWidget#readout {{ background:{PANEL}; border-top:1px solid {LINE}; }}
QWidget#overview {{ background:{PANEL}; border-top:1px solid {LINE}; }}
QWidget#card {{ background:{PANEL2}; border:1px solid {LINE}; border-radius:2px; }}
QWidget#float {{ background:{PANEL2}; border:1px solid {LINE2}; border-radius:2px; }}
QWidget#drop {{ border:1px dashed {LINE2}; border-radius:2px; }}
QFrame#cadStatus {{ background:{TOP}; border-top:1px solid {LINE}; }}
QFrame#cadStatus QLabel {{ color:{DISABLED}; font-size:12px; }}
QTabWidget::pane {{ border:none; }}
QTabBar::tab {{ background:transparent; color:{MUTE}; padding:6px 14px; border:none; border-bottom:2px solid transparent;
  font-family:{MONO}; font-size:12px; letter-spacing:1px; }}
QTabBar::tab:selected {{ color:{ACC}; border-bottom-color:{ACC}; }}
QTabBar::tab:hover {{ color:{TEXT}; }}
QDockWidget {{ color:{MUTE}; }}
QDockWidget::title {{ background:{TOP}; padding:5px 8px; border-bottom:1px solid {LINE}; }}
QSlider {{ background:transparent; }}
QSlider::groove:horizontal {{ height:4px; background:{SURF4}; border-radius:2px; }}
QSlider::sub-page:horizontal {{ background:{ACC}; border-radius:2px; }}
QSlider::handle:horizontal {{ background:{TEXT}; width:14px; height:14px; margin:-5px 0; border-radius:7px; }}
QScrollBar:vertical {{ background:transparent; width:10px; margin:2px; }}
QScrollBar::handle:vertical {{ background:{SURF4}; border-radius:3px; min-height:30px; }}
QScrollBar:horizontal {{ background:transparent; height:10px; margin:2px; }}
QScrollBar::handle:horizontal {{ background:{SURF4}; border-radius:3px; min-width:30px; }}
QScrollBar::handle:hover {{ background:{LINE2}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background:none; border:none; width:0; height:0; }}
QToolTip {{ background:{PANEL2}; color:{TEXT}; border:1px solid {LINE2}; border-radius:2px; padding:4px 8px; }}
QMessageBox, QDialog {{ background:{PANEL}; }}
QGroupBox {{ border:1px solid {LINE}; border-radius:2px; margin-top:14px; padding-top:6px; }}
QGroupBox::title {{ subcontrol-origin:margin; left:8px; padding:0 4px; color:{DISABLED}; font-family:{MONO};
  font-size:11px; letter-spacing:1px; }}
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
    from .icons import load_fonts, ui_font
    load_fonts()
    set_palette(name or NAME)
    app.setStyle("Fusion")
    app.setFont(ui_font(13))
    pal = QPalette()
    hl = _blend(ACC, PANEL, 0.22 if DARK_FRAME else 0.16)
    for role, col in ((QPalette.Window, PANEL), (QPalette.WindowText, TEXT), (QPalette.Base, BG),
                      (QPalette.AlternateBase, ALT), (QPalette.Text, TEXT), (QPalette.Button, BTN),
                      (QPalette.ButtonText, TEXT), (QPalette.Highlight, hl),
                      (QPalette.HighlightedText, TEXT), (QPalette.ToolTipBase, PANEL2),
                      (QPalette.ToolTipText, TEXT), (QPalette.PlaceholderText, DISABLED),
                      (QPalette.Link, ACC), (QPalette.Mid, LINE), (QPalette.Dark, LINE2)):
        pal.setColor(role, QColor(col))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(DISABLED))
    pal.setColor(QPalette.Disabled, QPalette.WindowText, QColor(DISABLED))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(DISABLED))
    app.setPalette(pal)
    app.setStyleSheet(QSS)
    app.setWindowIcon(app_icon())
    pg.setConfigOptions(background=BG, foreground=AXIS, antialias=False)


def _blend(a, b, t):
    a, b = QColor(a), QColor(b)
    return QColor(round(a.red() * t + b.red() * (1 - t)), round(a.green() * t + b.green() * (1 - t)),
                  round(a.blue() * t + b.blue() * (1 - t))).name()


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
        r, g, b = (int(TOP[i:i + 2], 16) for i in (1, 3, 5))
        colref = ctypes.c_int((b << 16) | (g << 8) | r)  # 0x00BBGGRR
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(colref), ctypes.sizeof(colref))
    except Exception:
        pass

"""Mag-D View look: graphite (black, grays and white, red marker), matching logo G and icon 7.
Brand art is in brand.py."""
import sys

from PySide6.QtGui import QColor, QPalette

BG = "#0b0b0c"        # near-black base
PANEL = "#141516"     # dark gray panels
PANEL2 = "#1a1b1d"
ALT = "#111213"       # alternate table rows
LINE = "#2c2e31"      # hairlines
BTN = "#1d1e20"
BTN_EDGE = "#3a3c40"
TEXT = "#e6e6e6"
MUTE = "#9a9da1"
ACC = "#d9dcdf"       # silver-white accent (HUD lines, selection)
ACC_SOFT = "#ffffff"
NAVY = BG
FLAME = "#ff4b1f"
MARK = "#e6e1c5"      # marker lines
LIMIT = "#ffb020"     # limit lines
SKY = ACC
# Red is kept for cursor C1 and markers, so no trace is red.
TRACE_COLORS = [ACC, "#ffb020", "#4fc3f7", "#f78fb3", "#c792ff", "#ffd166", "#ff8a5c", "#9ad1ff",
                "#e6e1c5", "#80cbc4", "#b8c4d6", "#ef9a9a"]

QSS = f"""
QWidget {{ background:{PANEL}; color:{TEXT}; font-size:10pt; }}
QMainWindow::separator, QSplitter::handle {{ background:{LINE}; width:1px; height:1px; }}
QMenuBar {{ background:{BG}; border-bottom:1px solid {LINE}; }}
QMenuBar::item:selected, QMenu::item:selected {{ background:{ACC}; color:{BG}; }}
QMenu {{ background:{PANEL2}; border:1px solid {LINE}; }}
QMenu::item:disabled {{ color:#5c5f63; }}
QToolBar {{ background:{BG}; border-bottom:1px solid {LINE}; spacing:6px; padding:4px; }}
QToolButton {{ background:{BTN}; border:1px solid {BTN_EDGE}; border-radius:2px; padding:4px 10px; font-family:Consolas,"DejaVu Sans Mono",monospace; }}
QToolButton:hover {{ border-color:{ACC}; color:{ACC_SOFT}; }}
QToolButton:checked {{ border-color:{ACC}; color:{ACC}; }}
QPushButton {{ background:{BTN}; border:1px solid {BTN_EDGE}; border-radius:2px; padding:5px 14px; }}
QPushButton:hover {{ border-color:{ACC}; }}
QPushButton:default {{ background:{ACC}; border-color:{ACC}; color:{BG}; font-weight:bold; }}
QPushButton:disabled {{ color:#5c5f63; background:{PANEL}; }}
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


def app_icon():
    from .brand import app_icon as _icon
    return _icon()


def apply(app):
    import pyqtgraph as pg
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
    """Windows 10/11: dark title bar; Windows 11: near-black caption colour."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        hwnd = int(widget.winId())
        dwm = ctypes.windll.dwmapi
        on = ctypes.c_int(1)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(on), ctypes.sizeof(on))
        colref = ctypes.c_int(0x000C0B0B)  # 0x00BBGGRR for #0b0b0c
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(colref), ctypes.sizeof(colref))
    except Exception:
        pass

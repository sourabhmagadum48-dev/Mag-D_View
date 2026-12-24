"""Toolbar and panel icons (Lucide, ISC licence, in ui/res/icons) and the bundled fonts.

Icons are line drawings in `currentColor`; we tint them for the current look and for the
normal / active / disabled states, so one SVG serves every theme.
"""
import os
import sys
import tempfile

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


def res_dir():
    base = getattr(sys, "_MEIPASS", None)          # PyInstaller one-file build
    if base:
        p = os.path.join(base, "magd_view", "ui", "res")
        if os.path.isdir(p):
            return p
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "res")


ICON_DIR = os.path.join(res_dir(), "icons")
FONT_DIR = os.path.join(res_dir(), "fonts")
_svg = {}
_cache = {}
_fonts_loaded = False


def load_fonts():
    """Register Inter and JetBrains Mono with Qt once. Returns the families that loaded."""
    global _fonts_loaded
    if _fonts_loaded:
        return
    _fonts_loaded = True
    if not os.path.isdir(FONT_DIR):
        return
    for f in sorted(os.listdir(FONT_DIR)):
        if f.lower().endswith((".otf", ".ttf")):
            QFontDatabase.addApplicationFont(os.path.join(FONT_DIR, f))


def has(name):
    return os.path.exists(os.path.join(ICON_DIR, name + ".svg"))


def svg_text(name, color, stroke=1.75):
    s = _svg.get(name)
    if s is None:
        with open(os.path.join(ICON_DIR, name + ".svg"), encoding="utf-8") as fh:
            s = _svg[name] = fh.read()
    return s.replace("currentColor", color).replace('stroke-width="2"', f'stroke-width="{stroke}"')


def pixmap(name, color, size=16, dpr=2.0, stroke=1.75):
    key = (name, color, size, dpr, stroke)
    pm = _cache.get(key)
    if pm is None:
        r = QSvgRenderer(QByteArray(svg_text(name, color, stroke).encode()))
        px = int(round(size * dpr))
        pm = QPixmap(px, px)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        r.render(p, QRectF(0, 0, px, px))
        p.end()
        pm.setDevicePixelRatio(dpr)
        _cache[key] = pm
    return pm


def icon(name, color=None, active=None, disabled=None, size=16):
    """A QIcon in the current look: `color` normally, `active` when checked or hovered."""
    from . import theme
    color = color or theme.MUTE
    active = active or theme.ACC
    disabled = disabled or theme.DISABLED
    ic = QIcon()
    for s in (size, size * 2):
        d = s / size
        ic.addPixmap(pixmap(name, color, size, 2.0 * d), QIcon.Normal, QIcon.Off)
        ic.addPixmap(pixmap(name, active, size, 2.0 * d), QIcon.Normal, QIcon.On)
        ic.addPixmap(pixmap(name, theme.TEXT, size, 2.0 * d), QIcon.Active, QIcon.Off)
        ic.addPixmap(pixmap(name, active, size, 2.0 * d), QIcon.Active, QIcon.On)
        ic.addPixmap(pixmap(name, disabled, size, 2.0 * d), QIcon.Disabled, QIcon.Off)
        ic.addPixmap(pixmap(name, disabled, size, 2.0 * d), QIcon.Disabled, QIcon.On)
    return ic


def check_file(color):
    """A tick drawn in `color`, saved as a small SVG file for the checkbox style sheet."""
    d = os.path.join(tempfile.gettempdir(), "magd-view-ui")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"check_{color.lstrip('#').lower()}.svg")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(svg_text("check", color, 3))
    return path.replace("\\", "/")


def arrow_file(name, color):
    d = os.path.join(tempfile.gettempdir(), "magd-view-ui")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"{name}_{color.lstrip('#').lower()}.svg")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(svg_text(name, color, 2))
    return path.replace("\\", "/")


def ui_font(px=13, weight=QFont.Normal):
    from .palettes import UI_FONT
    f = QFont(UI_FONT)
    f.setPixelSize(px)
    f.setWeight(weight)
    return f


def num_font(px=13, weight=QFont.Normal):
    """Inter with tabular (equal-width) figures, so columns of numbers line up."""
    f = ui_font(px, weight)
    try:
        f.setFeature(QFont.Tag("tnum"), 1)
    except Exception:          # older Qt: plain figures
        pass
    return f


def mono_font(px=12, weight=QFont.Normal):
    from .palettes import MONO_FONT
    f = QFont(MONO_FONT)
    f.setStyleHint(QFont.Monospace)
    f.setPixelSize(px)
    f.setWeight(weight)
    return f

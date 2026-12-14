"""Mag-D brand art: the Mag-D View icon (HUD trace) and the Mag-D logo (HUD frame).

Kept as SVG text so the app needs no image files at run time (simpler .exe packaging).
"""
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ICON_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256"><polygon points="40,8 216,8 248,40 248,216 216,248 40,248 8,216 8,40" fill="#0b0b0c"/><polygon points="40,8 216,8 248,40 248,216 216,248 40,248 8,216 8,40" fill="none" stroke="#3a3d41" stroke-width="5"/><line x1="36" y1="52" x2="36" y2="204" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="59" y1="52" x2="59" y2="204" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="82" y1="52" x2="82" y2="204" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="105" y1="52" x2="105" y2="204" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="128" y1="52" x2="128" y2="204" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="151" y1="52" x2="151" y2="204" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="174" y1="52" x2="174" y2="204" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="197" y1="52" x2="197" y2="204" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="220" y1="52" x2="220" y2="204" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="36" y1="52" x2="220" y2="52" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="36" y1="75" x2="220" y2="75" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="36" y1="98" x2="220" y2="98" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="36" y1="121" x2="220" y2="121" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="36" y1="144" x2="220" y2="144" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="36" y1="167" x2="220" y2="167" stroke="#232527" stroke-width="2" stroke-opacity="1"/><line x1="36" y1="190" x2="220" y2="190" stroke="#232527" stroke-width="2" stroke-opacity="1"/><path d="M28 58 V28 H58 M198 28 H228 V58 M228 198 V228 H198 M58 228 H28 V198" fill="none" stroke="#a8adb3" stroke-width="7" stroke-linecap="square"/><polygon points="44,126 66,120 86,134 106,108 126,124 146,46 160,122 182,112 212,124 212,150 182,160 160,168 146,156 126,156 106,142 86,164 66,148 44,156" fill="#a8adb3" fill-opacity="0.16"/><polyline points="44,142 66,134 86,150 106,124 126,140 146,58 160,148 182,128 212,140" fill="none" stroke="#a8adb3" stroke-width="30.8" stroke-opacity="0.12" stroke-linecap="round" stroke-linejoin="round"/><polyline points="44,142 66,134 86,150 106,124 126,140 146,58 160,148 182,128 212,140" fill="none" stroke="#a8adb3" stroke-width="20.9" stroke-opacity="0.25" stroke-linecap="round" stroke-linejoin="round"/><polyline points="44,142 66,134 86,150 106,124 126,140 146,58 160,148 182,128 212,140" fill="none" stroke="#a8adb3" stroke-width="11.0" stroke-opacity="1" stroke-linecap="round" stroke-linejoin="round"/><polygon points="146,27 159,40 146,53 133,40" fill="#ff4b1f"/></svg>'

LOGO_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="594" height="220" viewBox="0 0 594 220"><rect x="0" y="0" width="594" height="220" fill="#0b0b0c" fill-opacity="1"/><path d="M20 54 V20 H54 M540 20 H574 V54 M574 166 V200 H540 M54 200 H20 V166" fill="none" stroke="#a8adb3" stroke-width="5" stroke-linecap="square"/><g transform="translate(60 48)"><g transform="translate(0 0)"><rect x="0" y="0" width="22" height="100" fill="#eeeeee" fill-opacity="1"/><rect x="78" y="0" width="22" height="100" fill="#eeeeee" fill-opacity="1"/><polygon points="4,0 26,0 47,46 47,78" fill="#eeeeee"/><polygon points="96,0 74,0 53,46 53,78" fill="#eeeeee"/></g><g transform="translate(114 0)"><polygon points="0,100 22,100 44,18 44,0 34,0" fill="#eeeeee"/><polygon points="96,100 74,100 52,18 52,0 62,0" fill="#eeeeee"/><rect x="37" y="60" width="22" height="16" fill="#eeeeee" fill-opacity="1"/></g><g transform="translate(224 0)"><path d="M77.9 24.9 A39 39 0 0 0 53.4 11.4" fill="none" stroke="#eeeeee" stroke-width="22"/><path d="M42.6 11.4 A39 39 0 1 0 87 50" fill="none" stroke="#eeeeee" stroke-width="22"/><rect x="48" y="46" width="22" height="18" fill="#eeeeee" fill-opacity="1"/></g><g transform="translate(336 0)"><rect x="0" y="42" width="30" height="18" fill="#eeeeee" fill-opacity="1"/></g><g transform="translate(380 0)"><rect x="0" y="0" width="22" height="100" fill="#eeeeee" fill-opacity="1"/><path d="M28 11 H44 A39 39 0 0 1 44 89 H28" fill="none" stroke="#eeeeee" stroke-width="22"/></g></g><line x1="60" y1="172" x2="534" y2="172" stroke="#a8adb3" stroke-width="3"/><line x1="60.0" y1="172" x2="60.0" y2="182" stroke="#a8adb3" stroke-width="3"/><line x1="79.8" y1="172" x2="79.8" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="99.5" y1="172" x2="99.5" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="119.2" y1="172" x2="119.2" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="139.0" y1="172" x2="139.0" y2="182" stroke="#a8adb3" stroke-width="3"/><line x1="158.8" y1="172" x2="158.8" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="178.5" y1="172" x2="178.5" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="198.2" y1="172" x2="198.2" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="218.0" y1="172" x2="218.0" y2="182" stroke="#a8adb3" stroke-width="3"/><line x1="237.8" y1="172" x2="237.8" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="257.5" y1="172" x2="257.5" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="277.2" y1="172" x2="277.2" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="297.0" y1="172" x2="297.0" y2="182" stroke="#a8adb3" stroke-width="3"/><line x1="316.8" y1="172" x2="316.8" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="336.5" y1="172" x2="336.5" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="356.2" y1="172" x2="356.2" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="376.0" y1="172" x2="376.0" y2="182" stroke="#a8adb3" stroke-width="3"/><line x1="395.8" y1="172" x2="395.8" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="415.5" y1="172" x2="415.5" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="435.2" y1="172" x2="435.2" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="455.0" y1="172" x2="455.0" y2="182" stroke="#a8adb3" stroke-width="3"/><line x1="474.8" y1="172" x2="474.8" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="494.5" y1="172" x2="494.5" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="514.2" y1="172" x2="514.2" y2="177" stroke="#a8adb3" stroke-width="3"/><line x1="534.0" y1="172" x2="534.0" y2="182" stroke="#a8adb3" stroke-width="3"/><polygon points="401.28,154 409.28,162 401.28,170 393.28,162" fill="#ff4b1f"/></svg>'


def _render(svg, w, h):
    r = QSvgRenderer(QByteArray(svg.encode()))
    img = QImage(int(w), int(h), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    r.render(p, QRectF(0, 0, w, h))
    p.end()
    return QPixmap.fromImage(img)


def icon_pixmap(size=256):
    return _render(ICON_SVG, size, size)


def logo_pixmap(width=360):
    r = QSvgRenderer(QByteArray(LOGO_SVG.encode()))
    vb = r.viewBoxF()
    return _render(LOGO_SVG, width, round(width * vb.height() / vb.width()))


def app_icon():
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(icon_pixmap(s))
    return icon

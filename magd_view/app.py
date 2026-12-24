"""Start Mag-D View: python -m magd_view [file]"""
import os
import sys

os.environ.setdefault("PYQTGRAPH_QT_LIB", "PySide6")


def main(argv=None):
    argv = sys.argv if argv is None else argv
    from PySide6.QtWidgets import QApplication

    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MagD.View")
        except Exception:
            pass
    app = QApplication(argv)
    from . import APP_NAME
    app.setApplicationName(APP_NAME)
    from .ui import theme
    from .ui.main_window import MainWindow

    theme.apply(app, theme.saved_theme())   # dark unless you switched to light last time
    w = MainWindow()
    w.show()
    if len(argv) > 1 and os.path.isfile(argv[1]):
        w.open_file(argv[1], ask=False)
    return app.exec()

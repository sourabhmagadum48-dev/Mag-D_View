import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PYQTGRAPH_QT_LIB", "PySide6")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SAMPLES = os.environ.get("MAGD_SAMPLES") or os.path.join(os.path.dirname(__file__), "..", "sample-data")


def sample(name):
    p = os.path.join(SAMPLES, name)
    if not os.path.exists(p):
        pytest.skip(f"{name} not found; set MAGD_SAMPLES to the sample-data folder")
    return p


@pytest.fixture(scope="session")
def app():
    from PySide6.QtWidgets import QApplication
    a = QApplication.instance() or QApplication([])
    from magd_view.ui import theme
    theme.apply(a)
    return a

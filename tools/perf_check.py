"""Time loading and redraws: python tools/perf_check.py FILE [visible_channels]"""
import os
import statistics
import sys
import time

os.environ.setdefault("PYQTGRAPH_QT_LIB", "PySide6")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    path = sys.argv[1]
    nvis = int(sys.argv[2]) if len(sys.argv) > 2 else 16
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    from magd_view.io.base import reader_for
    from magd_view.ui import theme
    from magd_view.ui.main_window import MainWindow
    theme.apply(app)
    w = MainWindow()
    w.resize(1920, 1080)
    w.show()
    app.processEvents()
    r = reader_for(path)
    t = time.perf_counter()
    infos = r.list_channels(path)
    chans = r.load(path, infos)
    load_s = time.perf_counter() - t
    w._t_load = t
    w.set_channels(chans, path)
    for k, c in enumerate(w.channels):  # show nvis channels over 4 strips
        c.visible = k < nvis
        c.strip = k % 4
    w._layout_changed()
    for _ in range(5):
        app.processEvents()
    mem = sum(c.nbytes for c in chans) / 1e9
    print(f"file {os.path.getsize(path) / 1e9:.2f} GB, {len(chans)} channels x {chans[0].n:,} samples")
    print(f"load incl. min/max summary: {load_s:.2f} s, in memory {mem:.2f} GB")
    t0, t1 = w.plot.t_min, w.plot.t_max
    views = {"fit all": (t0, t1)}
    for span in (60, 1, 0.01, 0.0005):
        views[f"{span:g} s window"] = (t1 / 2, t1 / 2 + span)
    for name, (a, b) in views.items():
        calc, full = [], []
        for k in range(8):
            off = (b - a) * 0.01 * k
            s = time.perf_counter()
            w.plot.set_x(a + off, b + off, False)
            w.plot.redraw()
            calc.append(w.plot.last["ms"])
            w.plot.glw.grab()  # forces a full paint of the strips
            full.append((time.perf_counter() - s) * 1000)
        print(f"{name:>16}: decimate+update {statistics.median(calc):6.1f} ms, with paint {statistics.median(full):6.1f} ms, "
              f"{w.plot.last['points']:,} points, {w.plot.last['read']:,} values read")


if __name__ == "__main__":
    main()

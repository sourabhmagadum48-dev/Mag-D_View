from conftest import sample


def pump(app, n=6):
    for _ in range(n):
        app.processEvents()


def test_main_window_open_zoom_cursors(app, tmp_path):
    from magd_view.ui.main_window import MainWindow
    w = MainWindow()
    w.resize(1920, 1080)
    w.show()
    w.load_now(sample("HF-SAMPLE.tdms"))
    pump(app)
    assert len(w.plot.strips) == 3                     # bar, kN, °C
    assert w.plot.last["points"] > 0 and w.plot.last["ms"] < 200
    w.plot.set_x(9.3695, 9.3715)
    pump(app)
    assert 20 <= w.plot.last["in_view"] <= 21
    w.plot.zoom_back()
    pump(app)
    assert abs(w.plot.view_range()[1] - 19.9999) < 1e-6
    w.plot.set_cursors(9.0, 10.0)
    w.readout.refresh()
    assert w.readout.table.rowCount() == 4
    assert abs(float(w.readout.table.item(0, 6).text()) - 41.3184) < 0.01  # max between cursors
    # move Thrust onto the pressure strip, hide T injector
    thrust, tinj = w.channels[1], w.channels[3]
    w.panel.move([thrust], 0)
    tinj.visible = False
    w._layout_changed()
    pump(app)
    assert len(w.plot.strips) == 1 and len(w.plot.strips[0].chans) == 3
    w.plot.grab().save(str(tmp_path / "shot.png"))
    w.close()


def test_open_dialog_estimate(app):
    from magd_view.io import tdms_reader
    from magd_view.ui.open_dialog import OpenDialog
    p = sample("HF-SAMPLE.tdms")
    d = OpenDialog(p, tdms_reader.list_channels(p))
    assert "4 channels selected" in d.est.text()
    d.table.item(0, 0).setCheckState(d.table.item(0, 0).checkState().__class__.Unchecked)
    assert "3 channels selected" in d.est.text()
    infos, ta, tb = d.selection()
    assert len(infos) == 3 and ta is None and tb is None   # whole file when the range is left as it opened


def test_brand(app):
    from magd_view import APP_NAME
    from magd_view.ui import brand
    from magd_view.ui.main_window import MainWindow
    assert APP_NAME == "Mag-D View"
    for s in (16, 32, 256):
        img = brand.icon_pixmap(s).toImage()
        assert img.width() == s and not img.isNull()
        assert img.pixelColor(s // 2, s // 2).alpha() > 0      # not blank
    logo = brand.logo_pixmap(320)
    assert logo.width() == 320 and 100 < logo.height() < 130
    assert len(brand.app_icon().availableSizes()) == 7
    w = MainWindow()
    assert w.windowTitle() == "Mag-D View"


def test_open_big_csv_while_another_is_open(app, tmp_path, monkeypatch):
    """Colleague's 0.4.6 report: "Couldn't load the file. telling position disabled by
    next() call" when opening a big CSV in the app, with another file already open."""
    import time
    import numpy as np
    from PySide6.QtWidgets import QMessageBox
    from magd_view.io import csv_reader
    from magd_view.ui.main_window import MainWindow
    monkeypatch.setattr(csv_reader, "CHUNK_BYTES", 64 * 1024)
    errors = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: errors.append(a[2])))
    t = np.arange(20000) / 1000.0
    p = tmp_path / "hz1000.csv"
    with open(p, "w") as fh:
        fh.write("Time,A,B,C\nSec,bar,bar,K\n")
        np.savetxt(fh, np.column_stack([t, t, 2 * t, 300 - t]), delimiter=",", fmt="%.6f")
    w = MainWindow()
    w.show()
    w.load_now(sample("HF-SAMPLE.tdms"))
    w._start_load(str(p), csv_reader.list_channels(str(p)), None, None)
    end = time.time() + 30
    while w._thread is not None and time.time() < end:
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()
    assert errors == []
    assert [c.name for c in w.channels] == ["A", "B", "C"] and len(w.channels[0].data) == 20000
    w.close()

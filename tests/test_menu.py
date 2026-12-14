import pytest
import os

from conftest import sample


def pump(app, n=6):
    for _ in range(n):
        app.processEvents()


def window(app):
    from magd_view.ui.main_window import MainWindow
    w = MainWindow()
    w.resize(1600, 1000)
    w.show()
    w.load_now(sample("HF-SAMPLE.tdms"))
    pump(app)
    return w


def texts(menu):
    return [a.text() for a in menu.actions() if a.text()]


def test_plot_menu_layout(app):
    w = window(app)
    m = w.build_plot_menu(0, 9.37, 40.0)
    top = texts(m)
    for t in ("Zoom back", "Fit all", "Set time range…", "Fit Y of this strip", "Measure here",
              "Put C1 here", "Put C2 here", "Measure C1 to C2 (table)", "Add marker here…",
              "Add limit line on this strip…", "Show as table", "Edit", "View", "Extras"):
        assert t in top, t
    subs = {a.text(): a.menu() for a in m.actions() if a.menu()}
    assert "Copy picture of the plots" in texts(subs["Edit"])
    assert "Grid on or off" in texts(subs["View"]) and "Hide this strip" in texts(subs["View"])
    ex = texts(subs["Extras"])
    assert ex[0].startswith("Put C1 on the max in view (") and "Statistics of the view…" in ex
    assert w.a_fity.shortcut().toString() == "Y" and w.a_marker.shortcut().toString() == "K"
    w._ctx = None
    w.close()


def test_markers_limits_measure(app, tmp_path):
    w = window(app)
    p = w.plot
    p.add_marker(9.37, "Spike")
    p.add_limit(0, 30.0, "Hi")
    pump(app)
    lim_line = p.strips[0].limit_items[0][1]
    assert "Hi  30" in lim_line.label.format and "crossing" in lim_line.label.format
    n = p.limit_crossings(0, p.limits[0])
    assert n > 0
    # markers and limits survive moving channels between strips
    w.panel.move([w.channels[1]], 0)
    pump(app)
    assert len(p.limits) == 1 and p.strips[0].limit_items
    # remove the one under the pointer
    assert p.near_mark(0, 9.37, 0.0) is p.markers[0]
    p.remove_mark(p.markers[0])
    assert not p.markers
    # measure: one value per channel on the strip, at the nearest sample
    p.set_measure(0, 9.3705, 35.0)
    pump(app)
    vals = p.measure_values()
    assert len(vals) == len(p.strips[0].chans)
    c, tc, v = vals[0]
    assert abs(tc - 9.3705) <= c.dt / 2 + 1e-12 and v == c.value_at(9.3705)
    p.clear_measure()
    assert p.measure is None and not p._meas_items
    w.close()


def test_cursors_and_extremes(app):
    w = window(app)
    w._ctx = (0, 12.5, 30.0)
    w.put_cursor(1)
    assert abs(w.plot.cur[1] - 12.5) < 1e-9
    pc = w.channels[0]
    w._ctx = (0, 5.0, pc.value_at(5.0))   # right-click on the Pc chamber trace
    w.cursor_to_extreme("max")
    assert abs(w.channels[0].value_at(w.plot.cur[0]) - 41.3184) < 0.01
    w._ctx = None
    txt = w.cursor_values_text()
    assert txt.splitlines()[3].startswith("Channel\tUnit\tAt C1") and "Pc chamber" in txt
    w.close()


def test_view_tools(app):
    w = window(app)
    p = w.plot
    p.set_grid(False)
    p.set_y(1, -5, 5)
    assert not p.strips[1].yauto and p.strips[1].vb.viewRange()[1] == [-5, 5]
    p.fit_y(1)
    pump(app)
    assert p.strips[1].yauto and p.strips[1].vb.viewRange()[1] != [-5, 5]
    n = len(p.strips)
    w._ctx = (n - 1, 5.0, 0.0)
    w.hide_strip()
    pump(app)
    assert len(p.strips) == n - 1
    w._ctx = None
    w.panel.show_all()
    pump(app)
    assert len(p.strips) == n
    w.close()


def test_table_and_stats(app):
    from magd_view.ui import plot_tools
    w = window(app)
    chans = w.plot.strips[0].chans
    d = plot_tools.samples_dialog(chans, 0.0, 19.9999, cap=1000)
    assert d.model.rowCount() == 1000 and "first 1,000 rows" in d.note.text()
    d = plot_tools.samples_dialog(chans, 9.37, 9.371)
    assert d.model.rowCount() == 11 and d.model.heads[0] == "Time (s)"
    txt = d.copy()
    assert txt.splitlines()[0].startswith("Time (s)\tPc chamber (bar)") and len(txt.splitlines()) == 12
    s = plot_tools.stats_dialog(w.channels, 9.0, 10.0)
    assert s.model.rowCount() == 4 and abs(s.rows[0]["max"] - 41.3184) < 0.01
    assert s.model.text(0, 0) == "Pc chamber" and s.model.text(0, 1) == "bar"
    w.close()


def test_fields_dialog_needs_numbers(app):
    from magd_view.ui.plot_tools import FieldsDialog
    d = FieldsDialog("t", [("Value", "1,5"), ("Label", "x")], numbers=("Value",))
    assert d.values() == {"Value": 1.5, "Label": "x"}
    d.edits["Value"].setText("abc")
    assert not d.bb.button(d.bb.StandardButton.Ok).isEnabled()


def test_save_and_load_marks(app, tmp_path):
    import shutil
    src = sample("HF-SAMPLE.tdms")
    dst = tmp_path / "copy.tdms"
    shutil.copy(src, dst)

    from magd_view.ui.main_window import MainWindow
    w = MainWindow()
    w.show()
    w.load_now(str(dst))
    pump(app)
    w.plot.add_marker(3.0, "Ignition")
    w.plot.add_limit(0, 25.0, "Hi")
    w.save_marks()
    assert os.path.exists(str(dst) + ".magd.json")
    w.plot.clear_marks()
    w.load_marks()
    assert [m.label for m in w.plot.markers] == ["Ignition"] and w.plot.limits[0].value == 25.0
    w.close()


def test_big_strip_loads(app, tmp_path):
    from magd_view.ui.main_window import MainWindow
    rows = ["Time," + ",".join(f"PT-{k}" for k in range(20)), "Sec," + ",".join(["Bar (Abs)"] * 20)]
    rows += [f"{0.001 + i * 0.0005:.4f}," + ",".join(str(k + i * 1e-3) for k in range(20)) for i in range(500)]
    p = tmp_path / "big.csv"
    p.write_text("\n".join(rows) + "\n")
    w = MainWindow()
    w.show()
    w.load_now(str(p))
    pump(app)
    assert len(w.plot.strips) == 1 and len(w.plot.strips[0].chans) == 20
    assert abs(w.plot.t_max - (0.001 + 499 * 0.0005)) < 1e-6
    w.close()


def test_samples_axis_label(app, tmp_path):
    from magd_view.ui.main_window import MainWindow
    p = tmp_path / "raw.csv"
    p.write_text("\n".join(f"{k % 3},{k}" for k in range(400)) + "\n")
    w = MainWindow()
    w.show()
    w.load_now(str(p))
    pump(app)
    assert w.plot.samples and len(w.plot.strips) == 1
    assert w.plot.strips[0].plot.getAxis("bottom").labelText.startswith("Samples")
    assert w.s[0].text().startswith("View samples 0 to 399")
    w.readout.refresh()
    assert "sample" in w.readout.head.text()
    w.close()


def test_axis_starts_at_first_time(app, tmp_path):
    from magd_view.ui.main_window import MainWindow
    rows = ["Time,LC-1", "s,kN"] + [f"{12.5 + i * 0.01:.2f},{i}" for i in range(500)]
    p = tmp_path / "t.csv"
    p.write_text("\n".join(rows) + "\n")
    w = MainWindow()
    w.show()
    w.load_now(str(p))
    pump(app)
    assert abs(w.plot.t_min - 12.5) < 1e-9 and abs(w.plot.view_range()[0] - 12.5) < 1e-9
    w.close()


def test_all_shown_on_open_hide_all_then_tick(app):
    from PySide6.QtCore import Qt
    w = window(app)
    assert all(c.visible for c in w.channels)
    assert all(it.checkState(0) == Qt.Checked for it in w.panel.items.values())
    assert "Hide all channels" in [a.text() for a in w.menuBar().actions()[2].menu().actions()]
    m = w.build_plot_menu(0, 9.37, 40.0)
    view = {a.text(): a.menu() for a in m.actions() if a.menu()}["View"]
    assert "Hide all channels" in texts(view)
    w._ctx = None
    w.a_hideall.trigger()
    pump(app)
    assert not any(c.visible for c in w.channels) and w.plot.strips == []
    assert w.panel.title.text().endswith("0/4")
    w.panel.items[w.channels[1].key].setCheckState(0, Qt.Checked)   # tick just Thrust
    pump(app)
    assert len(w.plot.strips) == 1 and [c.name for c in w.plot.strips[0].chans] == ["Thrust"]
    w.a_showall.trigger()
    pump(app)
    assert all(c.visible for c in w.channels) and len(w.plot.strips) == 3
    w.close()


def test_no_legend_on_the_plot(app):
    import pyqtgraph as pg
    w = window(app)
    assert all(s.plot.legend is None for s in w.plot.strips)
    assert not any(isinstance(it, pg.LegendItem) for s in w.plot.strips for it in s.plot.childItems())
    names = []
    for m in (w.menuBar().actions()[2].menu(), {a.text(): a.menu() for a in w.build_plot_menu(0, 5.0, 1.0).actions() if a.menu()}["View"]):
        names += texts(m)
    assert not any("Legend" in t for t in names)
    # every trace is drawn in its own channel colour
    for s in w.plot.strips:
        for c in s.chans:
            assert s.curves[c.key].opts["pen"].color().name() == c.color.lower()
    w.close()


def test_change_colour_from_channel_list(app):
    from magd_view.ui.channel_panel import COL_COLOUR, COL_NAME
    w = window(app)
    pc = w.channels[0]
    asked = []
    w.panel._ask_color = lambda init, title: asked.append((init, title)) or "#123456"
    it = w.panel.items[pc.key]
    w.panel.tree.itemClicked.emit(it, COL_NAME)        # clicking the name does not ask
    assert asked == []
    w.panel.tree.itemClicked.emit(it, COL_COLOUR)      # clicking the swatch does
    pump(app)
    assert asked == [(theme_color := asked[0][0], "Colour of Pc chamber")] and theme_color.startswith("#")
    assert pc.color == "#123456"
    i = w.plot.strip_index_of(pc.key)
    assert w.plot.strips[i].curves[pc.key].opts["pen"].color().name() == "#123456"
    n = len(w.plot.strips)
    # cancel leaves the colour alone
    w.panel._ask_color = lambda init, title: None
    w.panel.change_color([pc])
    assert pc.color == "#123456" and len(w.plot.strips) == n
    # several channels at once
    w.panel.set_color(w.channels[1:3], "#abcdef")
    pump(app)
    assert all(c.color == "#abcdef" for c in w.channels[1:3])
    w.readout.refresh()
    w.close()


def _neg_csv(path, fmt):
    rows = ["Time,PT-1,TT-1", "Sec,Bar (Abs),K"]
    for i in range(201):                      # 10 samples/s from -10 s to +10 s
        t = -10 + i * 0.1
        rows.append(f"{format(t, fmt)},{5 + (t > 0)},{300 - t}")
    path.write_text("\n".join(rows) + "\n")
    return str(path)


@pytest.mark.parametrize("fmt", [".3f", ".1E", "g"])
def test_negative_time_kept_through_open_dialog(app, tmp_path, fmt):
    from magd_view.io import csv_reader
    from magd_view.ui.open_dialog import OpenDialog
    from magd_view.ui.main_window import MainWindow
    path = _neg_csv(tmp_path / "neg.csv", fmt)
    infos = csv_reader.list_channels(path)
    assert abs(infos[0].t0 - (-10.0)) < 1e-9
    w = MainWindow()
    w.show()
    dlg = OpenDialog(path, infos, w)
    assert dlg.t_from.value() <= -10.0 + 1e-4
    chosen, ta, tb = dlg.selection()          # range left as it opened: read the whole file
    assert ta is None and tb is None
    w.load_now(path, chosen, ta, tb)
    pump(app)
    c = w.channels[0]
    assert abs(c.t0 + 10.0) < 1e-9 and len(c.data) == 201 and abs(c.t_end - 10.0) < 1e-6
    assert w.plot.t_min == pytest.approx(-10.0) and w.plot.view_range()[0] == pytest.approx(-10.0, abs=1e-6)
    assert c.value_at(-5.0) == pytest.approx(5.0)
    # a narrowed range that starts below zero still reads the negative part
    dlg.t_from.setValue(-4.0)
    dlg.t_to.setValue(2.0)
    chosen, ta, tb = dlg.selection()
    w.load_now(path, chosen, ta, tb)
    pump(app)
    assert w.channels[0].t0 == pytest.approx(-4.0) and w.channels[0].t_end == pytest.approx(2.0, abs=1e-6)
    w.close()


def test_strip_y_axis_shows_units(app, tmp_path):
    from magd_view.ui.main_window import MainWindow
    from magd_view.ui.plot_area import strip_units
    path = _neg_csv(tmp_path / "neg.csv", ".3f")
    w = MainWindow()
    w.show()
    w.load_now(path)
    pump(app)
    labels = sorted(s.plot.getAxis("left").labelText for s in w.plot.strips)
    assert labels == ["Bar (Abs)", "K"]
    assert all(s.plot.legend is None for s in w.plot.strips)
    w.panel.move([w.channels[1]], w.channels[0].strip)        # put both on one strip
    pump(app)
    assert [s.plot.getAxis("left").labelText for s in w.plot.strips] == ["Bar (Abs), K"]
    assert strip_units([]) == ""
    w.close()


def test_sample_dots_switch(app):
    w = window(app)
    p = w.plot
    assert not w.a_dots.isChecked() and not p.dots_on
    view = w.menuBar().actions()[2].menu()
    assert "Show sample dots" in texts(view)
    m = w.build_plot_menu(0, 5.0, 1.0)
    assert "Show sample dots" in texts({a.text(): a.menu() for a in m.actions() if a.menu()}["View"])
    p.strips[0].vb.setXRange(5.0, 5.001, padding=0)    # a handful of samples across the strip
    pump(app, 10)
    p.redraw()
    curve = next(iter(p.strips[0].curves.values()))
    assert curve.opts["symbol"] is None                # off by default: no dots even zoomed in
    w.a_dots.trigger()
    pump(app, 10)
    p.redraw()
    c0 = p.strips[0].chans[0]
    assert p.dots_on and p.strips[0].curves[c0.key].opts["symbol"] == "o"
    assert pg_color(p.strips[0].curves[c0.key].opts["symbolBrush"]) == c0.color.lower()
    p.strips[0].vb.setXRange(0.0, 20.0, padding=0)     # zoomed out: no dots even when on
    pump(app, 10)
    p.redraw()
    assert p.strips[0].curves[c0.key].opts["symbol"] is None
    w.a_dots.trigger()
    assert not p.dots_on
    w.close()


def pg_color(b):
    import pyqtgraph as pg
    return pg.mkBrush(b).color().name()

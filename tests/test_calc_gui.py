"""Calculated channels and the script panel in the main window."""
import os
import shutil

import pytest
from conftest import sample


def pump(app, n=6):
    for _ in range(n):
        app.processEvents()


@pytest.fixture
def win(app, tmp_path):
    from magd_view.ui.main_window import MainWindow
    src = sample("HF-SAMPLE.tdms")
    path = str(tmp_path / "HF-SAMPLE.tdms")
    shutil.copy(src, path)
    w = MainWindow()
    w.resize(1600, 900)
    w.show()
    w.load_now(path)
    pump(app)
    yield w
    w.close()


def fill_and_accept(monkeypatch, name, unit, text, spec_index=0, put=0):
    from magd_view.ui.formula_dialog import FormulaDialog

    def fake_exec(self):
        self.name.setText(name)
        self.unit.setText(unit)
        self.text.setPlainText(text)
        self.tbase.setCurrentIndex(spec_index)
        self.put.setCurrentIndex(put)
        assert self.run_check(), self.check_line.text()
        assert self.do_preview() is not None
        self.do_add()
        return FormulaDialog.Accepted if self.result is not None else FormulaDialog.Rejected
    monkeypatch.setattr(FormulaDialog, "exec", fake_exec)


def test_menu_and_toolbar(win):
    titles = [a.text().replace("&", "") for a in win.menuBar().actions()]
    assert titles.index("Calc") == titles.index("Data") + 1
    tb = [a.iconText() for a in win.toolbar.actions()]
    assert "ƒ+ Calc" in tb and "Script" in tb


def test_new_formula_channel(app, win, monkeypatch):
    fill_and_accept(monkeypatch, "dP feed", "bar", "[P tank LOX] - [Pc chamber]")
    n_strips = len(win.plot.strips)
    ch = win.new_formula()
    pump(app)
    assert ch is not None and ch in win.channels and ch.kind == "formula"
    assert len(win.plot.strips) == n_strips                     # bar: same strip as the pressures
    it = win.panel.items[ch.key]
    assert it.text(0) == "ƒ dP feed" and "Formula: [P tank LOX] - [Pc chamber]" in it.toolTip(0)
    assert it.parent().text(0) == "Calculated"
    assert win.readout.table.rowCount() == 5
    # the dialog's check line catches a bad formula and a name in use
    from magd_view.ui.formula_dialog import FormulaDialog
    d = FormulaDialog(win.channels, parent=win)
    d.text.setPlainText("[Nope] + 1")
    assert not d.run_check() and "Unknown channel" in d.check_line.text() and not d.b_add.isEnabled()
    d.name.setText("Thrust")
    d.text.setPlainText("[Thrust] * 2")
    assert not d.run_check() and "already a channel" in d.check_line.text()


def test_mixed_rate_formula_new_strip(app, win, monkeypatch):
    fill_and_accept(monkeypatch, "Heat", "C kN", "[T injector] * Thrust", put=1)   # New strip
    n_strips = len(win.plot.strips)
    ch = win.new_formula()
    pump(app)
    assert len(win.plot.strips) == n_strips + 1
    assert ch.dt == pytest.approx(1e-4)                       # fastest input (Thrust, 10 kHz)


def test_edit_rename_updates_users_then_delete(app, win, monkeypatch):
    from magd_view.calc import formula as F
    a = F.compute("A", "bar", "[Pc chamber] * 2", win.channels)
    win.add_calc([a])
    b = F.compute("B", "bar", "[A] + 1", win.channels)
    win.add_calc([b])
    new_a = F.compute("A2", "bar", "[Pc chamber] * 3", F.usable_inputs(win.channels, a.key))
    win.replace_formula(a, new_a)
    pump(app)
    b2 = next(c for c in win.channels if c.name == "B")
    assert b2.formula == "[A2] + 1"
    pc = next(c for c in win.channels if c.name == "Pc chamber")
    assert b2.data[100000] == pytest.approx(pc.data[100000] * 3 + 1, rel=1e-5)
    # recalc keeps colour
    col = b2.color
    win.recalc_formula(b2)
    assert next(c for c in win.channels if c.name == "B").color == col
    # deleting A2 takes B with it (asked first; answered by the test)
    assert win.delete_calc([new_a], ask=False)
    assert not [c for c in win.channels if c.calculated]


def test_save_with_file_and_reopen(app, win, monkeypatch, tmp_path):
    from magd_view.calc import formula as F
    a = F.compute("dP", "bar", "[P tank LOX] - [Pc chamber]", win.channels)
    win.add_calc([a])
    win.save_calcs()
    path = win.path
    assert os.path.exists(path + ".magd.json")
    win.load_now(path)
    pump(app)
    names = [c.name for c in win.channels]
    assert "dP" in names and next(c for c in win.channels if c.name == "dP").kind == "formula"
    # export and import a set
    p = os.path.join(tmp_path, "s.magdcalc.json")
    from magd_view.calc import store
    store.export_set(p, win.channels)
    win.delete_calc([c for c in win.channels if c.calculated], ask=False)
    made, skipped = win.import_calc_set(p)
    assert [m.name for m in made] == ["dP"] and not skipped


def test_script_panel_runs_example(app, win):
    import glob
    from magd_view.ui import script_panel as sp
    win.toggle_script_panel(True)
    pump(app)
    assert win.script.isVisible() and win.a_script.isChecked()
    ex = [p for p in glob.glob(os.path.join(sp.EXAMPLES, "*.py")) if p.endswith("thrust_vs_pc.py")][0]
    assert win.script.open_script(ex)
    win.plot.set_cursors(5.0, 13.0)
    assert win.script.run_script()                            # examples are trusted: no question
    win.script.wait()
    pump(app)
    out = win.script.output.toPlainText()
    assert "Thrust per bar of Pc" in out and "Added channel: Thrust smooth (kN)" in out, out
    sm = next(c for c in win.channels if c.name == "Thrust smooth")
    assert sm.kind == "script" and win.panel.items[sm.key].text(0) == "py Thrust smooth"
    assert len(win.figures) == 1 and win.figures[0].windowTitle().startswith("Thrust vs chamber pressure")
    # run again: replaces its own channel
    n = len(win.channels)
    win.script.run_script()
    win.script.wait()
    pump(app)
    assert len(win.channels) == n and "replaced the earlier one" in win.script.output.toPlainText()
    # figure CSV export
    from magd_view.ui.figure_window import write_csv
    rows = write_csv(os.path.join(os.path.dirname(win.path), "fig.csv"), win.figures[0].fig)
    assert rows > 1000


def test_script_error_marks_line_and_adds_nothing(app, win):
    win.script.editor.setPlainText('add_channel("X", [1, 2], dt=1)\nraise ValueError("bad value")\n')
    win.script.origin = "typed"
    n = len(win.channels)
    win.script.run_script()
    win.script.wait()
    pump(app)
    assert "Line 2: ValueError: bad value" in win.script.output.toPlainText()
    assert len(win.channels) == n
    assert win.script.editor.textCursor().blockNumber() == 1


def test_untrusted_file_asks_first(app, win, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings
    from magd_view.ui import script_panel as sp
    monkeypatch.setattr(sp, "SETTINGS", ("Mag-D", "Mag-D View tests"))   # leave your own list alone
    QSettings(*sp.SETTINGS).remove("scripts/trusted")
    p = tmp_path / "from_colleague.py"
    p.write_text('add_channel("Theirs", [1, 2, 3], dt=1)\n', encoding="utf-8")
    win.script.open_script(str(p))
    asked = []

    def cancel(self):
        asked.append(1)
        return sp.QDialog.Rejected
    monkeypatch.setattr(sp.TrustDialog, "exec", cancel)
    assert not win.script.run_script()
    assert asked and "isn't trusted" in win.script.output.toPlainText()
    assert not [c for c in win.channels if c.name == "Theirs"]

    def trust_it(self):
        self.choice = "trust"
        return sp.QDialog.Accepted
    monkeypatch.setattr(sp.TrustDialog, "exec", trust_it)
    assert win.script.run_script()
    win.script.wait()
    pump(app)
    assert [c for c in win.channels if c.name == "Theirs"]
    asked.clear()
    monkeypatch.setattr(sp.TrustDialog, "exec", cancel)
    win.script.run_script()                                   # trusted now: no question
    win.script.wait()
    assert not asked
    QSettings(*sp.SETTINGS).remove("scripts/trusted")


def test_script_stop_button(app, win):
    import time
    win.script.editor.setPlainText("while True:\n    pass\n")
    win.script.origin = "typed"
    win.script.run_script()
    time.sleep(0.2)
    pump(app)
    assert win.script.b_stop.isEnabled()
    win.script.stop()
    win.script.wait(5000)
    pump(app)
    assert not win.script.running() and "Stopped." in win.script.output.toPlainText()

"""0.6.0: the DATA | CAD switch, and the CAD section's 2D, PCB and schematic screens."""
import os
import shutil
import pytest
from conftest import sample

pytest.importorskip("pyvista")
pytest.importorskip("gerbonara")
FIX = os.path.join(os.path.dirname(__file__), "cad_fixtures")


def pump(app, n=8):
    for _ in range(n):
        app.processEvents()


def wait_loaded(app, cad, secs=60):
    import time
    import shiboken6
    t = time.time()
    while time.time() - t < secs:
        pump(app, 3)
        jobs = getattr(cad, "_jobs", [])
        if not any(shiboken6.isValid(j[0]) and j[0].isRunning() for j in jobs):
            break
        time.sleep(0.05)
    pump(app, 20)


@pytest.fixture
def win(app, monkeypatch, tmp_path):
    from PySide6.QtCore import QSettings
    from magd_view.ui import theme
    from magd_view.ui.main_window import MainWindow
    monkeypatch.setattr(theme, "save_theme", lambda name: None)
    QSettings().setValue("cad/recent", [])
    w = MainWindow()
    w.resize(1400, 800)
    w.show()
    pump(app)
    yield w
    if w.sections.cad is not None:
        w.sections.cad.close_all()
    w.set_theme("dark")
    w.close()
    QSettings().setValue("cad/recent", [])


def visible_menus(w):
    return [a.text().replace("&", "") for a in w.menuBar().actions() if a.isVisible()]


def test_switch_hides_data_and_comes_back(app, win):
    w = win
    w.load_now(sample("HF-SAMPLE.tdms"))
    pump(app)
    s = w.sections
    assert s.cad is None                       # CAD libraries not loaded yet
    assert "CAD" not in visible_menus(w) and "Measure" in visible_menus(w)
    enabled_before = w.a_csv.isEnabled()
    s.show(1)
    pump(app)
    assert s.cad is not None and s.stack.currentWidget() is s.cad
    assert visible_menus(w) == ["View", "CAD", "Help"]
    assert not w.a_csv.isEnabled() and not w.a_open.isEnabled()
    assert s.a_copen.isEnabled()
    assert not w.statusBar().isVisible()
    s.show(0)
    pump(app)
    assert "Measure" in visible_menus(w) and "CAD" not in visible_menus(w)
    assert w.a_csv.isEnabled() == enabled_before and w.a_open.isEnabled()
    assert w.channels                          # data untouched


def test_theme_follows_into_cad(app, win):
    from magd_view.ui import theme
    win.sections.show(1)
    pump(app)
    for name in ("light", "medium", "dark"):
        win.set_theme(name)
        pump(app)
        assert theme.NAME == name


def test_drawing_board_and_schematic_open(app, win, tmp_path):
    import ezdxf
    doc = ezdxf.new("R2018", units=4)
    doc.layers.add("OUTLINE")
    doc.modelspace().add_lwpolyline([(0, 0), (80, 0), (80, 40), (0, 40)], close=True, dxfattribs={"layer": "OUTLINE"})
    dxf = tmp_path / "plate.dxf"
    doc.saveas(dxf)
    board = tmp_path / "tiny.kicad_pcb"
    shutil.copy(os.path.join(FIX, "tiny.kicad_pcb"), board)
    sch = tmp_path / "tiny.kicad_sch"
    shutil.copy(os.path.join(FIX, "tiny.kicad_sch"), sch)
    w = win
    w.sections.show(1)
    cad = w.sections.cad
    cad.open_path(str(dxf))
    wait_loaded(app, cad)
    assert cad.tabs.count() == 1
    v = cad.tabs.currentWidget()
    assert type(v).__name__ == "DrawingViewer" and v.layers.count() >= 1
    cad.open_path(str(sch))
    wait_loaded(app, cad)
    sv = cad.tabs.currentWidget()
    assert type(sv).__name__ == "SchematicViewer" and sv.sheets and sv.sheets[0][1]["symbols"][0]["ref"] == "R1"
    cad.open_path(str(board))
    wait_loaded(app, cad)
    pv_ = cad.tabs.currentWidget()
    assert type(pv_).__name__ == "PcbViewer"
    assert pv_.asm.parts[1].props["Reference"] == "R1" and pv_.asm.parts[1].props["MPN"] == "RC0805FR-0710KL"
    assert pv_.mode.buttons[2].isEnabled()          # schematic beside the board
    assert "40.00 × 20.00" in cad.st.text()
    pv_._side(1); pv_._look(1); pump(app)
    assert cad.tabs.count() == 3
    # same file again: switches to its tab, no second tab
    cad.open_path(str(dxf)); pump(app)
    assert cad.tabs.count() == 3 and cad.tabs.currentIndex() == 0
    recent = cad._recent()
    assert str(board) in recent and str(dxf) in recent


def test_refuses_native_cad_with_advice(app, win, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    said = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: said.append(a[2]))
    p = tmp_path / "pump.SLDPRT"
    p.write_bytes(b"x")
    win.sections.show(1)
    win.sections.cad.open_path(str(p))
    assert win.sections.cad.tabs.count() == 0 and "STEP" in said[0]


def test_cad_file_given_to_open_goes_to_cad(app, win, tmp_path, monkeypatch):
    opened = []
    win.sections.show(1)
    monkeypatch.setattr(win.sections.cad, "open_path", lambda p: opened.append(p))
    win.sections.show(0)
    win.open_file(str(tmp_path / "x.step"))
    assert opened and win.sections.mode == 1


def test_hover_card_puts_part_numbers_first():
    from magd_view.cad.ui.view3d import hover_keys
    props = {"Reference": "U3", "Value": "LM317", "Footprint": "TO-220", "MPN": "LM317T", "Manufacturer": "TI",
             "Datasheet": "~", "Side": "top", "Position": "X 1 Y 2 mm", "Sheetfile": "a.kicad_sch"}
    k = hover_keys(props)
    assert k[:3] == ["Value", "MPN", "Manufacturer"] and "Footprint" in k and "Datasheet" not in k and "Sheetfile" not in k


def test_3d_hover_finds_the_part(app, win, tmp_path):
    pytest.importorskip("OCP")
    from test_cad_readers import _step_box
    p = tmp_path / "lid.step"
    _step_box(p, 40, 30, 10, colour=(0.8, 0.2, 0.2))
    win.sections.show(1)
    cad = win.sections.cad
    cad.open_path(str(p))
    wait_loaded(app, cad)
    v = cad.tabs.currentWidget().v3
    w, h = v.plotter.interactor.width(), v.plotter.interactor.height()
    v.plotter.ren_win.SetSize(w, h)      # the off-screen test platform gives the 3D window no size of its own
    v.view("top"); pump(app)
    idx, pos = v._pick((w // 2, h // 2))
    assert idx is not None and v.asm.parts[idx].name == "Lid"
    v._hover_pos = (w // 2, h // 2); v._do_hover(); pump(app)
    assert v.hover.isVisible() and "Lid" in v.hover.text()
    v._zoom(0.25); pump(app)
    idx2, _ = v._pick((2, 2))          # empty corner: nothing
    assert idx2 is None

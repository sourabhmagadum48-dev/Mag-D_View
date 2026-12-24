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


def test_clicking_data_button_goes_back(app, win, monkeypatch):
    """0.6.0 bug: entering CAD disabled the switch itself, so DATA couldn't be clicked."""
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMessageBox
    s = win.sections
    asked = []
    def yes(box):
        asked.append(box.text()); return QMessageBox.Yes
    monkeypatch.setattr(QMessageBox, "exec", yes)
    for _ in range(3):
        QTest.mouseClick(s.switch.buttons[1], Qt.LeftButton); pump(app)
        assert s.mode == 1 and s.stack.currentWidget() is s.cad
        assert s.switch.buttons[0].isEnabled() and s.switch.isEnabled()
        QTest.mouseClick(s.switch.buttons[0], Qt.LeftButton); pump(app)
        assert s.mode == 0 and s.stack.currentIndex() == 0
    assert asked[:2] == ["Switch to the CAD section?", "Switch to the Data section?"]


def test_cancel_keeps_section(app, win, monkeypatch):
    """Switching asks first; Cancel leaves you where you were with the right button lit."""
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMessageBox
    s = win.sections
    monkeypatch.setattr(QMessageBox, "exec", lambda box: QMessageBox.Cancel)
    QTest.mouseClick(s.switch.buttons[1], Qt.LeftButton); pump(app)
    assert s.mode == 0 and s.switch.buttons[0].isChecked() and not s.switch.buttons[1].isChecked()
    win.sections.show(1); pump(app)
    QTest.mouseClick(s.switch.buttons[0], Qt.LeftButton); pump(app)
    assert s.mode == 1 and s.switch.buttons[1].isChecked()


def test_open_files_listed_at_side(app, win):
    s = win.sections
    s.show(1); pump(app)
    cad = s.cad
    assert cad.tabs.tabBar().isHidden()
    for n in ("tiny.kicad_pcb", "tiny.kicad_sch"):
        p = os.path.join(FIX, n)
        if os.path.exists(p):
            cad.open_path(p)
    for _ in range(80):
        pump(app)
    assert cad.open_list.count() == cad.tabs.count()
    assert cad.tabs.count() == 2
    if cad.tabs.count() >= 2:
        cad.open_list.setCurrentRow(0); pump(app)
        assert cad.tabs.currentIndex() == 0
        cad.close_tab(0); pump(app)
        assert cad.open_list.count() == cad.tabs.count()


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


def test_measure_with_real_clicks(app, win, tmp_path):
    """0.6.0 bug: the camera style swallowed VTK's button release, so MEASURE never got a point."""
    import time, trimesh
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt, QPoint
    p = tmp_path / "block.stl"
    trimesh.creation.box(extents=(40, 30, 20)).export(p)
    s = win.sections; s.show(1); pump(app)
    s.cad.open_path(str(p))
    t0 = time.time()
    while time.time() - t0 < 60:
        pump(app); v = s.cad.tabs.currentWidget()
        if v is not None and getattr(getattr(v, "v3", None), "asm", None) is not None:
            break
    v3 = s.cad.tabs.currentWidget().v3
    for _ in range(20): pump(app)
    QTest.mouseClick(v3.b_measure, Qt.LeftButton); pump(app)
    iw = v3.plotter.interactor; W, H = iw.width(), iw.height()
    for fx, fy in ((0.47, 0.5), (0.53, 0.5)):
        q = QPoint(int(W * fx), int(H * fy))
        QTest.mousePress(iw, Qt.LeftButton, Qt.NoModifier, q); pump(app)
        QTest.mouseRelease(iw, Qt.LeftButton, Qt.NoModifier, q); pump(app); pump(app)
    assert len(v3.measure_pts) == 2


def test_files_opened_in_background_are_framed(app, win):
    """0.6.0 bug: a file that finished loading in a hidden tab was fitted at zero size and showed a blank canvas."""
    import time
    from magd_view.cad.ui.view2d import ZoomView
    s = win.sections; s.show(1); pump(app)
    for n in ("tiny.kicad_pcb", "tiny.kicad_sch"):
        s.cad.open_path(os.path.join(FIX, n))
    t0 = time.time()
    while time.time() - t0 < 30: pump(app)
    for i in range(s.cad.tabs.count()):
        s.cad.open_list.setCurrentRow(i)
        for _ in range(30): pump(app)
        for v in s.cad.tabs.widget(i).findChildren(ZoomView):
            if not v.isVisible() or v.scene().itemsBoundingRect().isEmpty():
                continue
            seen = v.mapToScene(v.viewport().rect()).boundingRect()
            r = v.scene().itemsBoundingRect()
            assert seen.intersects(r) and seen.width() < r.width() * 3, (i, seen, r)


def test_theme_switch_on_toolbar_in_both_sections(app, win):
    """He couldn't find the theme option: a LIGHT | MEDIUM | DARK switch now sits on the toolbar in Data and CAD."""
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt
    from magd_view.ui import theme
    s = win.sections
    names = list(theme.THEMES)
    for mode in (0, 1):
        s.show(mode); pump(app)
        assert s.theme_switch.isVisible() and s.theme_switch.isEnabled()
        for i, n in enumerate(names):
            QTest.mouseClick(s.theme_switch.buttons[i], Qt.LeftButton); pump(app)
            assert theme.NAME == n
        before = theme.NAME
        win.activateWindow(); win.raise_(); pump(app)
        QTest.keyClick(app.focusWidget() or win, Qt.Key_T, Qt.ControlModifier | Qt.ShiftModifier); pump(app)
        assert theme.NAME != before and s.theme_switch.buttons[names.index(theme.NAME)].isChecked()
        assert win.a_theme.isEnabled() and all(a.isEnabled() for a in win.a_themes.values())


def test_add_file_goto_and_double_click(app, win, tmp_path):
    """0.6.1: a second file joins the view; GO TO lists groups; double-click zooms to a part."""
    import time, trimesh
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt, QPoint
    a, b = tmp_path / "case.stl", tmp_path / "insert.stl"
    trimesh.creation.box(extents=(80, 50, 4)).export(a)
    trimesh.creation.box(extents=(20, 10, 6)).apply_translation((0, 0, 8)).export(b)
    s = win.sections; s.show(1); pump(app)
    s.cad.open_path(str(a))
    t0 = time.time()
    while time.time() - t0 < 60:
        pump(app); v = s.cad.tabs.currentWidget()
        if v is not None and getattr(getattr(v, "v3", None), "asm", None) is not None:
            break
    v3 = s.cad.tabs.currentWidget().v3
    v3.add_file(str(b)); pump(app)
    assert len(v3.asm.parts) == 2 and v3.c_goto.count() >= 3
    d0 = v3.plotter.camera.distance
    iw = v3.plotter.interactor
    QTest.mouseDClick(iw, Qt.LeftButton, Qt.NoModifier, QPoint(iw.width() // 2, iw.height() // 2)); pump(app); pump(app)
    assert v3.plotter.camera.distance < d0


def test_board_replaces_stand_ins_in_case(app, win):
    """0.6.2: adding a KiCad board to a case that has its own simple PCB places the board there and hides the
    stand-in blocks named like the board's parts."""
    import numpy as np, pyvista as pv
    from magd_view.cad.model import Part, Assembly
    from magd_view.cad.ui.view3d import Viewer3D
    def box(b, rgb):
        m = pv.Box(bounds=b).triangulate(); m.cell_data["rgb"] = np.tile(np.array(rgb, np.uint8), (m.n_cells, 1)); return m
    case = Assembly("case", [Part("base", box((0, 120, 0, 80, 0, 3), (51, 64, 76))),
                             Part("PCB", box((200, 250, 300, 330, 10, 11.6), (40, 120, 80))),
                             Part("R1", box((210, 214, 310, 312, 11.6, 13), (150, 150, 155)))], "STEP")
    v = Viewer3D(); v.resize(900, 600); v.show(); pump(app)
    v.set_assembly(case); pump(app)
    v.add_file(os.path.join(FIX, "tiny.kicad_pcb")); pump(app)
    assert not any(a.GetVisibility() for i in (1, 2) for a in v.actors[i])        # case PCB and R1 stand-in hidden
    board = next(i for i, p in enumerate(v.asm.parts) if p.name == "Board")
    bb = v.asm.parts[board].mesh.bounds
    assert abs(bb[4] - 10) < 0.01 and abs((bb[0] + bb[1]) / 2 - 225) < 0.5 and abs((bb[2] + bb[3]) / 2 - 315) < 0.5
    v.close_view()

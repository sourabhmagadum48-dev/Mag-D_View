"""0.5.1: light, medium and dark looks for every window."""
import pytest
from conftest import sample


def pump(app, n=6):
    for _ in range(n):
        app.processEvents()


@pytest.fixture
def win(app, monkeypatch):
    from magd_view.ui import theme
    from magd_view.ui.main_window import MainWindow
    monkeypatch.setattr(theme, "save_theme", lambda name: None)   # keep the real settings alone
    w = MainWindow()
    w.resize(1400, 800)
    w.show()
    w.load_now(sample("HF-SAMPLE.tdms"))
    pump(app)
    yield w
    w.set_theme("dark")
    w.close()


def test_palettes_complete_and_shared():
    from magd_view.ui import palettes as P
    assert P.THEMES == ("light", "medium", "dark") and P.DEFAULT == "dark"
    keys = set(P.PALETTES["dark"])
    for name in P.THEMES:
        assert set(P.PALETTES[name]) == keys
        assert len(P.TRACES[name]) == len(P.TRACES["dark"])
        assert set(P.SYNTAX[name]) == set(P.SYNTAX["dark"])
    assert [P.next_theme(n) for n in ("light", "medium", "dark", "nonsense")] == ["medium", "dark", "light", "light"]


def lum(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def test_medium_sits_between_light_and_dark():
    from magd_view.ui.palettes import PALETTES
    for key in ("BG", "PANEL", "PANEL2"):
        assert lum(PALETTES["dark"][key]) < lum(PALETTES["medium"][key]) < lum(PALETTES["light"][key])
    m = PALETTES["medium"]
    assert lum(m["TEXT"]) - lum(m["BG"]) > 150                    # text stays easy to read


def test_medium_everywhere(app, win):
    from magd_view.calc import formula as F
    from magd_view.ui import theme
    from magd_view.ui.palettes import PALETTES, SYNTAX, TRACES
    # a calculated channel, the script panel and a script plot window, then switch
    win.add_calc([F.compute("dP", "bar", "[P tank LOX] - [Pc chamber]", win.channels)])
    win.toggle_script_panel(True)
    win.script.editor.setPlainText('fig = figure("XY")\nfig.plot([1, 2, 3], [3, 1, 2])\n')
    win.script.origin = "typed"
    win.script.run_script()
    win.script.wait()
    pump(app)
    fig = win.figures[0]
    win.a_medium.trigger()
    pump(app)
    m = PALETTES["medium"]
    assert theme.NAME == "medium" and win.a_medium.isChecked()
    assert app.styleSheet() == theme.QSS and m["PANEL"] in theme.QSS
    assert win.plot.glw.backgroundBrush().color().name() == m["BG"]
    stock = win.channels[0]
    s = win.plot.strip_index_of(stock.key)
    assert stock.color in TRACES["medium"]
    assert win.plot.strips[s].curves[stock.key].opts["pen"].color().name() == stock.color.lower()
    assert win.script.editor.hl.rules[0][1].foreground().color().name() == SYNTAX["medium"]["keyword"]
    assert fig.pw.backgroundBrush().color().name() == m["BG"]
    pen = fig.series[0][0].opts["pen"]
    assert pen.color().name() == TRACES["medium"][1]
    # a dialog opened now uses the medium colours too
    from magd_view.ui.formula_dialog import FormulaDialog
    d = FormulaDialog(win.channels, parent=win)
    d.text.setPlainText("[Thrust] * 2")
    d.run_check()
    assert m["OK"] in d.check_line.styleSheet()
    assert d.preview.backgroundBrush().color().name() == m["BG"]
    win.set_theme("light")
    pump(app)
    assert fig.pw.backgroundBrush().color().name() == "#ffffff"
    assert win.script.editor.hl.rules[0][1].foreground().color().name() == SYNTAX["light"]["keyword"]


def test_medium_remembered(app, monkeypatch):
    from magd_view.ui import theme
    from magd_view.ui.main_window import MainWindow
    store = {}
    monkeypatch.setattr(theme, "save_theme", lambda name: store.update(theme=name))
    monkeypatch.setattr(theme, "saved_theme", lambda: store.get("theme", "dark"))
    w = MainWindow()
    w.set_theme("medium")
    assert theme.saved_theme() == "medium"
    w.set_theme("dark")
    w.close()

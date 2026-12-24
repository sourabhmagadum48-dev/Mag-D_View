"""0.4.7: dark or light theme, plot only (F11, F2, Esc), overview channel, axis numbers."""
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
    w.resize(1600, 1000)
    w.show()
    w.load_now(sample("HF-SAMPLE.tdms"))
    pump(app)
    yield w
    w.set_theme("dark")
    w.close()


def texts(menu):
    return [a.text() for a in menu.actions() if a.text()]


def test_theme_switch(app, win):
    from magd_view.ui import theme
    view = win.menuBar().actions()[2].menu()
    sub = {a.text(): a.menu() for a in view.actions() if a.menu()}["Theme"]
    assert texts(sub)[:3] == ["Light", "Slate", "Dark"] and win.a_dark.isChecked()   # 0.7: Medium shows as Slate
    assert win.a_theme.shortcut().toString() == "Ctrl+Shift+T"
    mine = win.channels[1]
    win.panel.set_color([mine], "#123456")            # picked by hand: stays
    stock = win.channels[0]
    k = theme.trace_index(stock.color)
    win.a_theme.trigger()
    pump(app)
    assert theme.NAME == "light" and win.a_light.isChecked()
    light_bg = theme.PALETTES["light"]["BG"]
    assert app.styleSheet() == theme.QSS and theme.PALETTES["light"]["PANEL"] in theme.QSS
    assert stock.color == theme.TRACES["light"][k] and mine.color == "#123456"
    s = win.plot.strip_index_of(stock.key)
    assert win.plot.strips[s].curves[stock.key].opts["pen"].color().name() == stock.color.lower()
    assert win.plot.glw.backgroundBrush().color().name() == light_bg
    win.a_theme.trigger()                             # light -> medium -> dark
    pump(app)
    assert theme.NAME == "medium" and win.a_medium.isChecked()
    win.a_theme.trigger()
    pump(app)
    assert theme.NAME == "dark" and stock.color == theme.TRACES["dark"][k] and mine.color == "#123456"


def test_theme_saved_for_next_start(app, monkeypatch):
    from magd_view.ui import theme
    store = {}
    monkeypatch.setattr(theme, "save_theme", lambda name: store.update(theme=name))
    monkeypatch.setattr(theme, "saved_theme", lambda: store.get("theme", "dark"))
    from magd_view.ui.main_window import MainWindow
    w = MainWindow()
    w.set_theme("light")
    assert theme.saved_theme() == "light"
    w.set_theme("dark")
    assert theme.saved_theme() == "dark"
    w.close()


def test_plot_only_peek_and_back(app, win):
    w = win
    assert w.a_plotonly.shortcut().toString() == "F11" and w.a_peek.shortcut().toString() == "F2"
    assert w.a_chlist.shortcut().toString() == "Ctrl+B"
    w.a_plotonly.trigger()
    pump(app)
    assert not w.panel.isVisible() and not w.readout.isVisible() and not w.toolbar.isVisible()
    assert w.hint.isVisible() and "F2" in w.hint.text()
    w.a_peek.trigger()                                  # F2: channels over the plot
    pump(app)
    assert w._peek and w.panel.isVisible() and w.panel.parent() is w.plot
    w.panel.hide_all()                                  # a quick change while peeking
    pump(app)
    assert w.plot.strips == []
    w.panel.show_all()
    pump(app)
    w.escape()                                          # Esc: channels away, still plot only
    pump(app)
    assert not w._peek and not w.panel.isVisible() and w.panel.parent() is w.split
    assert w._plot_only is not None
    w.plot.set_measure(0, 5.0, 1.0)
    w.escape()                                          # Esc: the measure box goes first
    assert w.plot.measure is None and w._plot_only is not None
    w.escape()                                          # Esc: back to the view as it was
    pump(app)
    assert w._plot_only is None and not w.a_plotonly.isChecked()
    assert w.panel.isVisible() and w.readout.isVisible() and w.toolbar.isVisible()
    assert not w.hint.isVisible() and w.split.widget(0) is w.panel


def test_channel_list_shortcut(app, win):
    win.a_chlist.trigger()
    pump(app)
    assert not win.panel.isVisible() and win.readout.isVisible()
    win.a_chlist.trigger()
    pump(app)
    assert win.panel.isVisible()


def test_overview_picker(app, win):
    p = win.plot
    pick = p.ov.pick
    assert pick.count() == len([c for c in win.channels if c.visible])
    assert p.ov.ch is win.channels[0]                  # first shown by default
    third = win.channels[2]
    pick.setCurrentIndex(2)
    pick.activated.emit(2)
    assert p.ov.ch is third and p.ov_key == third.key
    from PySide6.QtCore import Qt
    win.panel.items[win.channels[1].key].setCheckState(0, Qt.Unchecked)
    pump(app)
    assert p.ov.ch is third and pick.currentText().startswith(third.name)   # stays while others change
    win.panel.hide_channels([third])
    pump(app)
    assert p.ov.ch is win.channels[0]                  # its channel unticked: first shown
    win.panel.show_in_overview(third)                  # right-click > Show in overview ticks it again
    pump(app)
    assert third.visible and p.ov.ch is third


def test_axis_numbers_as_in_file(app, win):
    for s in win.plot.strips:
        assert s.plot.getAxis("left").autoSIPrefix is False

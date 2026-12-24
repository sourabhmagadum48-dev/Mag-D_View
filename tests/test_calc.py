"""Formula channels, time bases, saving and the script runner (no windows)."""
import json
import threading
import time

import numpy as np
import pytest

from magd_view.calc import formula as F
from magd_view.calc import script as S
from magd_view.calc import store
from magd_view.calc import timebase as tb
from magd_view.model.channel import Channel


def chans():
    n = 100_001
    lox = Channel("P tank LOX", "Feed", "bar", 0.0, 1e-4, np.linspace(0, 10, n).astype(np.float32))
    pc = Channel("Pc chamber", "HotFire", "bar", 0.0, 1e-4, np.ones(n, np.float32))
    thrust = Channel("Thrust", "HotFire", "kN", 0.0, 1e-4, np.full(n, 2.0, np.float32))
    tinj = Channel("T injector", "Thermal", "C", 0.5, 1e-3, np.arange(9001, dtype=np.float32))
    return [lox, pc, thrust, tinj]


def test_basic_formula():
    c = chans()
    ch = F.compute("dP feed", "bar", "[P tank LOX] - [Pc chamber]", c)
    assert ch.kind == "formula" and ch.group == "Calculated" and ch.n == 100_001
    assert ch.data.dtype == np.float32
    assert ch.data[0] == pytest.approx(-1.0) and ch.data[-1] == pytest.approx(9.0)
    assert ch.calc["inputs"] == ["Feed/P tank LOX", "HotFire/Pc chamber"]


def test_bare_names_constants_and_functions():
    c = chans()
    assert F.compute("N", "kN", "Thrust * 1000 / g0", c).data[5] == pytest.approx(2000 / 9.80665, rel=1e-6)
    assert F.compute("m", "", "max([Pc chamber], 3) + abs(-2) + sqrt(16)", c).data[0] == pytest.approx(9)
    w = F.compute("w", "", "where([P tank LOX] > 5, 1, 0)", c).data
    assert w[0] == 0 and w[-1] == 1
    assert F.compute("cmp", "", "1 < [P tank LOX] < 2", c).data[15000] == 1


def test_time_functions():
    c = chans()
    integ = F.compute("I", "", "integ(Thrust)", c).data
    assert integ[-1] == pytest.approx(20.0, rel=1e-5)            # 2 kN for 10 s
    d = F.compute("D", "", "deriv([P tank LOX])", c).data
    assert d[50000] == pytest.approx(1.0, rel=1e-2)              # 1 bar per second
    tare = F.compute("T", "", "tare([P tank LOX], 1)", c).data
    assert tare[0] == pytest.approx(-0.5, abs=1e-3)
    sm = F.compute("S", "", "smooth([P tank LOX], 0.01)", c).data
    assert sm[50000] == pytest.approx(5.0, abs=1e-3)
    sh = F.compute("H", "", "shift([P tank LOX], 0.0002)", c).data
    assert np.isnan(sh[:2]).all() and sh[2] == pytest.approx(0.0)


def test_mixed_rates_and_overlap():
    c = chans()
    p, pl = F.check("[T injector] + [Pc chamber]", c)
    assert pl.grid.dt == pytest.approx(1e-4)                  # fastest input
    assert pl.grid.t0 == pytest.approx(0.5)                   # T injector starts at 0.5 s
    assert pl.grid.t_end == pytest.approx(9.5)                # and ends at 9.5 s
    assert pl.resampled == ["T injector"]
    assert "interpolated" in pl.summary()
    ch = F.compute("x", "", "[T injector] + 0 * [Pc chamber]", c)
    assert ch.data[5] == pytest.approx(0.5, abs=1e-4)          # halfway between 0 and 1
    slow = F.compute("y", "", "[T injector] + [Pc chamber]", c, "slowest")
    assert slow.dt == pytest.approx(1e-3) and slow.data[1] == pytest.approx(2.0)
    fixed = F.compute("z", "", "[P tank LOX]", c, {"rate": 100})
    assert fixed.dt == pytest.approx(0.01) and fixed.n == 1001
    same = F.compute("s", "", "[Pc chamber]", c, {"channel": "T injector"})
    assert same.dt == pytest.approx(1e-3) and same.t0 == pytest.approx(0.5)


@pytest.mark.parametrize("bad, words", [
    ("__import__('os').system('x')", "Unknown function"),
    ("[P tank LOX].real", "dots"),
    ("open('f')", "Unknown function"),
    ("lambda: 1", "lambda"),
    ("[Nope] * 2", "Unknown channel [Nope]"),
    ("smooth([Pc chamber])", "smooth needs 2"),
    ("[Pc chamber] +", "isn't complete"),
    ("'text' + [Pc chamber]", "Only numbers"),
    ("5 * 2", "at least one channel"),
    ("[Pc chamber] and Thrust", "and / or"),
    ("smooth([Pc chamber], Thrust)", "must be a number"),
    ("", "Type a formula"),
])
def test_formula_errors(bad, words):
    with pytest.raises(F.FormulaError) as e:
        F.compute("x", "", bad, chans())
    assert words in str(e.value)


def test_same_name_in_two_groups():
    c = chans() + [Channel("Thrust", "Backup", "kN", 0.0, 1e-4, np.zeros(100_001, np.float32))]
    with pytest.raises(F.FormulaError, match="Two channels are called Thrust"):
        F.compute("x", "", "[Thrust] * 2", c)
    assert F.compute("x", "", "[Backup/Thrust] + 1", c).data[0] == 1


def test_dependencies_and_recompute():
    c = chans()
    a = F.compute("A", "", "[Pc chamber] * 2", c)
    b = F.compute("B", "", "[A] + 1", c + [a])
    assert F.depends_on(b, a.key, c + [a, b]) and not F.depends_on(a, b.key, c + [a, b])
    assert b not in F.usable_inputs(c + [a, b], a.key)        # no loops when editing A
    a.color, a.strip = "#123456", 3
    again = F.recompute(a, c + [a, b])
    assert again.color == "#123456" and again.strip == 3


def test_timebase_on_grid_is_sliced():
    c = chans()
    g = tb.make_grid([c[0], c[3]])
    assert tb.on_grid(c[0], g) and not tb.on_grid(c[3], g)
    v = tb.sample(c[0], g)
    assert v[0] == pytest.approx(c[0].data[5000])


def test_store_with_file_keeps_markers(tmp_path):
    from magd_view.model import marks
    data = tmp_path / "run.tdms"
    data.write_bytes(b"")
    marks.save_marks(str(data), [marks.Marker(1.0, "ign")], [])
    c = chans()
    f1 = F.compute("dP", "bar", "[P tank LOX] - [Pc chamber]", c)
    f1.color = "#abcdef"
    store.save_with_file(str(data), c + [f1])
    doc = json.loads((tmp_path / "run.tdms.magd.json").read_text())
    assert doc["markers"][0]["label"] == "ign" and doc["calculations"][0]["name"] == "dP"
    marks.save_marks(str(data), [], [])                       # markers saved again keep the formulas
    items = store.load_with_file(str(data))
    assert items[0]["formula"] == "[P tank LOX] - [Pc chamber]"
    made, skipped = store.rebuild(items, c)
    assert [m.name for m in made] == ["dP"] and made[0].color == "#abcdef" and not skipped


def test_calc_set_round_trip_and_missing_channel(tmp_path):
    c = chans()
    a = F.compute("A", "", "[Pc chamber] * 2", c)
    b = F.compute("B", "", "[A] + Thrust", c + [a], "slowest")
    p = store.export_set(str(tmp_path / "set"), c + [a, b])
    assert p.endswith(".magdcalc.json")
    items = store.import_set(p)
    made, skipped = store.rebuild(items, c)
    assert [m.name for m in made] == ["A", "B"] and made[1].calc["timebase"] == "slowest"
    made, skipped = store.rebuild(items, [c[0]])               # no Pc chamber in this test
    assert not made and skipped[0][0] == "A" and "Unknown channel" in skipped[0][1]
    with pytest.raises(ValueError):
        (tmp_path / "x.json").write_text("{}")
        store.import_set(str(tmp_path / "x.json"))


# ----- scripts
def test_script_api():
    c = chans()
    code = '''
th, pc = ch["Thrust"], ch["Pc chamber"]
t, F, P = align(th.between(C1, C2), ch["T injector"].between(C1, C2))
print(len(t), round(float(F.mean()), 3), th.unit, "Thrust" in ch, len(ch.names()))
fig = figure("XY")
fig.scatter(P, F, name="dots", x="T (C)", y="kN")
fig.plot(P)
add_channel("Twice", th.y * 2, like=th)
add_channel("Slow", np.zeros(10), dt=0.5, t0=1, unit="bar", strip=2)
'''
    r = S.run(code, c, cursors=(1.0, 2.0), view=(0, 10))
    assert not r.error, r.error
    assert r.output[0].split()[:5] == ["10001", "2.0", "kN", "True", "4"]
    assert [x.name for x in r.channels] == ["Twice", "Slow"]
    assert r.channels[0].dt == pytest.approx(1e-4) and r.channels[0].unit == "kN"
    assert r.channels[1].strip == 2 and r.channels[1].t0 == 1
    f = r.figures[0]
    assert f.title == "XY" and f.xlabel == "T (C)" and len(f.items) == 2 and f.items[0]["kind"] == "dots"


def test_script_cannot_change_data_and_failures_add_nothing():
    c = chans()
    before = c[1].data.copy()
    r = S.run('add_channel("A", [1, 2], dt=1)\nch["Pc chamber"].y[0] = 99', c)
    assert "read-only" in r.error and r.error_line == 2 and r.channels == []
    assert np.array_equal(c[1].data, before)
    r = S.run("x = 1\ny = 1 / 0", c)
    assert r.error.startswith("Line 2: ZeroDivisionError") and r.error_line == 2
    r = S.run("def f(:\n  pass", c)
    assert r.error_line == 1
    r = S.run('add_channel("Thrust", [1], dt=1)', c)
    assert "already a channel called Thrust" in r.error
    r = S.run('ch["nope"]', c)
    assert "Unknown channel" in r.error


def test_script_data_range():
    c = chans()
    r = S.run('print(ch["Thrust"].n, ch["Thrust"].t0)', c, cursors=(2.0, 3.0), data_range="cursors")
    assert r.output[0].split() == ["10001", "2.0"]
    r = S.run('print(ch["Thrust"].n)', c, view=(0.0, 1.0), data_range="view")
    assert r.output[0].strip() == "10001"


def test_script_rerun_may_reuse_its_own_names():
    c = chans()
    r1 = S.run('add_channel("Mine", [1, 2, 3], dt=1)', c, name="a.py")
    mine = S.to_channel(r1.channels[0], "a.py")
    r2 = S.run('add_channel("Mine", [4, 5], dt=1)', c + [mine], name="a.py")
    assert not r2.error
    r3 = S.run('add_channel("Mine", [4, 5], dt=1)', c + [mine], name="b.py")
    assert "already a channel" in r3.error


def test_script_stop():
    box = {}

    def go():
        box["r"] = S.run("while True:\n    pass", chans())
    th = threading.Thread(target=go)
    th.start()
    time.sleep(0.2)
    assert S.interrupt(th.ident)
    th.join(5)
    assert box["r"].stopped and box["r"].error == "Stopped."


def test_examples_run_on_sample(app):
    import glob
    import os
    from conftest import sample
    from magd_view.io import tdms_reader
    path = sample("HF-SAMPLE.tdms")
    c = tdms_reader.load(path, tdms_reader.list_channels(path))
    ex = os.path.join(os.path.dirname(S.__file__), "examples")
    for p in glob.glob(os.path.join(ex, "*.py")):
        r = S.run(open(p, encoding="utf-8").read(), c, cursors=(5.0, 13.0), view=(0, 20), name=os.path.basename(p))
        assert not r.error, (p, r.error)

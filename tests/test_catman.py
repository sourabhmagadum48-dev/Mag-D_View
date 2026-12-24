"""catman .bin reader: a generated file in catman's layout (format ID 5012).
Set MAGD_CATMAN_DEMO to catman's own demo file (e.g. Rosette.BIN) to check it too."""
import os
import struct
import sys

import numpy as np
import pytest

from magd_view.io import catman_reader
from magd_view.io.base import reader_for
from magd_view.view.decimate import decimate
from conftest import sample

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from make_catman_bin import sample_channels, write_catman_bin  # noqa: E402


def test_bin_goes_to_catman_reader():
    assert reader_for("run.bin") is catman_reader
    assert reader_for(r"D:\data\RUN.BIN") is catman_reader


def test_sample_file_channels_and_timing():
    p = sample("CATMAN-SAMPLE.bin")
    infos = catman_reader.list_channels(p)
    # time channels give the timing and are not listed
    assert [i.name for i in infos] == ["Pc chamber", "Thrust", "T injector"]
    pc, th, ti = infos
    assert pc.unit == "bar" and th.unit == "kN" and ti.unit == "K"
    assert pc.n == 8000 and abs(pc.dt - 1e-3) < 1e-12 and abs(pc.t0 + 2.0) < 1e-9
    assert ti.n == 800 and abs(ti.dt - 1e-2) < 1e-9 and abs(ti.t0 + 2.0) < 1e-6
    chs = catman_reader.load(p, infos)
    ref = sample_channels()
    assert np.array_equal(chs[0].data, ref[1]["data"].astype(np.float32))
    assert np.array_equal(chs[2].data, ref[4]["data"].astype(np.float32))   # float32 channel
    r = decimate(chs[0], chs[0].t0, chs[0].t_end, 1500)
    assert abs(r.ymax - ref[1]["data"].max()) < 1e-3    # the 1.5 s spike shows at Fit all


def test_time_range_reads_only_that_part():
    p = sample("CATMAN-SAMPLE.bin")
    infos = catman_reader.list_channels(p)
    pc = catman_reader.load(p, infos[:1], 1.0, 2.0)[0]
    ref = sample_channels()[1]["data"]
    assert pc.n == 1001 and abs(pc.t0 - 1.0) < 1e-9
    assert np.array_equal(pc.data, ref[3000:4001].astype(np.float32))


def test_float64_kept_when_asked(tmp_path):
    p = str(tmp_path / "f64.bin")
    t = np.arange(100) * 0.5
    x = np.linspace(0, 1, 100) + 1e-9
    write_catman_bin(p, [dict(name="Time", unit="s", data=t, dt=0.5), dict(name="x", unit="V", data=x, dt=0.5)])
    infos = catman_reader.list_channels(p)
    ch = catman_reader.load(p, infos, dtype=np.float64)[0]
    assert np.array_equal(ch.data, x) and ch.dt == 0.5


def test_no_sample_interval_uses_time_channel(tmp_path):
    p = str(tmp_path / "nodt.bin")
    t = 10.0 + np.arange(50) * 0.002
    write_catman_bin(p, [dict(name="Zeit - Standardmessrate", unit="s", data=t, dt=0.0),
                         dict(name="P", unit="bar", data=np.ones(50), dt=0.0)])
    (i,) = catman_reader.list_channels(p)
    assert abs(i.dt - 0.002) < 1e-12 and abs(i.t0 - 10.0) < 1e-12


def test_no_timing_counts_samples(tmp_path):
    p = str(tmp_path / "plain.bin")
    write_catman_bin(p, [dict(name="P", unit="bar", data=np.arange(10.0), dt=0.0)])
    (i,) = catman_reader.list_channels(p)
    assert i.dt == 1.0 and i.t0 == 0.0


def test_text_channel_skipped(tmp_path):
    p = str(tmp_path / "text.bin")
    write_catman_bin(p, [dict(name="P", unit="bar", data=np.arange(10.0), dt=0.1),
                         dict(name="Note", unit="", data=np.zeros(10, np.int16), fmt=1, width=2)])
    assert [i.name for i in catman_reader.list_channels(p)] == ["P"]


def test_duplicate_names_kept_apart(tmp_path):
    p = str(tmp_path / "dup.bin")
    write_catman_bin(p, [dict(name="P", unit="bar", data=np.arange(5.0), dt=0.1),
                         dict(name="P", unit="bar", data=np.arange(5.0) * 2, dt=0.1)])
    infos = catman_reader.list_channels(p)
    assert [i.name for i in infos] == ["P", "P (2)"]
    assert catman_reader.load(p, infos[1:])[0].data[2] == 4.0


def test_not_a_catman_file(tmp_path):
    p = str(tmp_path / "labview.bin")
    with open(p, "wb") as f:
        f.write(np.arange(100, dtype=">f8").tobytes())
    with pytest.raises(ValueError, match="isn't a catman file"):
        catman_reader.list_channels(p)


def test_truncated_file_gives_clear_message(tmp_path):
    p = str(tmp_path / "cut.bin")
    write_catman_bin(p, [dict(name="P", unit="bar", data=np.arange(1000.0), dt=0.1)])
    data = open(p, "rb").read()
    with open(p, "wb") as f:
        f.write(data[:-3000])
    with pytest.raises(ValueError, match="couldn't make sense"):
        catman_reader.list_channels(p)


def test_catman_demo_file():
    p = os.environ.get("MAGD_CATMAN_DEMO")
    if not p or not os.path.exists(p):
        pytest.skip("set MAGD_CATMAN_DEMO to catman's Rosette.BIN demo file")
    infos = catman_reader.list_channels(p)
    assert len(infos) == 27 and infos[0].name == "Lorentz-X"
    assert all(abs(1 / i.dt - 600) < 1e-6 and i.n == 12000 for i in infos)
    fid, hdrs = catman_reader.read_header(p)
    x = catman_reader.load(p, infos[:1], dtype=np.float64)[0].data
    assert fid == 5012 and np.array_equal(x, np.fromfile(p, "<f8", 12000, offset=hdrs[3].pos))


def test_gui_opens_catman_file(app):
    from magd_view.ui.main_window import MainWindow, FILE_FILTER
    assert "*.bin" in FILE_FILTER
    w = MainWindow()
    chs = w.load_now(sample("CATMAN-SAMPLE.bin"))
    assert len(chs) == 3 and w.windowTitle().endswith("CATMAN-SAMPLE.bin")
    w.close()

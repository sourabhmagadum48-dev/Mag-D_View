import math

import numpy as np

from magd_view.model import marks
from magd_view.model.channel import Channel


def ch(data, dt=0.1, t0=0.0, name="x"):
    return Channel(name, "g", "bar", t0, dt, np.asarray(data, np.float32))


def test_crossings():
    c = ch([0, 1, 2, 1, 0, 1, 2, 2, 0])
    assert marks.crossings(c, 1.5, 0, c.t_end) == 4
    assert marks.crossings(c, 5.0, 0, c.t_end) == 0
    assert marks.crossings(c, 1.5, 0.0, 0.25) == 1      # only samples 0..2 (well, 0..3)


def test_view_stats():
    c = ch([1, -1, 1, -1])
    s = marks.view_stats(c, 0, c.t_end)
    assert s["min"] == -1 and s["max"] == 1 and s["mean"] == 0
    assert math.isclose(s["rms"], 1.0) and math.isclose(s["std"], 1.0) and s["n"] == 4


def test_extreme_time():
    c = ch([0, 3, 1, -5, 2], t0=10.0)
    assert math.isclose(marks.extreme_time(c, 10, 11, "max"), 10.1)
    assert math.isclose(marks.extreme_time(c, 10, 11, "min"), 10.3)
    assert math.isclose(marks.extreme_time(c, 10.25, 11, "max"), 10.4)   # max in view only


def test_samples_table_cap_and_shared_time():
    a, b = ch(np.arange(1000)), ch(np.arange(1000) * 2, name="y")
    heads, cols, cut = marks.samples_table([a, b], 0, a.t_end, cap=100)
    assert heads[0] == "Time (s)" and len(heads) == 3 and cut and len(cols[0]) == 100
    c = ch(np.arange(10), dt=0.5, name="z")
    heads, cols, cut = marks.samples_table([a, c], 0, 1.0)
    assert len(heads) == 4 and not cut and len(cols[0]) == 11 and len(cols[2]) == 3


def test_nearest_channel():
    a, b = ch([0, 0, 0]), ch([10, 10, 10], name="y")
    assert marks.nearest_channel([a, b], 0.1, 8).name == "y"


def test_sidecar_round_trip(tmp_path):
    p = str(tmp_path / "run.tdms")
    ms = [marks.Marker(1.5, "Ignition"), marks.Marker(3.25, "")]
    ls = [marks.Limit("g/x", 45.0, "Max Pc")]
    out = marks.save_marks(p, ms, ls)
    assert out.endswith("run.tdms.magd.json")
    m2, l2 = marks.load_marks(p)
    assert m2 == ms and l2 == ls

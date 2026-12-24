import numpy as np

from magd_view.model.channel import Channel
from magd_view.view.decimate import decimate
from magd_view.io import csv_reader, tdms_reader
from magd_view.io.export import export_csv
from conftest import sample


def brute(data, i0, i1, width):
    spp = (i1 - i0) / width
    e = i0 + np.floor(np.arange(width + 1) * spp).astype(int)
    e[-1] = i1
    return (np.array([data[e[k]:e[k + 1]].min() for k in range(width)]),
            np.array([data[e[k]:e[k + 1]].max() for k in range(width)]))


def test_single_sample_spike_survives_every_zoom():
    d = np.zeros(1_000_000, np.float32)
    d[654_321] = 7.0
    ch = Channel("x", "g", "V", 0.0, 1e-4, d)
    for width in (37, 500, 1920, 4000):
        r = decimate(ch, 0, ch.t_end, width)
        assert not r.raw and r.ymax == 7.0 and len(r.x) == 2 * width


def test_envelope_matches_brute_force():
    rng = np.random.default_rng(1)
    d = rng.standard_normal(300_000).astype(np.float32)
    ch = Channel("x", "g", "", 0.0, 1.0, d)
    for width in (100, 997, 1920):
        r = decimate(ch, 0, ch.t_end, width)
        lo, hi = brute(d, 0, len(d), width)
        y = r.y.reshape(-1, 2)
        ylo, yhi = y.min(1), y.max(1)
        # pyramid blocks can move an extreme into the next column (under half a pixel)
        nlo = np.minimum(ylo, np.minimum(np.r_[ylo[1:], np.inf], np.r_[np.inf, ylo[:-1]]))
        nhi = np.maximum(yhi, np.maximum(np.r_[yhi[1:], -np.inf], np.r_[-np.inf, yhi[:-1]]))
        assert np.all(nlo <= lo + 1e-6) and np.all(nhi >= hi - 1e-6)
        assert r.ymin == d.min() and r.ymax == d.max()


def test_raw_samples_when_zoomed_in():
    d = np.arange(10_000, dtype=np.float32)
    ch = Channel("x", "g", "", 0.0, 0.001, d)
    r = decimate(ch, 1.0, 1.1, 1000)
    assert r.raw and np.allclose(r.y, d[r.y.astype(int)])


def test_tdms_sample():
    p = sample("HF-SAMPLE.tdms")
    infos = tdms_reader.list_channels(p)
    assert [i.name for i in infos] == ["Pc chamber", "Thrust", "P tank LOX", "T injector"]
    chs = tdms_reader.load(p, infos)
    pc, ti = chs[0], chs[3]
    assert pc.n == 200_000 and abs(pc.dt - 1e-4) < 1e-12 and pc.unit == "bar"
    assert ti.n == 20_000 and abs(ti.dt - 1e-3) < 1e-12
    r = decimate(pc, 0, pc.t_end, 1500)
    assert abs(r.ymax - 41.32) < 0.05          # spike shows at Fit all
    z = decimate(pc, 9.3695, 9.3715, 1500)
    assert z.raw and int((z.y > 40).sum()) == 12  # 12 raw samples when zoomed in


def test_tdms_time_range():
    p = sample("HF-SAMPLE.tdms")
    infos = tdms_reader.list_channels(p)
    chs = tdms_reader.load(p, infos[:1], 5.0, 6.0)
    assert abs(chs[0].t0 - 5.0) < 1e-9 and chs[0].n == 10_001


def test_csv_matches_tdms():
    chs_c = csv_reader.load(sample("HF-SAMPLE.csv"), csv_reader.list_channels(sample("HF-SAMPLE.csv")))
    chs_t = tdms_reader.load(sample("HF-SAMPLE.tdms"), tdms_reader.list_channels(sample("HF-SAMPLE.tdms")))
    assert [c.unit for c in chs_c] == ["bar", "kN", "bar", "C"]
    for c, t in zip(chs_c[:3], chs_t[:3]):
        assert c.n == t.n and abs(c.dt - t.dt) < 1e-12
        assert np.max(np.abs(c.data - t.data)) < 1e-3


def test_csv_semicolon_decimal_comma_and_datetime(tmp_path):
    p = tmp_path / "eu.csv"
    rows = ["Test 12", "Zeit;Druck [bar];Temp [°C]"]
    rows += [f"2026-12-14 10:00:{k/10:04.1f};{k*0.5:.1f};{20+k}".replace(".", ",", 0) for k in range(50)]
    rows = rows[:2] + [r.split(";")[0] + ";" + ";".join(x.replace(".", ",") for x in r.split(";")[1:]) for r in rows[2:]]
    p.write_text("\n".join(rows) + "\n", encoding="utf-8")
    infos = csv_reader.list_channels(str(p))
    assert [i.name for i in infos] == ["Druck", "Temp"] and infos[0].unit == "bar"
    chs = csv_reader.load(str(p), infos)
    assert chs[0].n == 50 and abs(chs[0].dt - 0.1) < 1e-6 and chs[0].data[4] == 2.0


def test_export_csv(tmp_path):
    chs = tdms_reader.load(sample("HF-SAMPLE.tdms"), tdms_reader.list_channels(sample("HF-SAMPLE.tdms"))[:3])
    out = tmp_path / "range.csv"
    n = export_csv(str(out), chs, 9.37, 9.371)
    lines = out.read_text().splitlines()
    assert n == 11 and lines[0].startswith("Time (s),Pc chamber (bar)") and len(lines) == 12


def test_csv_names_row_then_units_row(tmp_path):
    """Like GP_Test_..._Processed Data.csv: names row, units row, Time in seconds."""
    names = ["Time", "PPR-O", "MFM-O", "PT-3", "TC-01", "TC-02"]
    units = ["Sec", "Bar (Abs)", "Bar (Abs)", "Bar (Abs)", "C", "C"]
    rows = [",".join(names), ",".join(units)]
    for k in range(4000):
        t = 0.001 + k * 0.0005
        rows.append(f"{t:.4f},{1.0 + k * 1e-4:.5f},54.2,1.08,2305.741,27.25914")
    p = tmp_path / "gp.csv"
    p.write_text("\r\n".join(rows) + "\r\n", encoding="utf-8")
    infos = csv_reader.list_channels(str(p))
    assert [i.name for i in infos] == names[1:]
    assert [i.unit for i in infos] == units[1:]
    chs = csv_reader.load(str(p), infos)
    pr = chs[0]
    assert pr.label == "PPR-O [Bar (Abs)]" and chs[3].label == "TC-01 (C)"
    assert abs(pr.dt - 0.0005) < 1e-9 and abs(pr.t0 - 0.001) < 1e-9
    assert abs(pr.t_end - (0.001 + 3999 * 0.0005)) < 1e-6 and pr.n == 4000
    assert pr.data[10] == np.float32(1.001)


def test_csv_time_in_ms_units_row(tmp_path):
    rows = ["t,P", "ms,bar"] + [f"{k * 2},{k}" for k in range(100)]
    p = tmp_path / "ms.csv"
    p.write_text("\n".join(rows) + "\n", encoding="utf-8")
    chs = csv_reader.load(str(p), csv_reader.list_channels(str(p)))
    assert chs[0].unit == "bar" and abs(chs[0].dt - 0.002) < 1e-12


def _write(tmp_path, name, rows):
    p = tmp_path / name
    p.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return str(p)


def test_csv_names_row_only_numeric_second_row(tmp_path):
    """No units row: row 2 is data, units blank, so every channel shares one strip."""
    p = _write(tmp_path, "n.csv", ["Time,PT-1,PT-2"] + [f"{0.001 + k * 0.0005:.4f},{k},{2 * k}" for k in range(200)])
    infos = csv_reader.list_channels(p)
    assert [i.name for i in infos] == ["PT-1", "PT-2"] and all(i.unit == "" for i in infos)
    chs = csv_reader.load(p, infos)
    assert chs[0].n == 200 and chs[0].data[0] == 0 and abs(chs[0].dt - 0.0005) < 1e-9
    assert not chs[0].samples_axis


def test_csv_first_column_not_time_counts_samples(tmp_path):
    """First column isn't time: it becomes a channel and x counts samples."""
    rows = ["Valve,PT-1", "-,Bar (Abs)"] + [f"{k % 2},{k * 0.5}" for k in range(100)]
    p = _write(tmp_path, "v.csv", rows)
    infos = csv_reader.list_channels(p)
    assert [i.name for i in infos] == ["Valve", "PT-1"] and infos[1].unit == "Bar (Abs)"
    chs = csv_reader.load(p, infos)
    assert all(c.samples_axis for c in chs) and chs[0].dt == 1.0 and chs[0].t0 == 0.0
    assert chs[0].data[1] == 1 and chs[1].n == 100


def test_csv_time_named_but_not_increasing(tmp_path):
    rows = ["Time,P"] + [f"{(k * 7) % 5},{k}" for k in range(50)]
    chs = csv_reader.load(_write(tmp_path, "t.csv", rows), csv_reader.list_channels(_write(tmp_path, "t.csv", rows)))
    assert [c.name for c in chs] == ["Time", "P"] and chs[0].samples_axis


def test_csv_no_header_no_units_no_time(tmp_path):
    """Both deviations together: no header at all."""
    p = _write(tmp_path, "raw.csv", [f"{k * 0.1:.2f},{k},{k * k}" for k in range(30)])
    infos = csv_reader.list_channels(p)
    assert [i.name for i in infos] == ["Ch1", "Ch2", "Ch3"] and all(i.unit == "" for i in infos)
    chs = csv_reader.load(p, infos)
    assert all(c.samples_axis for c in chs) and chs[2].data[3] == 9 and chs[0].n == 30


def test_tdms_channels_keep_time_axis():
    chs = tdms_reader.load(sample("HF-SAMPLE.tdms"), tdms_reader.list_channels(sample("HF-SAMPLE.tdms")))
    assert not any(c.samples_axis for c in chs)


import pytest


@pytest.mark.parametrize("rate,ncols,t_start", [(100, 3, 12.5), (2000, 7, 0.001), (10_000, 17, -0.25)])
def test_csv_standard_layout_any_names_count_and_rate(tmp_path, rate, ncols, t_start):
    """Real tests differ: other channel names, counts and rates; time starts where the file says."""
    names = ["Time"] + [f"LC-{k}-thrust" if k % 2 else f"FT_{k:03d} flow" for k in range(1, ncols)]
    units = ["s"] + ["kN" if k % 2 else "g/s" for k in range(1, ncols)]
    n = 3000
    dt = 1.0 / rate
    rows = [",".join(names), ",".join(units)]
    rows += [f"{t_start + i * dt:.7f}," + ",".join(f"{k + i * 1e-3:.4f}" for k in range(1, ncols)) for i in range(n)]
    p = tmp_path / f"r{rate}.csv"
    p.write_text("\r\n".join(rows) + "\r\n", encoding="utf-8")
    infos = csv_reader.list_channels(str(p))
    assert [i.name for i in infos] == names[1:] and [i.unit for i in infos] == units[1:]
    chs = csv_reader.load(str(p), infos)
    assert len(chs) == ncols - 1
    for c in chs:
        assert abs(c.dt - dt) < dt * 1e-6
        assert abs(c.t0 - t_start) < dt * 1e-3          # starts at the file's first time, not 0
        assert abs(c.t_end - (t_start + (n - 1) * dt)) < dt * 1e-3
        assert not c.samples_axis


def _csv_1000hz(path, seconds=20, nch=8):
    t = np.arange(seconds * 1000) / 1000.0
    cols = [t] + [10 + np.sin(t + k) for k in range(nch)]
    with open(path, "w") as fh:
        fh.write("Time," + ",".join(f"PT-{k}" for k in range(nch)) + "\n")
        fh.write("Sec," + ",".join(["Bar (Abs)"] * nch) + "\n")
        np.savetxt(fh, np.column_stack(cols), delimiter=",", fmt="%.6f")
    return str(path), len(t)


def test_csv_bigger_than_one_chunk_with_progress(tmp_path, monkeypatch):
    """0.4.6 failed with "telling position disabled by next() call" on any CSV
    bigger than one read chunk (32 MB), when the app passed a progress callback."""
    from magd_view.io import csv_reader
    path, n = _csv_1000hz(tmp_path / "big1000.csv")
    monkeypatch.setattr(csv_reader, "CHUNK_BYTES", 64 * 1024)   # many chunks from a small file
    seen = []
    chans = csv_reader.load(path, csv_reader.list_channels(path),
                            progress=lambda f, m: seen.append(f))
    assert len(chans) == 8 and len(chans[0].data) == n
    assert chans[0].dt == pytest.approx(0.001) and chans[0].t0 == pytest.approx(0.0)
    assert np.allclose(chans[3].data[:5], 10 + np.sin(np.arange(5) / 1000.0 + 3), atol=1e-5)
    assert len(seen) > 5 and seen == sorted(seen) and 0 < seen[-1] <= 1.0


def test_csv_bigger_than_one_chunk_with_blank_lines(tmp_path, monkeypatch):
    from magd_view.io import csv_reader
    path, n = _csv_1000hz(tmp_path / "gaps.csv", seconds=5, nch=3)
    with open(path, "a") as fh:
        fh.write("\n\n\n")
    monkeypatch.setattr(csv_reader, "CHUNK_BYTES", 4096)
    chans = csv_reader.load(path, csv_reader.list_channels(path), progress=lambda f, m: None)
    assert len(chans[0].data) == n

"""Markers, limit lines and the sums behind the plot menu (no Qt here)."""
import json
import math
import os
from dataclasses import asdict, dataclass

import numpy as np

SIDECAR = ".magd.json"


@dataclass
class Marker:
    t: float
    label: str = ""


@dataclass
class Limit:
    anchor: str          # key of a channel on the strip; the line follows that channel
    value: float
    label: str = ""


def _span(ch, ta, tb):
    a, b = sorted((ch.index(ta), ch.index(tb)))
    return a, b + 1


def crossings(ch, value, ta, tb):
    """How many times the channel passes through value between two times."""
    a, b = _span(ch, ta, tb)
    seg = ch.data[a:b]
    seg = seg[np.isfinite(seg)]
    if seg.size < 2:
        return 0
    above = seg >= value
    return int(np.count_nonzero(above[1:] != above[:-1]))


def samples_between(ch, ta, tb):
    a, b = _span(ch, ta, tb)
    return b - a


def view_stats(ch, ta, tb):
    """Min, max, mean, RMS, standard deviation and sample count between two times."""
    a, b = _span(ch, ta, tb)
    seg = ch.data[a:b].astype(np.float64)
    seg = seg[np.isfinite(seg)]
    if seg.size == 0:
        nan = math.nan
        return {"min": nan, "max": nan, "mean": nan, "rms": nan, "std": nan, "n": 0}
    return {"min": float(seg.min()), "max": float(seg.max()), "mean": float(seg.mean()),
            "rms": float(np.sqrt(np.mean(seg * seg))), "std": float(seg.std()), "n": int(seg.size)}


def extreme_time(ch, ta, tb, which="max"):
    """Time of the largest (or smallest) sample between two times."""
    a, b = _span(ch, ta, tb)
    seg = ch.data[a:b]
    if seg.size == 0 or not np.isfinite(seg).any():
        return None
    i = int(np.nanargmax(seg) if which == "max" else np.nanargmin(seg))
    return ch.t0 + (a + i) * ch.dt


def samples_table(chans, ta, tb, cap=100_000):
    """Raw samples of channels in a time range, as (headers, columns, cut).
    Channels on one time base share a time column; others get their own."""
    if not chans:
        return [], [], False
    same = len({(round(c.t0, 12), c.dt) for c in chans}) == 1
    cut = False
    if same:
        c0 = chans[0]
        a, b = _span(c0, ta, tb)
        if b - a > cap:
            b, cut = a + cap, True
        heads = ["Time (s)"] + [c.label for c in chans]
        cols = [c0.t0 + np.arange(a, b) * c0.dt] + [c.data[a:b] for c in chans]
        return heads, cols, cut
    heads, cols = [], []
    for c in chans:
        a, b = _span(c, ta, tb)
        if b - a > cap:
            b, cut = a + cap, True
        heads += [f"Time {c.name} (s)", c.label]
        cols += [c.t0 + np.arange(a, b) * c.dt, c.data[a:b]]
    return heads, cols, cut


def nearest_channel(chans, t, y):
    """The channel whose value at time t is closest to y."""
    best, dist = None, math.inf
    for c in chans:
        v = c.value_at(t)
        d = abs(v - y) if math.isfinite(v) else math.inf
        if d < dist or best is None:
            best, dist = c, d
    return best


def sidecar_path(data_path):
    return data_path + SIDECAR


def save_marks(data_path, markers, limits):
    p = sidecar_path(data_path)
    doc = {"app": "Mag-D View", "version": 1, "file": os.path.basename(data_path)}
    try:   # keep what else is saved there (calculated channels)
        with open(p, encoding="utf-8") as fh:
            old = json.load(fh)
        if isinstance(old, dict):
            doc.update(old)
    except (OSError, ValueError):
        pass
    doc["markers"] = [asdict(m) for m in markers]
    doc["limits"] = [asdict(x) for x in limits]
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1)
    return p


def load_marks(data_path):
    with open(sidecar_path(data_path), encoding="utf-8") as fh:
        doc = json.load(fh)
    markers = [Marker(float(m["t"]), str(m.get("label", ""))) for m in doc.get("markers", [])]
    limits = [Limit(str(x["anchor"]), float(x["value"]), str(x.get("label", "")))
              for x in doc.get("limits", [])]
    return markers, limits

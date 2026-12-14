"""TDMS files through npTDMS. Only numeric waveform channels are listed."""
import numpy as np
from nptdms import TdmsFile

from ..model.channel import Channel
from .base import Cancelled, ChanInfo

CHUNK = 4_000_000


def _info(group, ch):
    p = ch.properties
    dt = float(p.get("wf_increment", 0) or 0)
    unit = str(p.get("unit_string", "") or "")
    if dt <= 0:
        dt = 1.0  # no timing in the file: x axis counts samples
    t0 = float(p.get("wf_start_offset", 0.0) or 0.0)
    return ChanInfo(group.name, ch.name, unit, len(ch), dt, t0)


def list_channels(path):
    out = []
    with TdmsFile.open(path) as f:
        for g in f.groups():
            for c in g.channels():
                try:
                    kind = np.dtype(c.dtype).kind
                except TypeError:
                    continue
                if kind in "fiub" and len(c) > 0:
                    out.append(_info(g, c))
    return out


def load(path, infos, t_from=None, t_to=None, progress=None, cancelled=None,
         dtype=np.float32):
    chans = []
    total = 0
    spans = []
    for i in infos:
        ta = i.t0 if t_from is None else t_from
        tb = i.t0 + i.n * i.dt if t_to is None else t_to
        n, a, b = i.n_between(ta, tb)
        spans.append((a, b))
        total += n
    done = 0
    with TdmsFile.open(path) as f:
        for info, (a, b) in zip(infos, spans):
            c = f[info.group][info.name]
            out = np.empty(b - a, dtype=dtype)
            for s in range(a, b, CHUNK):
                e = min(b, s + CHUNK)
                out[s - a:e - a] = c[s:e]
                done += e - s
                if progress:
                    progress(done / max(total, 1), f"Reading {info.name}")
                if cancelled and cancelled():
                    raise Cancelled()
            if progress:
                progress(done / max(total, 1), f"Summarising {info.name}")
            chans.append(Channel(info.name, info.group, info.unit,
                                 info.t0 + a * info.dt, info.dt, out, source=path))
    return chans

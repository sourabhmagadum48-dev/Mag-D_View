"""HBM catman binary files (.bin), read directly with no HBK library.

Layout (little-endian, worked out on catman's format ID 5012):

File header
    int16   file ID (5010 to 5014 accepted, only 5012 tested)
    int32   offset of the data area
    str     file comment                       (str = int16 length + bytes)
    str x32 reserved strings
    int16   number of channels
    int32   maximum channel length
    int32   one pointer per channel: channel header position + 2
    int32   reduction factor

Channel header
    int16   channel location
    int32   number of samples
    str     name, unit, comment
    int16   format (0 = numeric)
    int16   data width in bytes (8 = float64, 4 = float32)
    double  date and time (days since 1899-12-30)
    int32   extended header size, then that many bytes:
            double T0, double sample interval in ms, ... ,
            byte 137 export format (0 = double, 1 = float)
    (linearisation, formula and sensor info follow; not needed here)

Data area
    channel after channel in header order, n * width bytes each.
    A short block of display strings trails the data.

catman writes its time channels ("Time 1 - default sample rate", "Zeit - ...")
as ordinary channels in seconds. They are not listed as data channels: they
give the start time of the channels recorded at their rate.
"""
import os
import struct

import numpy as np

from ..model.channel import Channel
from .base import Cancelled, ChanInfo

GROUP = "catman"
KNOWN_IDS = range(5010, 5015)
TESTED_IDS = (5012,)
CHUNK = 4_000_000
TIME_UNITS = ("s", "sec", "sek")


class _Hdr:
    pass


def _text(b):
    try:
        return b.decode("cp1252")
    except UnicodeDecodeError:
        return b.decode("latin-1")


class _Buf:
    def __init__(self, data, pos=0):
        self.d, self.p = data, pos

    def num(self, fmt):
        v = struct.unpack_from("<" + fmt, self.d, self.p)[0]
        self.p += struct.calcsize("<" + fmt)
        return v

    def str(self):
        n = self.num("h")
        if n < 0 or self.p + n > len(self.d):
            raise ValueError("string runs past the header")
        s = _text(self.d[self.p:self.p + n])
        self.p += n
        return s


def _bad(fid, why):
    tested = ", ".join(str(i) for i in TESTED_IDS)
    return ValueError(f"Mag-D View couldn't make sense of this catman file (format ID {fid}): {why}. "
                      f"So far it is tested on catman format ID {tested}.")


def read_header(path):
    """Parse the file and channel headers. Returns (file_id, [channel headers])."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(6)
        if len(head) < 6:
            raise ValueError("This file is too short to be a catman .bin file.")
        fid, data_off = struct.unpack("<hi", head)
        if fid not in KNOWN_IDS:
            raise ValueError(
                "This .bin file isn't a catman file Mag-D View knows "
                f"(it starts with ID {fid}; catman files start with 5010 to 5014). "
                "Mag-D View reads HBM catman .bin files; LabVIEW raw .bin files aren't supported yet.")
        if not 6 < data_off <= size:
            raise _bad(fid, "the data offset points outside the file")
        f.seek(0)
        buf = _Buf(f.read(data_off))
    try:
        buf.p = 6
        buf.str()                       # file comment
        for _ in range(32):
            buf.str()                   # reserved strings
        nch = buf.num("h")
        buf.num("i")                    # maximum channel length
        if not 0 < nch <= 32767:
            raise _bad(fid, f"it says it holds {nch} channels")
        ptrs = [buf.num("i") for _ in range(nch)]
        chans = []
        pos = data_off
        for k, ptr in enumerate(ptrs):
            if not 0 < ptr - 2 < data_off:
                raise _bad(fid, f"channel {k + 1}'s header is outside the header area")
            buf.p = ptr - 2
            h = _Hdr()
            h.index = k
            h.loc = buf.num("h")
            h.n = buf.num("i")
            h.name = buf.str().strip()
            h.unit = buf.str().strip()
            h.comment = buf.str()
            h.fmt = buf.num("h")
            h.width = buf.num("h")
            h.date = buf.num("d")
            ext_size = buf.num("i")
            if h.n < 0 or h.width < 0 or not 0 <= ext_size <= data_off:
                raise _bad(fid, f"channel {k + 1}'s header has impossible sizes")
            ext = buf.d[buf.p:buf.p + ext_size]
            h.dt_ms = struct.unpack_from("<d", ext, 8)[0] if len(ext) >= 16 else 0.0
            h.export_format = ext[137] if len(ext) > 137 else None
            h.pos = pos
            pos += h.n * h.width
            chans.append(h)
    except struct.error:
        raise _bad(fid, "a header ends early") from None
    if pos > size:
        raise _bad(fid, "the channels add up to more data than the file holds")
    for h in chans:
        h.dtype = None
        if h.fmt == 0 and h.width == 8:
            h.dtype = np.dtype("<f8")
        elif h.fmt == 0 and h.width == 4:
            h.dtype = np.dtype("<f4")
    return fid, chans


def _read(path, h, a, b):
    with open(path, "rb") as f:
        f.seek(h.pos + a * h.width)
        return np.fromfile(f, dtype=h.dtype, count=b - a)


def _time_info(path, h):
    """(t0, step) when h is a catman time channel, else None."""
    if h.dtype is None or h.n < 2 or h.unit.lower() not in TIME_UNITS:
        return None
    first = _read(path, h, 0, 2).astype(np.float64)
    last = float(_read(path, h, h.n - 1, h.n)[0])
    step = (last - float(first[0])) / (h.n - 1)
    if not (step > 0 and np.isfinite(step)):
        return None
    if abs((first[1] - first[0]) - step) > 1e-3 * step:
        return None
    if h.dt_ms > 0 and abs(h.dt_ms / 1000.0 - step) > 1e-3 * step:
        return None
    return float(first[0]), step


def _layout(path):
    """Data channels as (ChanInfo, header) pairs, time channels left out."""
    fid, hdrs = read_header(path)
    times = []
    data = []
    for h in hdrs:
        if h.dtype is None:
            continue                    # text, date or packed-integer channels
        ti = _time_info(path, h)
        if ti:
            times.append((h.n, ti[0], ti[1]))
        else:
            data.append(h)
    out = []
    seen = {}
    for h in data:
        dt = h.dt_ms / 1000.0 if h.dt_ms > 0 else 0.0
        t0 = 0.0
        match = None
        for n, t_first, step in times:
            if n == h.n and (dt <= 0 or abs(step - dt) <= 1e-3 * dt):
                match = (t_first, step)
                break
        if match:
            t0 = match[0]
            if dt <= 0:
                dt = match[1]
        if dt <= 0:
            dt = 1.0                    # no timing: x axis counts samples
        name = h.name or f"Channel {h.index + 1}"
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            name = f"{name} ({seen[name]})"
        out.append((ChanInfo(GROUP, name, h.unit, h.n, dt, t0, col=h.index), h))
    return out


def list_channels(path):
    return [i for i, h in _layout(path) if i.n > 0]


def load(path, infos, t_from=None, t_to=None, progress=None, cancelled=None,
         dtype=np.float32):
    by_index = {h.index: h for _, h in _layout(path)}
    chans = []
    spans = []
    total = 0
    for i in infos:
        if i.col not in by_index:
            raise ValueError(f"{i.name} is no longer in {os.path.basename(path)}.")
        ta = i.t0 if t_from is None else t_from
        tb = i.t0 + i.n * i.dt if t_to is None else t_to
        n, a, b = i.n_between(ta, tb)
        spans.append((a, b))
        total += n
    done = 0
    with open(path, "rb") as f:
        for info, (a, b) in zip(infos, spans):
            h = by_index[info.col]
            out = np.empty(b - a, dtype=dtype)
            for s in range(a, b, CHUNK):
                e = min(b, s + CHUNK)
                f.seek(h.pos + s * h.width)
                out[s - a:e - a] = np.fromfile(f, dtype=h.dtype, count=e - s)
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

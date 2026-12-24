"""Delimited text files: NI-style CSV with a header row of names (units in
brackets), or a names row with a units row under it, comma, semicolon or tab
separated, decimal point or comma.

Files outside the standard layout still load: no units row means blank units
(one strip); no header means channels Ch1, Ch2, ...; a first column that isn't
an increasing time column becomes an ordinary channel and the x axis counts samples.

The first column is taken as time when its name says so (time, zeit, t,
timestamp) or when it holds date-time text. Without a time column the x axis
counts samples. Timing is taken as even: dt = (last - first) / (n - 1).
"""
import os
import re
from datetime import datetime

import numpy as np

from ..model.channel import Channel
from .base import Cancelled, ChanInfo

CHUNK_BYTES = 32 * 1024 * 1024
TIME_NAME = re.compile(r"^\s*(time|zeit|t|timestamp|date ?time|relative time)\b", re.I)
UNIT = re.compile(r"^(.*?)\s*[\(\[]([^\)\]]*)[\)\]]\s*$")
# time units and their size in seconds (for a units row or "Time (ms)")
TIME_UNITS = {"s": 1.0, "sec": 1.0, "secs": 1.0, "second": 1.0, "seconds": 1.0,
              "ms": 1e-3, "msec": 1e-3, "millisecond": 1e-3, "milliseconds": 1e-3,
              "us": 1e-6, "µs": 1e-6, "usec": 1e-6, "microseconds": 1e-6,
              "min": 60.0, "mins": 60.0, "minute": 60.0, "minutes": 60.0, "h": 3600.0, "hr": 3600.0}


def _looks_like_units(upper, lower):
    """True when `lower` is a units row under the names row `upper`."""
    first = lower[0].strip().lower().strip("[]()")
    if first in TIME_UNITS or TIME_NAME.match(upper[0]):
        return True
    toks = [t for t in lower[1:] if t.strip()]
    if not toks:
        return False
    # the standard layout puts units in row 2: short labels like "Bar (Abs)", "C", "V"
    return sum(len(t) <= 16 for t in toks) / len(toks) >= 0.9
DT_FORMATS = ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%m/%d/%Y %H:%M:%S.%f",
              "%m/%d/%Y %H:%M:%S", "%d.%m.%Y %H:%M:%S.%f", "%d-%m-%Y %H:%M:%S.%f",
              "%H:%M:%S.%f", "%H:%M:%S")


def _num(tok, comma):
    tok = tok.strip().strip('"')
    if comma:
        tok = tok.replace(",", ".")
    try:
        float(tok)
        return True
    except ValueError:
        return False


def _when(tok):
    tok = tok.strip().strip('"')
    try:
        return datetime.fromisoformat(tok)
    except ValueError:
        pass
    for f in DT_FORMATS:
        try:
            return datetime.strptime(tok, f)
        except ValueError:
            continue
    return None


class Layout:
    """What the first lines of the file tell us."""

    def __init__(self, path):
        with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
            head = [fh.readline() for _ in range(60)]
        head = [h.rstrip("\r\n") for h in head if h.strip()]
        if not head:
            raise ValueError("The file is empty.")
        sample = "\n".join(head[-10:])
        self.delim = max([",", ";", "\t"], key=sample.count)
        self.comma = False
        if self.delim != ",":  # decimal comma is only possible without comma separators
            self.comma = bool(re.search(r"\d,\d", sample))
        first_data = None
        for k, line in enumerate(head):
            toks = line.split(self.delim)
            if len(toks) >= 1 and all(_num(t, self.comma) for t in toks[1:]) and toks[-1].strip():
                if _num(toks[0], self.comma) or _when(toks[0]):
                    first_data = k
                    break
        if first_data is None:
            raise ValueError("No rows of numbers found in the first 60 lines.")
        toks = head[first_data].split(self.delim)
        self.ncol = len(toks)
        self.time_text = not _num(toks[0], self.comma)
        def cells(line):
            t = [x.strip().strip('"') for x in line.split(self.delim)]
            while len(t) > self.ncol and not t[-1]:
                t.pop()            # trailing separators
            return t

        def fit(t):
            return (t + [""] * self.ncol)[:self.ncol]

        names = unit_row = None
        # Standard layout (the one TestViewer reads): row 1 names, row 2 units,
        # column 1 time in seconds. Taken when the two rows sit right above the data.
        if first_data >= 2:
            up, low = cells(head[first_data - 2]), cells(head[first_data - 1])
            named = sum(bool(x) for x in up) >= max(1, self.ncol - 1)   # a real names row
            if named and abs(len(up) - self.ncol) <= 1 and abs(len(low) - self.ncol) <= 1 \
                    and _looks_like_units(fit(up), fit(low)):
                names, unit_row = fit(up), fit(low)
        if names is None:          # other files: the nearest full-width row is the names
            for line in reversed(head[:first_data]):
                t = cells(line)
                if len(t) == self.ncol:
                    names = t
                    break
        if names is None:
            names = [f"Ch{i + 1}" for i in range(self.ncol)]
        self.names, self.units = [], []
        for k, nm in enumerate(names):
            m = UNIT.match(nm)
            if unit_row is not None and unit_row[k]:
                self.names.append(nm or f"Ch{k + 1}")
                self.units.append(unit_row[k])
            else:
                self.names.append((m.group(1) if m else nm) or f"Ch{k + 1}")
                self.units.append(m.group(2) if m else "")
        tu = self.units[0].strip().lower()
        self.has_time = (self.time_text or bool(TIME_NAME.match(self.names[0]))
                         or tu in TIME_UNITS)
        self.time_scale = TIME_UNITS.get(tu, 1.0) if not self.time_text else 1.0
        if self.has_time and not self.time_text and not self._first_col_increases(head[first_data:]):
            self.has_time = False   # named like time but not a time axis: plot it as a channel
        # count header lines in the real file
        self.skip = 0
        with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
            for line in fh:
                if line.rstrip("\r\n") == head[first_data]:
                    break
                self.skip += 1
        self.first_line = head[first_data]
        self.size = os.path.getsize(path)

    def _first_col_increases(self, rows):
        vals = []
        for line in rows:
            tok = line.split(self.delim)[0]
            if not _num(tok, self.comma):
                break
            vals.append(_time(tok.strip().strip('"'), self.comma))
        return len(vals) < 2 or _increasing(vals)


def _increasing(vals):
    return len(vals) >= 2 and all(b > a for a, b in zip(vals, vals[1:]))


def _time(tok, comma):
    if comma:
        tok = tok.replace(",", ".")
    try:
        return float(tok)
    except ValueError:
        w = _when(tok)
        return w.timestamp() if w else np.nan


def list_channels(path):
    lay = Layout(path)
    with open(path, "rb") as fh:
        fh.seek(0, 2)
        size = fh.tell()
        fh.seek(max(0, size - 4096))
        tail = fh.read().decode("utf-8", "replace").splitlines()
    last = [t for t in tail if t.strip()][-1]
    bytes_per_row = max(1, len(lay.first_line) + 1)
    n_est = max(1, int((lay.size / bytes_per_row)) - lay.skip)
    dt, t0 = 1.0, 0.0
    if lay.has_time:
        ta = _time(lay.first_line.split(lay.delim)[0], lay.comma)
        tb = _time(last.split(lay.delim)[0], lay.comma)
        if np.isfinite(ta) and np.isfinite(tb) and tb > ta and n_est > 1:
            # keep the file's own start time, negative (T minus) times included
            dt, t0 = (tb - ta) / (n_est - 1) * lay.time_scale, (0.0 if lay.time_text else ta * lay.time_scale)
    infos = []
    start = 1 if lay.has_time else 0
    for c in range(start, lay.ncol):
        infos.append(ChanInfo("CSV", lay.names[c], lay.units[c], n_est, dt, t0, approx=True, col=c))
    return infos


def _parse_block(lines, lay, ncol):
    if lay.time_text:
        times = [ln.split(lay.delim, 1)[0] for ln in lines]
        body = "\n".join(ln.split(lay.delim, 1)[1] for ln in lines)
        ncol -= 1
    else:
        times = None
        body = "\n".join(lines)
    if lay.comma:
        body = body.replace(",", ".")
    body = body.replace(lay.delim, " ").replace('"', " ")
    arr = np.array(body.split(), dtype=np.float64)
    arr = arr[: (arr.size // ncol) * ncol].reshape(-1, ncol)
    return times, arr


def load(path, infos, t_from=None, t_to=None, progress=None, cancelled=None,
         dtype=np.float32):
    lay = Layout(path)
    cols = {i.col: [] for i in infos}
    tcol = []
    tfirst = tlast = None
    nrows = 0
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        for _ in range(lay.skip):
            fh.readline()
        # Progress counts the characters read. fh.tell() can't be used here: readlines()
        # with a size hint reads by iteration, and a text file then refuses tell() with
        # "telling position disabled by next() call" until it reaches the end. That broke
        # every CSV bigger than one chunk (0.4.6 and earlier).
        done = 0
        while True:
            lines = fh.readlines(CHUNK_BYTES)
            if not lines:
                break
            done += sum(len(ln) for ln in lines)
            lines = [ln.rstrip("\r\n") for ln in lines if ln.strip()]
            if not lines:
                continue
            times, arr = _parse_block(lines, lay, lay.ncol)
            off = 1 if lay.time_text else 0
            for c in cols:
                cols[c].append(arr[:, c - off].astype(dtype))
            if lay.has_time:
                if lay.time_text:
                    if tfirst is None:
                        tfirst = _time(times[0], False)
                    tlast = _time(times[-1], False)
                else:
                    tcol.append(arr[:, 0])
            nrows += arr.shape[0]
            if progress:
                progress(min(0.95, done / max(lay.size, 1)), "Reading CSV")
            if cancelled and cancelled():
                raise Cancelled()
    if nrows == 0:
        raise ValueError("No data rows found.")
    t0, dt = 0.0, 1.0
    note = ""
    if lay.has_time:
        if lay.time_text:
            t0 = 0.0
            dt = (tlast - tfirst) / (nrows - 1) if nrows > 1 and tlast > tfirst else 1.0
        else:
            t = np.concatenate(tcol) * lay.time_scale
            t0 = float(t[0])
            dt = float((t[-1] - t[0]) / (nrows - 1)) if nrows > 1 else 1.0
            if nrows > 2:
                d = np.diff(t[: min(len(t), 100000)])
                if dt > 0 and np.max(np.abs(d - dt)) > 0.5 * dt:
                    note = "uneven timing in CSV: shown as evenly spaced"
    chans = []
    for info in infos:
        data = np.concatenate(cols[info.col])
        a, b = 0, len(data)
        if t_from is not None:
            a = max(0, int(np.ceil((t_from - t0) / dt - 1e-6)))
        if t_to is not None:
            b = min(len(data), int(np.floor((t_to - t0) / dt + 1e-6)) + 1)
        ch = Channel(info.name, info.group, info.unit, t0 + a * dt, dt,
                     np.ascontiguousarray(data[a:b]), source=path)
        ch.note = note
        ch.samples_axis = not lay.has_time
        chans.append(ch)
    if progress:
        progress(1.0, "Done")
    return chans

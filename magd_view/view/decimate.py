"""Turn a time range of a channel into at most 2 points per pixel column.

Each column gets the min and max of the samples that fall in it, drawn as a
vertical stroke and joined column to column, so a one-sample spike shows at
any zoom. When a column holds 2 samples or fewer, the raw samples are returned.
"""
from dataclasses import dataclass

import numpy as np


@dataclass
class Decimated:
    x: np.ndarray
    y: np.ndarray
    ymin: float
    ymax: float
    raw: bool
    read: int  # values read to make this


EMPTY = Decimated(np.empty(0), np.empty(0), np.nan, np.nan, True, 0)


def decimate(ch, t0, t1, width):
    n = ch.n
    if n == 0 or t1 <= t0:
        return EMPTY
    i0 = max(0, int(np.floor((t0 - ch.t0) / ch.dt)) - 1)
    i1 = min(n, int(np.ceil((t1 - ch.t0) / ch.dt)) + 2)
    if i1 - i0 < 1:
        return EMPTY
    width = max(1, int(width))
    spp = (i1 - i0) / width
    if spp <= 2:
        y = ch.data[i0:i1]
        x = ch.t0 + np.arange(i0, i1) * ch.dt
        with np.errstate(all="ignore"):
            lo, hi = (float(np.nanmin(y)), float(np.nanmax(y))) if y.size else (np.nan, np.nan)
        return Decimated(x, y, lo, hi, True, i1 - i0)

    edges = i0 + np.floor(np.arange(width + 1) * spp).astype(np.int64)
    edges[-1] = i1
    size, mn, mx = 1, ch.data, ch.data
    for s, a, b in ch.pyr:  # coarsest level that still gives >= 2 blocks per column
        if s * 2 <= spp:
            size, mn, mx = s, a, b
    starts = edges[:-1] // size
    end = min(len(mn), -(-i1 // size))
    lo = np.fmin.reduceat(mn[:end], starts)
    hi = np.fmax.reduceat(mx[:end], starts)
    xc = ch.t0 + (edges[:-1] + edges[1:]) * (0.5 * ch.dt)
    x = np.repeat(xc, 2)
    y = np.empty(2 * width, dtype=np.float64)
    even = (np.arange(width) % 2) == 0
    y[0::2] = np.where(even, lo, hi)
    y[1::2] = np.where(even, hi, lo)
    with np.errstate(all="ignore"):
        return Decimated(x, y, float(np.nanmin(lo)), float(np.nanmax(hi)), False,
                         int(end - starts[0]))

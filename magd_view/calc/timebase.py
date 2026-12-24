"""Putting channels with different rates and start times on one time base (no Qt here).

A time base is (t0, dt, n). Channels are linearly interpolated onto it; a channel that already
sits on the grid is sliced, not interpolated. Only the time where every input has data is used.
"""
import math
from dataclasses import dataclass

import numpy as np


class TimeBaseError(ValueError):
    pass


@dataclass
class Grid:
    t0: float
    dt: float
    n: int

    @property
    def t_end(self):
        return self.t0 + (self.n - 1) * self.dt

    def times(self):
        return self.t0 + np.arange(self.n) * self.dt


def describe(spec):
    """Words for a time-base choice, for tooltips and saved files."""
    if spec in (None, "fastest"):
        return "fastest input"
    if spec == "slowest":
        return "slowest input"
    if isinstance(spec, dict) and "channel" in spec:
        return f"same as {spec['channel']}"
    if isinstance(spec, dict) and "rate" in spec:
        return f"fixed {spec['rate']:g} Hz"
    return str(spec)


def make_grid(chans, spec="fastest", ref=None):
    """Grid over the time where all `chans` have data.
    spec: "fastest", "slowest", {"channel": name} (ref is that channel) or {"rate": hz}."""
    if not chans:
        raise TimeBaseError("Use at least one channel.")
    start = max(c.t0 for c in chans)
    end = min(c.t_end for c in chans)
    if end < start:
        raise TimeBaseError("These channels don't overlap in time.")
    if spec in (None, "fastest"):
        base = min(chans, key=lambda c: c.dt)
        dt = base.dt
    elif spec == "slowest":
        base = max(chans, key=lambda c: c.dt)
        dt = base.dt
    elif isinstance(spec, dict) and "channel" in spec:
        if ref is None:
            raise TimeBaseError(f"No channel called {spec['channel']} for the time base.")
        base, dt = ref, ref.dt
        start, end = max(start, ref.t0), min(end, ref.t_end)
        if end < start:
            raise TimeBaseError(f"{ref.name} doesn't overlap the inputs in time.")
    elif isinstance(spec, dict) and "rate" in spec:
        rate = float(spec["rate"])
        if not (rate > 0 and math.isfinite(rate)):
            raise TimeBaseError("The rate must be a positive number of samples per second.")
        base, dt = None, 1.0 / rate
    else:
        raise TimeBaseError(f"Unknown time base {spec!r}.")
    if base is not None:
        # start on one of the base channel's own samples, so it needs no interpolation
        k = math.ceil((start - base.t0) / base.dt - 1e-9)
        start = base.t0 + k * base.dt
    n = int(math.floor((end - start) / dt + 1e-9)) + 1
    if n < 1:
        raise TimeBaseError("The overlap is shorter than one sample.")
    return Grid(start, dt, n)


def on_grid(ch, grid):
    """True when the channel's samples fall exactly on the grid."""
    if not math.isclose(ch.dt, grid.dt, rel_tol=1e-9):
        return False
    k = (grid.t0 - ch.t0) / ch.dt
    return abs(k - round(k)) < 1e-6


def sample(ch, grid):
    """The channel's values at the grid times, as float64."""
    data = ch.data
    if on_grid(ch, grid):
        k = int(round((grid.t0 - ch.t0) / ch.dt))
        out = np.asarray(data[k:k + grid.n], dtype=np.float64)
        if out.size == grid.n:
            return out
    pos = (grid.times() - ch.t0) / ch.dt
    pos = np.clip(pos, 0, ch.n - 1)
    i = np.minimum(np.floor(pos).astype(np.int64), max(ch.n - 2, 0))
    if ch.n == 1:
        return np.full(grid.n, float(data[0]))
    frac = pos - i
    a = data[i].astype(np.float64)
    b = data[i + 1].astype(np.float64)
    return a + (b - a) * frac


def resampled(chans, grid):
    """Names of the channels that had to be interpolated onto the grid."""
    return [c.name for c in chans if not on_grid(c, grid)]


def rate_text(dt):
    hz = 1.0 / dt
    if hz >= 1000:
        return f"{hz / 1000:g} kHz"
    return f"{hz:g} Hz"

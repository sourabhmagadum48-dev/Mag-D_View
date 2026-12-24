"""One channel of evenly sampled data held in memory."""
from dataclasses import dataclass, field

import numpy as np

from .pyramid import build_pyramid, pyramid_bytes


@dataclass(eq=False)
class Channel:
    name: str
    group: str
    unit: str
    t0: float          # time of the first sample, s
    dt: float          # sample interval, s
    data: np.ndarray   # float32 by default
    source: str = ""
    color: str = "#ff4b1f"
    strip: int = 0
    visible: bool = True
    pyr: list = field(default_factory=list)
    samples_axis: bool = False   # True: the x axis counts samples, not seconds
    kind: str = ""               # "" read from a file, "formula" or "script" (Calculated group)
    formula: str = ""            # formula text, or the script's name for a script channel
    calc: dict = field(default_factory=dict)   # time base and other settings of a calculated channel

    def __post_init__(self):
        if not self.pyr:
            self.pyr = build_pyramid(self.data)

    @property
    def key(self):
        return f"{self.group}/{self.name}"

    @property
    def label(self):
        if not self.unit:
            return self.name
        return f"{self.name} [{self.unit}]" if "(" in self.unit else f"{self.name} ({self.unit})"

    @property
    def calculated(self):
        return bool(self.kind)

    @property
    def n(self):
        return len(self.data)

    @property
    def t_end(self):
        return self.t0 + (self.n - 1) * self.dt

    @property
    def nbytes(self):
        return self.data.nbytes + pyramid_bytes(self.pyr)

    def index(self, t):
        """Nearest sample index to time t, clamped to the record."""
        return int(np.clip(np.rint((t - self.t0) / self.dt), 0, self.n - 1))

    def value_at(self, t):
        return float(self.data[self.index(t)])

    def stats(self, ta, tb):
        """Min, max, mean and sample count between two times."""
        a, b = sorted((self.index(ta), self.index(tb)))
        seg = self.data[a:b + 1]
        if seg.size == 0:
            return np.nan, np.nan, np.nan, 0
        return (float(np.nanmin(seg)), float(np.nanmax(seg)),
                float(np.nanmean(seg, dtype=np.float64)), int(seg.size))


def samples_axis(channels):
    """True when every channel's x axis is a sample count."""
    return bool(channels) and all(c.samples_axis for c in channels)


def x_text(t, samples=False):
    """A time for display, or a sample number when the axis counts samples."""
    return f"sample {t:.0f}" if samples else f"{t:.6f} s"

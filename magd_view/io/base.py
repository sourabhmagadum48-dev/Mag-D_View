"""What every file reader provides, and the reader registry."""
import math
import os
from dataclasses import dataclass


class Cancelled(Exception):
    pass


@dataclass
class ChanInfo:
    group: str
    name: str
    unit: str
    n: int          # samples in the file (approx for CSV until loaded)
    dt: float
    t0: float = 0.0
    approx: bool = False
    col: int = -1   # CSV column

    @property
    def key(self):
        return f"{self.group}/{self.name}"

    def n_between(self, ta, tb):
        a = max(0, int(math.ceil((ta - self.t0) / self.dt - 1e-6)))
        b = min(self.n, int(math.floor((tb - self.t0) / self.dt + 1e-6)) + 1)
        return max(0, b - a), a, b


def reader_for(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".tdms":
        from . import tdms_reader
        return tdms_reader
    if ext == ".bin":
        from . import catman_reader
        return catman_reader
    if ext in (".csv", ".txt", ".dat"):
        from . import csv_reader
        return csv_reader
    raise ValueError(f"Mag-D View can't open {ext or 'this'} files yet. It reads .tdms, .csv and catman .bin.")

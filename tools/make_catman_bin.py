"""Write a small catman binary (.bin) file with the same layout catman uses
(format ID 5012), for tests and sample-data. Our own synthetic signals.

    python tools\\make_catman_bin.py sample-data\\CATMAN-SAMPLE.bin
"""
import struct
import sys

import numpy as np


def _s(text):
    b = text.encode("cp1252")
    return struct.pack("<h", len(b)) + b


def write_catman_bin(path, channels, comment="Mag-D View catman sample", file_id=5012,
                     date=46370.5):
    """channels: list of dicts with name, unit, data (numpy array), dt (s, 0 for none),
    optional fmt (0 numeric), width (8 or 4; others written as raw bytes)."""
    head = struct.pack("<hi", file_id, 0) + _s(comment) + b"".join(_s(" ") for _ in range(32))
    nch = len(channels)
    maxlen = max(len(c["data"]) for c in channels)
    head += struct.pack("<hi", nch, maxlen)
    ptr_at = len(head)
    head += b"\0" * (4 * nch) + struct.pack("<i", 0)   # pointers, reduction factor
    ptrs = []
    blobs = []
    for k, c in enumerate(channels):
        width = c.get("width", 8)
        fmt = c.get("fmt", 0)
        data = np.asarray(c["data"])
        if fmt == 0 and width in (8, 4):
            raw = data.astype("<f8" if width == 8 else "<f4").tobytes()
        else:
            raw = data.tobytes()
        n = len(raw) // max(width, 1)
        ext = bytearray(148)
        struct.pack_into("<dd", ext, 0, date, c.get("dt", 0.0) * 1000.0)
        ext[137] = 0 if width == 8 else 1
        ptrs.append(len(head) + 2)
        head += (struct.pack("<hi", k + 1, n) + _s(c["name"]) + _s(c.get("unit", "")) + _s("")
                 + struct.pack("<hhd", fmt, width, date) + struct.pack("<i", len(ext)) + bytes(ext)
                 + bytes(3) + struct.pack("<h", 0) + _s("") + struct.pack("<i", 68) + b" " * 68)
        blobs.append(raw)
    head = bytearray(head)
    struct.pack_into("<i", head, 2, len(head))
    struct.pack_into(f"<{nch}i", head, ptr_at, *ptrs)
    trailer = struct.pack("<h", 4001) + b"".join(_s("0.00000") for _ in channels)
    with open(path, "wb") as f:
        f.write(head)
        for b in blobs:
            f.write(b)
        f.write(trailer)


def sample_channels():
    """A short hot-fire-like run: 1 kHz pressures and thrust, 100 Hz temperature,
    each rate with its catman time channel, starting at T-2 s."""
    fast = 1e-3
    slow = 1e-2
    t = -2.0 + np.arange(8000) * fast
    ts = -2.0 + np.arange(800) * slow
    rng = np.random.default_rng(7)
    burn = np.clip((t - 0.0) / 0.2, 0, 1) * (t < 4.0)
    pc = 1.0 + 40.0 * burn + rng.normal(0, 0.15, t.size)
    pc[int((1.5 + 2.0) / fast)] += 6.0              # one-sample spike at 1.5 s
    thrust = 0.02 + 2.4 * burn + rng.normal(0, 0.01, t.size)
    burns = np.clip(ts / 0.2, 0, 1) * (ts < 4.0)
    tinj = 293.0 - 140.0 * burns + rng.normal(0, 0.3, ts.size)
    return [
        dict(name="Time  1 - default sample rate", unit="s", data=t, dt=fast),
        dict(name="Pc chamber", unit="bar", data=pc, dt=fast),
        dict(name="Thrust", unit="kN", data=thrust, dt=fast),
        dict(name="Time  2 - slow sample rate", unit="s", data=ts, dt=slow, width=4),
        dict(name="T injector", unit="K", data=tinj, dt=slow, width=4),
    ]


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "CATMAN-SAMPLE.bin"
    write_catman_bin(out, sample_channels())
    print("wrote", out)

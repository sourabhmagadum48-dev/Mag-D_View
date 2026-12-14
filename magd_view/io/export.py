"""Write a time range of channels to CSV."""
import numpy as np


def export_csv(path, channels, ta, tb):
    ta, tb = sorted((ta, tb))
    same = len({(round(c.t0, 12), c.dt) for c in channels}) == 1
    with open(path, "w", newline="", encoding="utf-8") as fh:
        if same:
            c0 = channels[0]
            a, b = c0.index(ta), c0.index(tb) + 1
            t = c0.t0 + np.arange(a, b) * c0.dt
            cols = [t] + [c.data[a:b].astype(np.float64) for c in channels]
            fh.write(",".join(["Time (s)"] + [c.label for c in channels]) + "\n")
            np.savetxt(fh, np.column_stack(cols), delimiter=",", fmt="%.9g")
            return b - a
        # channels at different rates: a time column per channel, padded
        parts, heads = [], []
        for c in channels:
            a, b = c.index(ta), c.index(tb) + 1
            parts += [c.t0 + np.arange(a, b) * c.dt, c.data[a:b].astype(np.float64)]
            heads += [f"Time {c.name} (s)", c.label]
        n = max(len(p) for p in parts)
        cols = [np.pad(p, (0, n - len(p)), constant_values=np.nan) for p in parts]
        fh.write(",".join(heads) + "\n")
        np.savetxt(fh, np.column_stack(cols), delimiter=",", fmt="%.9g")
        return n

"""Min/max summary pyramid.

Level k keeps the min and max of every block of BLOCK**k samples, so a
zoomed-out view reads at most about BLOCK values per pixel column instead of
the raw samples. NaN gaps are ignored (fmin/fmax).
"""
import numpy as np

BLOCK = 64


def build_pyramid(data, block=BLOCK, min_len=256):
    """Return [(size, mins, maxs), ...] from fine to coarse."""
    levels = []
    mn = mx = data
    size = 1
    while len(mn) >= block * 2:
        idx = np.arange(0, len(mn), block)
        mn = np.fmin.reduceat(mn, idx)
        mx = np.fmax.reduceat(mx, idx)
        size *= block
        levels.append((size, mn, mx))
        if len(mn) < min_len:
            break
    return levels


def pyramid_bytes(levels):
    return sum(a.nbytes + b.nbytes for _, a, b in levels)

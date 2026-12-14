"""Make a large TDMS file for timing: python tools/make_big.py OUT.tdms CHANNELS MINUTES
Writes float32 waveforms at 10 kHz in 20 s segments, with a one-sample spike per channel."""
import sys

import numpy as np
from nptdms import ChannelObject, GroupObject, TdmsWriter


def main():
    out, nch, minutes = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
    fs, seg = 10_000, 200_000
    rng = np.random.default_rng(3)
    t = np.arange(seg) / fs
    base = [np.float32(10 + 5 * np.sin(2 * np.pi * (0.2 + k * 0.05) * t)) for k in range(nch)]
    with TdmsWriter(out) as w:
        for s in range(int(minutes * 60 * fs / seg)):
            objs = [GroupObject("Big")]
            for k in range(nch):
                d = base[k] + rng.standard_normal(seg, dtype=np.float32) * 0.2
                if s == 7:
                    d[123_457 + k] += 25  # one-sample spike
                objs.append(ChannelObject("Big", f"CH{k + 1:02d}", d,
                            properties={"wf_increment": 1 / fs, "wf_start_offset": 0.0, "unit_string": "bar" if k % 2 else "kN"}))
            w.write_segment(objs)


if __name__ == "__main__":
    main()

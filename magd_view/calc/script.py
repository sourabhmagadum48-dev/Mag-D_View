"""Running a user's Python script on the loaded channels (no Qt here).

What a script sees (already defined, no imports needed):
  ch           every channel by name: ch["Pc chamber"], ch.names()
  C1, C2       cursor times (s);  VIEW = (start, end) of the time in view
  np           NumPy
  align(a, b, ...)                 -> t, ya, yb, ...  on one time base (fastest input)
  add_channel(name, y, like=ch)    or add_channel(name, y, t0=0, dt=0.001, unit="bar")
  figure("title")                  -> fig.plot(x, y, name=...), fig.scatter(x, y), x="..", y=".."
  print(...)                       goes to the Output pane

A script is ordinary Python with the user's rights on the PC. The app asks before running a
script that came from somewhere else (see the script panel). Loaded data is handed over
read-only, so a script can't change the test data; it can only add channels and plots.
"""
import ctypes
import hashlib
import math
import time
import traceback
from dataclasses import dataclass, field

import numpy as np

from . import CALC_GROUP
from . import timebase as tb
from .formula import FormulaError, find_channel
from ..model.channel import Channel

SCRIPT_FILE = "<script>"


class ScriptError(Exception):
    pass


class Sig:
    """One channel as a script sees it: .name .unit .t0 .dt .n .y (read-only) .t"""

    def __init__(self, name, unit, t0, dt, y, key=""):
        self.name, self.unit, self.t0, self.dt = name, unit, float(t0), float(dt)
        y = np.asarray(y).view()      # a view, so the loaded data itself is untouched
        y.flags.writeable = False
        self.y = y
        self.key = key or name

    # the names timebase.py uses
    @property
    def data(self):
        return self.y

    @property
    def n(self):
        return len(self.y)

    @property
    def t_end(self):
        return self.t0 + (self.n - 1) * self.dt

    @property
    def t(self):
        return self.t0 + np.arange(self.n) * self.dt

    def __len__(self):
        return self.n

    def __repr__(self):
        return f"<{self.name} ({self.unit}), {self.n} samples, {tb.rate_text(self.dt)}, from {self.t0:g} s>"

    def _index(self, t):
        return int(np.clip(math.ceil((t - self.t0) / self.dt - 1e-9), 0, self.n))

    def between(self, ta, tb_):
        """The part of the channel from time ta to time tb."""
        ta, tb_ = sorted((float(ta), float(tb_)))
        a = self._index(ta)
        b = int(np.clip(math.floor((tb_ - self.t0) / self.dt + 1e-9), -1, self.n - 1)) + 1
        b = max(a, b)
        return Sig(self.name, self.unit, self.t0 + a * self.dt, self.dt, self.y[a:b], self.key)

    def at(self, t):
        """Value at time t (nearest sample)."""
        i = int(np.clip(np.rint((t - self.t0) / self.dt), 0, self.n - 1))
        return float(self.y[i])

    def resample(self, dt):
        """The channel on a new sample interval dt (linear interpolation)."""
        g = tb.make_grid([self], {"rate": 1.0 / float(dt)})
        return Sig(self.name, self.unit, g.t0, g.dt, tb.sample(self, g), self.key)


class ChannelMap:
    """ch["name"], ch["Group/name"], ch.names(), "name" in ch, for c in ch."""

    def __init__(self, sigs):
        self._sigs = sigs

    def __getitem__(self, name):
        try:
            return find_channel(str(name), self._sigs)
        except FormulaError as e:
            raise KeyError(str(e)) from None

    def __contains__(self, name):
        try:
            self[name]
            return True
        except KeyError:
            return False

    def __iter__(self):
        return iter(self._sigs)

    def __len__(self):
        return len(self._sigs)

    def names(self):
        return [s.name for s in self._sigs]


def align(*sigs, dt=None):
    """Put channels on one time base: returns t, y1, y2, ... over the time all of them cover.
    The fastest channel's rate is used unless dt is given."""
    if not sigs:
        raise ScriptError("align() needs at least one channel.")
    spec = "fastest" if dt is None else {"rate": 1.0 / float(dt)}
    try:
        g = tb.make_grid(list(sigs), spec)
    except tb.TimeBaseError as e:
        raise ScriptError(str(e)) from None
    return (g.times(),) + tuple(tb.sample(s, g) for s in sigs)


@dataclass
class Figure:
    title: str
    items: list = field(default_factory=list)
    xlabel: str = ""
    ylabel: str = ""

    def _add(self, kind, x, y, name, xl, yl):
        x = np.asarray(x, dtype=np.float64).ravel()
        y = np.asarray(y, dtype=np.float64).ravel()
        if x.size != y.size:
            raise ScriptError(f"figure '{self.title}': x has {x.size} values and y has {y.size}.")
        self.items.append({"kind": kind, "x": x.copy(), "y": y.copy(), "name": str(name or "")})
        if xl:
            self.xlabel = str(xl)
        if yl:
            self.ylabel = str(yl)
        return self

    def plot(self, xs, ys=None, /, name="", x="", y=""):
        """A line. fig.plot(y) uses 0, 1, 2 ... for x. x="..." and y="..." set the axis titles."""
        if ys is None:
            xs, ys = np.arange(len(np.ravel(xs))), xs
        return self._add("line", xs, ys, name, x, y)

    def scatter(self, xs, ys, /, name="", x="", y=""):
        """Dots. x="..." and y="..." set the axis titles."""
        return self._add("dots", xs, ys, name, x, y)


@dataclass
class NewChannel:
    name: str
    unit: str
    t0: float
    dt: float
    y: np.ndarray
    strip: object = None


@dataclass
class Result:
    channels: list = field(default_factory=list)
    figures: list = field(default_factory=list)
    output: list = field(default_factory=list)
    error: str = ""
    error_line: int = 0
    stopped: bool = False
    seconds: float = 0.0


def code_hash(code):
    return hashlib.sha256(code.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def run(code, chans, cursors=(0.0, 0.0), view=(0.0, 0.0), data_range="all",
        name="script", out=None):
    """Run a script. data_range: "all", "view" or "cursors" (the channels handed to the script
    are cut to that time). out(text) gets printed text as it comes. Returns a Result."""
    res = Result()
    t_start = time.perf_counter()
    rng = {"view": view, "cursors": cursors}.get(data_range)
    sigs = []
    for c in chans:
        s = Sig(c.name, c.unit, c.t0, c.dt, c.data, c.key)
        if rng is not None:
            s = s.between(*rng)
        sigs.append(s)
    taken = {c.name for c in chans if c.kind != "script" or c.formula != name}

    def say(*args, sep=" ", end="\n", **_):
        text = sep.join(str(a) for a in args) + end
        res.output.append(text)
        if out:
            out(text)

    def add_channel(cname, y, like=None, t0=None, dt=None, unit=None, strip=None):
        cname = str(cname).strip()
        if not cname or "[" in cname or "]" in cname or "/" in cname:
            raise ScriptError(f"add_channel: {cname!r} can't be a channel name (no [ ] or /).")
        if cname in taken:
            raise ScriptError(f"add_channel: there's already a channel called {cname}.")
        if any(n.name == cname for n in res.channels):
            raise ScriptError(f"add_channel: {cname} was added twice.")
        y = np.asarray(y, dtype=np.float64).ravel()
        if y.size < 1:
            raise ScriptError(f"add_channel {cname}: no values.")
        if like is not None:
            t0 = like.t0 if t0 is None else t0
            dt = like.dt if dt is None else dt
            unit = like.unit if unit is None else unit
        if dt is None or not (float(dt) > 0):
            raise ScriptError(f"add_channel {cname}: give like=a channel, or dt= (seconds per sample).")
        res.channels.append(NewChannel(cname, str(unit or ""), float(t0 or 0.0), float(dt),
                                       y.astype(np.float32), strip))

    def figure(title="Script plot"):
        f = Figure(str(title))
        res.figures.append(f)
        return f

    env = {"__name__": "__main__", "__builtins__": __builtins__, "np": np, "ch": ChannelMap(sigs),
           "C1": float(cursors[0]), "C2": float(cursors[1]), "VIEW": tuple(map(float, view)),
           "align": align, "add_channel": add_channel, "figure": figure, "print": say}
    try:
        compiled = compile(code, SCRIPT_FILE, "exec")
        with np.errstate(all="ignore"):
            exec(compiled, env)
    except KeyboardInterrupt:
        res.stopped = True
        res.error = "Stopped."
    except SyntaxError as e:
        res.error = f"Line {e.lineno}: {e.msg}"
        res.error_line = e.lineno or 0
    except BaseException as e:   # the script's own error, shown in Output
        res.error_line = _script_line(e)
        where = f"Line {res.error_line}: " if res.error_line else ""
        res.error = f"{where}{type(e).__name__}: {e}"
    if res.error:
        res.channels, res.figures = [], []   # nothing is added from a script that failed
    res.seconds = time.perf_counter() - t_start
    return res


def _script_line(exc):
    line = 0
    for fr in traceback.extract_tb(exc.__traceback__):
        if fr.filename == SCRIPT_FILE:
            line = fr.lineno
    return line


def interrupt(thread_ident):
    """Stop a running script by raising KeyboardInterrupt in its thread (between Python steps)."""
    if not thread_ident:
        return False
    n = ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(thread_ident),
                                                   ctypes.py_object(KeyboardInterrupt))
    return n == 1


def to_channel(nc, script_name):
    return Channel(name=nc.name, group=CALC_GROUP, unit=nc.unit, t0=nc.t0, dt=nc.dt, data=nc.y,
                   source="script", kind="script", formula=script_name)

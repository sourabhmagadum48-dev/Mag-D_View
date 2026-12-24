"""Formula channels: a small, safe expression language over channels (no Qt here).

The formula is parsed with Python's ast module and every node is checked against an allow-list:
numbers, channel names, the functions in FUNCS, the constants in CONSTS, arithmetic and
comparisons. There is no attribute access, indexing, import, string or lambda, so a formula
can't run code. It is worked out with NumPy in float64 and stored as float32.

Channels: [Any name] in square brackets, or a bare name when it has no spaces.
[Group/Name] picks one of two channels with the same name.
"""
import ast
import math
import re
from dataclasses import dataclass, field

import numpy as np

from . import CALC_GROUP
from . import timebase as tb
from ..model.channel import Channel

MAX_LEN = 4000
MAX_NODES = 600

CONSTS = {"pi": math.pi, "e": math.e, "g0": 9.80665}

# name: (number of values, description shown in the dialog)
FUNC_HELP = {
    "abs": (1, "abs(x)", "size, without sign"),
    "sqrt": (1, "sqrt(x)", "square root"),
    "exp": (1, "exp(x)", "e to the power x"),
    "log": (1, "log(x)", "natural log"),
    "log10": (1, "log10(x)", "log base 10"),
    "sin": (1, "sin(x)", "sine, radians"),
    "cos": (1, "cos(x)", "cosine, radians"),
    "tan": (1, "tan(x)", "tangent, radians"),
    "atan2": (2, "atan2(y, x)", "angle of (x, y), radians"),
    "min": (2, "min(a, b)", "smaller of the two, sample by sample"),
    "max": (2, "max(a, b)", "larger of the two, sample by sample"),
    "clip": (3, "clip(x, lo, hi)", "x held between lo and hi"),
    "where": (3, "where(cond, a, b)", "a where cond is true, else b"),
    "deriv": (1, "deriv(x)", "rate of change, per second"),
    "integ": (1, "integ(x)", "running integral from the start (x times seconds)"),
    "smooth": (2, "smooth(x, s)", "moving mean over s seconds"),
    "tare": (2, "tare(x, s)", "x minus its mean over the first s seconds"),
    "shift": (2, "shift(x, s)", "x moved later by s seconds"),
}

OPS_HELP = [("+  -  *  /  **", "add, subtract, multiply, divide, power"),
            ("<  >  <=  >=  ==  !=", "compare: 1 where true, 0 where not"),
            ("pi  e  g0", "constants (g0 = 9.80665)")]

_BINOPS = {ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply, ast.Div: np.divide,
           ast.Pow: np.power, ast.Mod: np.mod}
_CMPOPS = {ast.Lt: np.less, ast.Gt: np.greater, ast.LtE: np.less_equal, ast.GtE: np.greater_equal,
           ast.Eq: np.equal, ast.NotEq: np.not_equal}
_REF = re.compile(r"\[([^\[\]]*)\]")


class FormulaError(ValueError):
    def __init__(self, msg, pos=None):
        super().__init__(msg)
        self.pos = pos


@dataclass
class Parsed:
    text: str
    tree: ast.Expression
    refs: dict                 # variable name -> Channel
    inputs: list = field(default_factory=list)   # channels in order of first use


def find_channel(name, chans):
    """The channel called `name` (or Group/Name). Raises FormulaError when none or two match."""
    name = name.strip()
    hits = [c for c in chans if c.name == name]
    if len(hits) == 1:
        return hits[0]
    keyed = [c for c in chans if c.key == name]
    if keyed:
        return keyed[0]
    if len(hits) > 1:
        raise FormulaError(f"Two channels are called {name}: write [{hits[0].key}] or [{hits[1].key}].")
    low = [c for c in chans if c.name.lower() == name.lower()]
    if len(low) == 1:
        return low[0]
    raise FormulaError(f"Unknown channel [{name}].")


def parse(text, chans):
    """Check a formula and resolve its channels. Raises FormulaError with a plain message."""
    text = (text or "").strip()
    if not text:
        raise FormulaError("Type a formula, for example [P tank LOX] - [Pc chamber].")
    if len(text) > MAX_LEN:
        raise FormulaError(f"The formula is longer than {MAX_LEN} characters.")
    refs, names = {}, {}

    def sub(m):
        nm = m.group(1).strip()
        if not nm:
            raise FormulaError("Empty [ ]: put a channel name inside.", m.start())
        ch = find_channel(nm, chans)
        var = names.get(ch.key)
        if var is None:
            var = f"_c{len(names)}"
            names[ch.key] = var
            refs[var] = ch
        return var
    expr = _REF.sub(sub, text)
    if "[" in expr or "]" in expr:
        raise FormulaError("A [ has no matching ] (or the other way round).")
    expr = expr.replace("\n", " ").replace("\r", " ")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as e:
        where = f" near column {e.offset}" if e.offset and e.offset <= len(expr) else ""
        raise FormulaError(f"The formula isn't complete or has a typo{where}.", e.offset)
    count = 0
    func_names = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    for node in ast.walk(tree):
        count += 1
        if count > MAX_NODES:
            raise FormulaError("The formula is too long.")
        if id(node) in func_names and isinstance(node, ast.Name):
            continue    # checked with its call
        _check_node(node, refs, chans, names)
    inputs = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Name) and id(node) not in func_names and node.id in refs
                and refs[node.id] not in inputs):
            inputs.append(refs[node.id])
    if not inputs:
        raise FormulaError("Use at least one channel, for example [Thrust] * 1000.")
    return Parsed(text, tree, refs, inputs)


def _check_node(node, refs, chans, names):
    ok = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Compare, ast.Call, ast.Name, ast.Constant,
          ast.Load, ast.USub, ast.UAdd) + tuple(_BINOPS) + tuple(_CMPOPS)
    if not isinstance(node, ok):
        what = {ast.Attribute: "dots (.)", ast.Subscript: "indexing [ ] after a value",
                ast.Lambda: "lambda", ast.BoolOp: "and / or (use where or *)",
                ast.IfExp: "if / else (use where)"}.get(type(node), type(node).__name__)
        raise FormulaError(f"Formulas can't use {what}.", getattr(node, "col_offset", None))
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise FormulaError("Only numbers can be written in a formula (no text).", node.col_offset)
    elif isinstance(node, ast.Name):
        if node.id in refs or node.id in CONSTS:
            return
        if node.id in FUNC_HELP:
            raise FormulaError(f"{node.id} needs brackets, like {FUNC_HELP[node.id][1]}.", node.col_offset)
        ch = find_channel(node.id, chans)    # a bare channel name
        var = names.get(ch.key)
        if var is None:
            var = f"_c{len(names)}"
            names[ch.key] = var
            refs[var] = ch
        refs[node.id] = ch
    elif isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNC_HELP:
            nm = node.func.id if isinstance(node.func, ast.Name) else "that"
            raise FormulaError(f"Unknown function {nm}. The list on the right shows the ones there are.",
                               node.col_offset)
        if node.keywords:
            raise FormulaError(f"{node.func.id} takes plain values, no name=value.", node.col_offset)
        want = FUNC_HELP[node.func.id][0]
        if len(node.args) != want or any(isinstance(a, ast.Starred) for a in node.args):
            raise FormulaError(f"{node.func.id} needs {want} value{'s' if want > 1 else ''}: "
                               f"{FUNC_HELP[node.func.id][1]}.", node.col_offset)


@dataclass
class Plan:
    grid: tb.Grid
    inputs: list
    resampled: list

    @property
    def nbytes(self):
        return self.grid.n * 4

    def summary(self):
        g = self.grid
        rates = sorted({tb.rate_text(c.dt) for c in self.inputs})
        n_in = len(self.inputs)
        parts = [f"{n_in} input{'s' if n_in > 1 else ''}, "
                 + (f"all {rates[0]}" if len(rates) == 1 and n_in > 1 else
                    rates[0] if len(rates) == 1 else ", ".join(rates))]
        if self.resampled:
            parts.append(", ".join(self.resampled) + f" interpolated to {tb.rate_text(g.dt)}")
        parts.append(f"{g.n:,} samples, {g.t0:.6g} to {g.t_end:.6g} s")
        mb = self.nbytes / 1e6
        parts.append(f"{mb:.1f} MB" if mb >= 0.1 else f"{self.nbytes / 1e3:.0f} kB")
        return "  ·  ".join(parts)


def plan(parsed, spec="fastest", chans=None):
    ref = None
    if isinstance(spec, dict) and "channel" in spec:
        ref = find_channel(spec["channel"], chans or parsed.inputs)
    try:
        grid = tb.make_grid(parsed.inputs, spec, ref)
    except tb.TimeBaseError as e:
        raise FormulaError(str(e))
    return Plan(grid, parsed.inputs, tb.resampled(parsed.inputs, grid))


def _arr(x, n):
    return np.full(n, float(x)) if np.ndim(x) == 0 else x


def _seconds(x, what):
    if np.ndim(x) != 0:
        raise FormulaError(f"The seconds in {what} must be a number, not a channel.")
    return float(x)


def evaluate_parsed(parsed, pl):
    g = pl.grid
    n, dt = g.n, g.dt
    values = {}
    for var, ch in parsed.refs.items():
        if ch.key not in values:
            values[ch.key] = tb.sample(ch, g)

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant):
            return np.float64(node.value)
        if isinstance(node, ast.Name):
            if node.id in CONSTS:
                return np.float64(CONSTS[node.id])
            return values[parsed.refs[node.id].key]
        if isinstance(node, ast.UnaryOp):
            v = ev(node.operand)
            return -v if isinstance(node.op, ast.USub) else +v
        if isinstance(node, ast.BinOp):
            return _BINOPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.Compare):
            left = ev(node.left)
            out = None
            for op, comp in zip(node.ops, node.comparators):
                right = ev(comp)
                r = _CMPOPS[type(op)](left, right)
                out = r if out is None else np.logical_and(out, r)
                left = right
            return np.asarray(out, dtype=np.float64)
        if isinstance(node, ast.Call):
            f = node.func.id
            a = [ev(x) for x in node.args]
            if f == "abs":
                return np.abs(a[0])
            if f in ("sqrt", "exp", "log10", "sin", "cos", "tan"):
                return getattr(np, f)(a[0])
            if f == "log":
                return np.log(a[0])
            if f == "atan2":
                return np.arctan2(a[0], a[1])
            if f == "min":
                return np.minimum(a[0], a[1])
            if f == "max":
                return np.maximum(a[0], a[1])
            if f == "clip":
                return np.minimum(np.maximum(a[0], a[1]), a[2])
            if f == "where":
                return np.where(np.asarray(a[0]) != 0, a[1], a[2])
            x = _arr(a[0], n)
            if f == "deriv":
                return np.gradient(x, dt) if n > 1 else np.zeros(n)
            if f == "integ":
                out = np.zeros(n)
                if n > 1:
                    out[1:] = np.cumsum((x[1:] + x[:-1]) * 0.5 * dt)
                return out
            s = _seconds(a[1], f)
            if f == "smooth":
                return moving_mean(x, max(1, int(round(s / dt))))
            if f == "tare":
                k = max(1, min(n, int(round(s / dt))))
                return x - np.nanmean(x[:k])
            if f == "shift":
                k = int(round(s / dt))
                out = np.full(n, np.nan)
                if 0 <= k < n:
                    out[k:] = x[:n - k]
                elif -n < k < 0:
                    out[:n + k] = x[-k:]
                return out
        raise FormulaError("Formulas can't use that.")   # not reached after parse()

    with np.errstate(all="ignore"):
        y = ev(parsed.tree)
    y = np.broadcast_to(np.asarray(y, dtype=np.float64), (n,))
    return y


def moving_mean(x, k):
    """Centred moving mean over k samples; the ends use the samples there are."""
    if k <= 1:
        return np.asarray(x, dtype=np.float64).copy()
    x = np.asarray(x, dtype=np.float64)
    c = np.concatenate(([0.0], np.cumsum(np.nan_to_num(x))))
    n = len(x)
    i = np.arange(n)
    lo = np.clip(i - k // 2, 0, n)
    hi = np.clip(i - k // 2 + k, 0, n)
    return (c[hi] - c[lo]) / np.maximum(hi - lo, 1)


def check(text, chans, spec="fastest"):
    """Parse and plan without computing: (Parsed, Plan). Raises FormulaError."""
    p = parse(text, chans)
    return p, plan(p, spec, chans)


def compute(name, unit, text, chans, spec="fastest"):
    """Make the formula channel. Raises FormulaError."""
    name = (name or "").strip()
    if not name:
        raise FormulaError("Give the channel a name.")
    if "[" in name or "]" in name or "/" in name:
        raise FormulaError("A channel name can't have [ ] or /.")
    p, pl = check(text, chans, spec)
    y = evaluate_parsed(p, pl)
    g = pl.grid
    ch = Channel(name=name, group=CALC_GROUP, unit=(unit or "").strip(), t0=g.t0, dt=g.dt,
                 data=y.astype(np.float32), source="formula",
                 samples_axis=all(c.samples_axis for c in p.inputs),
                 kind="formula", formula=p.text,
                 calc={"timebase": spec if spec is not None else "fastest",
                       "inputs": [c.key for c in p.inputs]})
    return ch


def depends_on(ch, key, chans, _seen=None):
    """True when calculated channel ch uses channel `key`, directly or through other channels."""
    _seen = _seen or set()
    if ch.key in _seen:
        return False
    _seen.add(ch.key)
    for k in ch.calc.get("inputs", []):
        if k == key:
            return True
        sub = next((c for c in chans if c.key == k), None)
        if sub is not None and sub.calculated and depends_on(sub, key, chans, _seen):
            return True
    return False


def usable_inputs(chans, editing_key=None):
    """Channels a formula may use: all but the one being edited and those that depend on it."""
    if editing_key is None:
        return list(chans)
    return [c for c in chans if c.key != editing_key and not depends_on(c, editing_key, chans)]


def recompute(ch, chans):
    """A new copy of formula channel ch from the current channels (keeps colour and strip)."""
    new = compute(ch.name, ch.unit, ch.formula, usable_inputs(chans, ch.key), ch.calc.get("timebase"))
    new.color, new.strip, new.visible = ch.color, ch.strip, ch.visible
    return new

"""Saving formula channels: with the data file (in <file>.magd.json, next to markers and limits)
and as calculation sets (.magdcalc.json) to reuse on another test. No Qt here.

Only formulas are saved. Script channels are not: they come back when the script is run again.
"""
import json
import os

from ..model import marks
from . import formula

SET_EXT = ".magdcalc.json"


def entry(ch):
    """What is saved for one formula channel."""
    return {"name": ch.name, "unit": ch.unit, "formula": ch.formula,
            "timebase": ch.calc.get("timebase", "fastest"), "color": ch.color}


def entries(chans):
    return [entry(c) for c in chans if c.kind == "formula"]


def _read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return {}


def save_with_file(data_path, chans):
    """Write the formulas into the data file's .magd.json, keeping its markers and limits."""
    p = marks.sidecar_path(data_path)
    doc = _read(p) or {"app": "Mag-D View", "version": 1, "file": os.path.basename(data_path)}
    doc["calculations"] = entries(chans)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1)
    return p


def load_with_file(data_path):
    """The formulas saved with a data file ([] when there are none)."""
    p = marks.sidecar_path(data_path)
    if not os.path.exists(p):
        return []
    return _clean(_read(p).get("calculations", []))


def export_set(path, chans):
    if not path.endswith(SET_EXT):
        path += SET_EXT
    doc = {"app": "Mag-D View", "kind": "calculation set", "version": 1, "calculations": entries(chans)}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1)
    return path


def import_set(path):
    doc = _read(path)
    if not isinstance(doc, dict) or "calculations" not in doc:
        raise ValueError("This isn't a Mag-D View calculation set.")
    return _clean(doc["calculations"])


def _clean(items):
    out = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict) or not it.get("name") or not it.get("formula"):
            continue
        tbs = it.get("timebase", "fastest")
        if not (tbs in ("fastest", "slowest") or (isinstance(tbs, dict) and
                                                   ({"channel"} == set(tbs) or {"rate"} == set(tbs)))):
            tbs = "fastest"
        out.append({"name": str(it["name"]), "unit": str(it.get("unit", "")),
                    "formula": str(it["formula"]), "timebase": tbs, "color": str(it.get("color", ""))})
    return out


def rebuild(items, chans):
    """Make channels from saved formulas, in order (a formula may use an earlier one).
    Returns (new channels, [(name, reason) skipped]). Names already in use are skipped."""
    made, skipped = [], []
    have = {c.name for c in chans}
    for it in items:
        if it["name"] in have:
            skipped.append((it["name"], "a channel with that name is already there"))
            continue
        try:
            ch = formula.compute(it["name"], it["unit"], it["formula"], chans + made, it["timebase"])
        except formula.FormulaError as e:
            skipped.append((it["name"], str(e)))
            continue
        if it.get("color"):
            ch.color = it["color"]
        made.append(ch)
        have.add(ch.name)
    return made, skipped

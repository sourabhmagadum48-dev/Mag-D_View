"""Draw a KiCad schematic (.kicad_sch) as SVG from the file's own geometry, in KiCad's default colours.

Returns the SVG plus a list of symbols with their box on the sheet, so the viewer can show the
symbol's fields (reference, value, footprint, datasheet and any others in the file) on hover.
"""
import math, os, html
from . import kicad

COL = dict(bg="#f5f4ef", wire="#009600", body="#840000", fill="#ffffc2", pname="#006464", pnum="#a90000",
           ref="#006464", label="#000000", glabel="#840000", note="#0000c8", bus="#0000c8", sheet="#840000")
PAPER = {"A4": (297, 210), "A3": (420, 297), "A2": (594, 420), "A1": (841, 594), "A0": (1189, 841), "A": (279.4, 215.9),
         "B": (431.8, 279.4), "C": (558.8, 431.8), "D": (863.6, 558.8), "USLetter": (279.4, 215.9), "USLegal": (355.6, 215.9)}


def open_sheet(path):
    kicad._patch_gerbonara()
    from pathlib import Path
    from gerbonara.cad.kicad.schematic import Schematic
    text, portrait = kicad.clean_text(path)
    sch = Schematic.load(text, original_filename=Path(path))
    sch._magd_portrait = portrait
    return sch


def paper_size(path):
    """Sheet size in mm from the file's (paper ...) line: named sizes, portrait, or User w h."""
    import re
    with open(path, encoding="utf-8", errors="replace") as f:
        head = f.read(4000)
    m = re.search(r'\(paper\s+"?([^"\s)]+)"?((?:\s+[\d.]+){0,2})(\s+portrait)?\s*\)', head)
    if not m:
        return 297.0, 210.0
    name, nums, portrait = m.group(1), m.group(2).split(), bool(m.group(3))
    if name.lower() == "user" and len(nums) == 2:
        pw, ph = float(nums[0]), float(nums[1])
    else:
        pw, ph = PAPER.get(name, next((v for k, v in PAPER.items() if k.upper() == name.upper()), (297.0, 210.0)))
    if portrait:
        pw, ph = min(pw, ph), max(pw, ph)
    return pw, ph


def _esc(s):
    return html.escape(str(s), quote=True)


def render(path, colours=None):
    c = dict(COL, **(colours or {}))
    sch = open_sheet(path)
    pw, ph = paper_size(path)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{pw}mm" height="{ph}mm" viewBox="0 0 {pw} {ph}">',
           f'<rect x="0" y="0" width="{pw}" height="{ph}" fill="{c["bg"]}"/>',
           f'<g fill="none" stroke-linecap="round" stroke-linejoin="round" font-family="DejaVu Sans, Arial, sans-serif">']
    def line(pts, col, w=0.1524):
        out.append(f'<polyline points="{" ".join(f"{x:.3f},{y:.3f}" for x, y in pts)}" stroke="{col}" stroke-width="{w}"/>')
    def text(x, y, s, size=1.27, col=c["label"], rot=0, anchor="middle", base="central", bold=False):
        if not s: return
        tr = f' transform="rotate({-rot:g} {x:.3f} {y:.3f})"' if rot else ""
        out.append(f'<text x="{x:.3f}" y="{y:.3f}" font-size="{size*1.0:.3f}" fill="{col}" stroke="none" text-anchor="{anchor}" '
                   f'dominant-baseline="{base}"{" font-weight=\"bold\"" if bold else ""}{tr}>{_esc(s)}</text>')
    for w in sch.wires:
        line([(p.x, p.y) for p in w.points], c["wire"])
    for b in getattr(sch, "buses", []) or []:
        line([(p.x, p.y) for p in b.points], c["bus"], 0.3)
    for pl in getattr(sch, "polylines", []) or []:
        line([(p.x, p.y) for p in pl.points], c["note"], 0.15)
    for r in getattr(sch, "rectangles", []) or []:
        try:
            x0, y0, x1, y1 = r.start.x, r.start.y, r.end.x, r.end.y
            out.append(f'<rect x="{min(x0,x1):.3f}" y="{min(y0,y1):.3f}" width="{abs(x1-x0):.3f}" height="{abs(y1-y0):.3f}" stroke="{c["note"]}" stroke-width="0.15"/>')
        except Exception:
            pass
    libs = {}
    for s in getattr(sch.lib_symbols, "symbols", []) or []:
        libs[getattr(s, "raw_name", None) or s.name] = s
    symbols = []
    for inst in sch.symbols:
        lib = libs.get(inst.lib_id) or libs.get(str(inst.lib_id).split(":")[-1])
        if lib is None:
            continue
        m = _matrix(inst)
        unit = int(inst.unit or 1)
        hide_names = bool(getattr(lib.pin_names, "hide", False)) if lib.pin_names else False
        hide_nums = bool(getattr(lib.pin_numbers, "hide", False)) if lib.pin_numbers else False
        name_off = getattr(lib.pin_names, "offset", 0.508) if lib.pin_names else 0.508
        name_off = 0.508 if name_off is None else name_off
        xs, ys = [], []
        def tf(x, y):
            X, Y = inst.at.x + m[0][0] * x + m[0][1] * y, inst.at.y + m[1][0] * x + m[1][1] * y
            xs.append(X); ys.append(Y); return X, Y
        for u in lib.units:
            if u.unit_index not in (0, unit) or getattr(u, "demorgan_style", 1) not in (0, 1):
                continue
            for r in u.rectangles:
                a, b = tf(r.start.x, r.start.y), tf(r.end.x, r.end.y)
                out.append(f'<rect x="{min(a[0],b[0]):.3f}" y="{min(a[1],b[1]):.3f}" width="{abs(b[0]-a[0]):.3f}" height="{abs(b[1]-a[1]):.3f}" '
                           f'fill="{_fill(r, c)}" stroke="{c["body"]}" stroke-width="0.254"/>')
            for pl in u.polylines:
                pts = [tf(p.x, p.y) for p in pl.points]
                f = _fill(pl, c)
                if f != "none" and len(pts) > 2:
                    out.append(f'<polygon points="{" ".join(f"{x:.3f},{y:.3f}" for x, y in pts)}" fill="{f}" stroke="none"/>')
                line(pts, c["body"], 0.254)
            for ci in u.circles:
                cx, cy = tf(ci.center.x, ci.center.y)
                out.append(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{ci.radius:.3f}" fill="{_fill(ci, c)}" stroke="{c["body"]}" stroke-width="0.254"/>')
            for a_ in u.arcs:
                p1, p2, p3 = [tf(q.x, q.y) for q in (a_.start, a_.mid, a_.end)]
                line(_arc_points(p1, p2, p3), c["body"], 0.254)
            for pin in u.pins:
                if getattr(pin, "hide", False) or (lib.power and (pin.length or 0) < 0.01):
                    continue
                ang = math.radians(pin.at.rotation or 0)
                s0 = tf(pin.at.x, pin.at.y); s1 = tf(pin.at.x + pin.length * math.cos(ang), pin.at.y + pin.length * math.sin(ang))
                line([s0, s1], c["body"], 0.1524)
                vx, vy = s1[0] - s0[0], s1[1] - s0[1]; L = math.hypot(vx, vy) or 1; vx, vy = vx / L, vy / L
                vertical = abs(vy) > abs(vx)
                nm = _sval(pin.name); nu = _sval(pin.number)
                if lib.power: nm = nu = ""
                if not hide_names and nm and nm != "~":
                    if name_off > 0:
                        tx, ty = s1[0] + vx * (name_off + 0.3), s1[1] + vy * (name_off + 0.3)
                        anchor = ("start" if (vy < 0 if vertical else vx > 0) else "end")
                        text(tx, ty, nm, 1.27, c["pname"], 90 if vertical else 0, anchor)
                    else:
                        mx, my = (s0[0] + s1[0]) / 2, (s0[1] + s1[1]) / 2
                        text(mx - (0.8 if vertical else 0), my - (0 if vertical else 0.8), nm, 1.27, c["pname"], 90 if vertical else 0)
                if not hide_nums and nu:
                    mx, my = (s0[0] + s1[0]) / 2, (s0[1] + s1[1]) / 2
                    if vertical: text(mx - 0.9, my, nu, 1.0, c["pnum"], 90)
                    else: text(mx, my - 0.8, nu, 1.0, c["pnum"])
        fields = {}
        for pr in inst.properties:
            if pr.value not in (None, "", "~"):
                fields[pr.key] = pr.value
            if pr.key not in ("Reference", "Value"):
                continue
            eff = getattr(pr, "effects", None)
            if (eff is not None and getattr(eff, "hide", False)) or getattr(pr, "hide", False):
                continue
            rot = 90 if (pr.at.rotation or 0) % 180 else 0
            text(pr.at.x, pr.at.y, pr.value, 1.27, c["ref"], rot)
        if xs and not lib.power:
            symbols.append(dict(ref=fields.get("Reference", "?"), box=(min(xs), min(ys), max(xs), max(ys)),
                                fields={"Reference": fields.get("Reference", ""), "Value": fields.get("Value", ""),
                                        **{k: v for k, v in fields.items() if k not in ("Reference", "Value")}},
                                lib_id=str(inst.lib_id)))
    for j in sch.junctions:
        r = (j.diameter or 0.9144) / 2 or 0.4572
        out.append(f'<circle cx="{j.at.x:.3f}" cy="{j.at.y:.3f}" r="{r:.3f}" fill="{c["wire"]}" stroke="none"/>')
    for nc in sch.no_connects:
        x, y, k = nc.at.x, nc.at.y, 0.635
        line([(x - k, y - k), (x + k, y + k)], c["note"], 0.2); line([(x - k, y + k), (x + k, y - k)], c["note"], 0.2)
    for lb in sch.local_labels:
        rot = lb.at.rotation or 0
        text(lb.at.x, lb.at.y - 0.4, lb.text, 1.4, c["label"], 90 if rot in (90, 270) else 0, "end" if rot in (180, 270) else "start", "auto")
    for lb in list(sch.global_labels) + list(sch.hierarchical_labels):
        rot = lb.at.rotation or 0
        text(lb.at.x, lb.at.y, lb.text, 1.4, c["glabel"], 90 if rot in (90, 270) else 0, "end" if rot in (180, 270) else "start")
    for t in sch.texts:
        text(t.at.x, t.at.y, t.text, 1.6, c["note"], 90 if (t.at.rotation or 0) % 180 else 0, "start")
    subsheets = []
    for ss in getattr(sch, "subsheets", []) or []:
        try:
            x, y, w, h = ss.at.x, ss.at.y, ss.size.x, ss.size.y
            out.append(f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" fill="#fffcf0" stroke="{c["sheet"]}" stroke-width="0.25"/>')
            nm = fl = ""
            for pr in ss.properties if hasattr(ss, "properties") else []:
                if "name" in pr.key.lower(): nm = pr.value
                if "file" in pr.key.lower(): fl = pr.value
            nm = nm or getattr(ss, "sheet_name", "") or ""
            fl = fl or getattr(ss, "file_name", "") or ""
            text(x, y - 0.8, str(getattr(nm, "value", nm)), 1.5, c["sheet"], 0, "start")
            text(x, y + h + 1.6, str(getattr(fl, "value", fl)), 1.3, c["sheet"], 0, "start")
            subsheets.append(dict(name=str(getattr(nm, "value", nm)), file=str(getattr(fl, "value", fl))))
        except Exception:
            pass
    out.append(f'<rect x="10" y="10" width="{pw-20}" height="{ph-20}" stroke="{c["body"]}" stroke-width="0.15"/>')
    tb = sch.title_block
    title = getattr(tb, "title", "") if tb else ""
    out.append(f'<rect x="{pw-120}" y="{ph-42}" width="110" height="32" stroke="{c["body"]}" stroke-width="0.15"/>')
    text(pw - 118, ph - 30, "Title: " + (title or ""), 2.0, c["label"], 0, "start")
    text(pw - 118, ph - 18, "File: " + os.path.basename(path), 1.5, c["label"], 0, "start")
    for key in ("date", "rev", "company"):
        v = getattr(tb, key, "") if tb else ""
        if v: text(pw - 50, ph - (30 if key == "date" else 18 if key == "rev" else 24), f"{key.title()}: {v}", 1.3, c["label"], 0, "start")
    out.append("</g></svg>")
    return dict(svg="\n".join(out), symbols=symbols, sheets=subsheets, size=(pw, ph), title=title or "")


def _sval(o):
    if o is None: return ""
    if getattr(getattr(o, "effects", None), "hide", False): return ""
    return str(getattr(o, "value", o))


def _fill(o, c):
    f = getattr(o, "fill", None); t = str(getattr(f, "type", "")) if f else ""
    return c["fill"] if "background" in t else (c["body"] if "outline" in t else "none")


def _matrix(inst):
    a = math.radians(inst.at.rotation or 0); co, si = round(math.cos(a)), round(math.sin(a))
    R = [[co, si], [-si, co]]; M0 = [[1, 0], [0, -1]]
    m = [[sum(R[i][k] * M0[k][j] for k in range(2)) for j in range(2)] for i in range(2)]
    if inst.mirror and inst.mirror.x: m = [[m[0][0], m[0][1]], [-m[1][0], -m[1][1]]]
    if inst.mirror and inst.mirror.y: m = [[-m[0][0], -m[0][1]], [m[1][0], m[1][1]]]
    return m


def _arc_points(p1, p2, p3):
    (ax, ay), (bx, by), (cx, cy) = p1, p2, p3
    den = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(den) < 1e-9:
        return [p1, p3]
    ux = ((ax*ax + ay*ay) * (by - cy) + (bx*bx + by*by) * (cy - ay) + (cx*cx + cy*cy) * (ay - by)) / den
    uy = ((ax*ax + ay*ay) * (cx - bx) + (bx*bx + by*by) * (ax - cx) + (cx*cx + cy*cy) * (bx - ax)) / den
    r = math.hypot(ax - ux, ay - uy)
    ang = lambda p: math.atan2(p[1] - uy, p[0] - ux)
    a1, a2, a3 = ang(p1), ang(p2), ang(p3)
    span13 = (a3 - a1) % (2 * math.pi); span12 = (a2 - a1) % (2 * math.pi)
    st, span = (a1, span13) if span12 < span13 else (a3, (a1 - a3) % (2 * math.pi))
    n = max(8, int(span * 20))
    return [(ux + r * math.cos(st + span * i / n), uy + r * math.sin(st + span * i / n)) for i in range(n + 1)]


def sheets_of(path):
    """The root sheet and every sub-sheet file found next to it, in hierarchy order."""
    seen, order = set(), []
    def walk(p):
        if p in seen or not os.path.isfile(p): return
        seen.add(p); order.append(p)
        try:
            sch = open_sheet(p)
            for ss in getattr(sch, "subsheets", []) or []:
                fl = ""
                for pr in getattr(ss, "properties", []) or []:
                    if "file" in pr.key.lower(): fl = pr.value
                fl = fl or getattr(ss, "file_name", "")
                fl = str(getattr(fl, "value", fl))
                if fl: walk(os.path.join(os.path.dirname(p), fl))
        except Exception:
            pass
    walk(path)
    return order

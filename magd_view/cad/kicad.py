"""KiCad boards and schematics: layer drawings, the 3D board with every part's own model, and the schematic.

Board and schematic files are read with gerbonara's KiCad parser. A few gaps in that library are worked
around here (footprint placement and rotation, model scale/offset/rotation, text widths).
"""
import os, re, math, glob
import numpy as np

from .model import Part, Assembly, mesh_facts

KICAD_COLOURS = {"Green": "#2c6e3f", "Red": "#a3262a", "Blue": "#1f4e9a", "Black": "#151515", "White": "#e9e9e4",
                 "Yellow": "#c9b02c", "Purple": "#5b2a86", "Matte Black": "#1b1b1b", "Matte Green": "#2f5f3c"}


def _patch_gerbonara():
    import gerbonara.graphic_primitives as gp
    if getattr(gp, "_magd_patched", False):
        return
    for cls in vars(gp).values():
        if isinstance(cls, type) and hasattr(cls, "to_svg") and "width" in getattr(cls, "__dataclass_fields__", {}):
            orig = cls.to_svg
            def ts(self, *a, _o=orig, **k):
                if isinstance(getattr(self, "width", None), int):
                    object.__setattr__(self, "width", float(self.width))
                return _o(self, *a, **k)
            cls.to_svg = ts
    from gerbonara.cad.kicad import base_types as BT
    class PL(list):
        @property
        def xy(self): return self
    orig_map = BT.PointList.__map__.__func__
    BT.PointList.__map__ = classmethod(lambda kls, obj, parent=None, path='': PL(orig_map(kls, obj, parent=parent, path=path)))
    from gerbonara.cad.kicad import symbols as SY
    SY.PointList = lambda pts: PL(pts)
    # Text strokes: gerbonara 1.6.3's TextMixin.render is broken (undefined names), so draw them here.
    import string
    from gerbonara.cad.kicad.base_types import TextMixin
    from gerbonara.newstroke import Newstroke
    from gerbonara import apertures as ap, graphic_objects as go
    from gerbonara.utils import MM
    def text_render(self, variables={}):
        eff = self.effects
        if not eff or eff.hide or not eff.font:
            return
        txt = string.Template(self.text or "").safe_substitute(variables)
        if not txt.strip():
            return
        font = Newstroke.load()
        aperture = ap.CircleAperture(self.line_width or 0.15, unit=MM)
        rot = math.radians(self.at.rotation or 0)
        mirror = bool(getattr(eff.justify, "mirror", False))
        hs = getattr(eff.justify, "h_str", None) or "center"
        vs = getattr(eff.justify, "v_str", None) or "middle"
        for stroke in font.render(txt, size=self.size or 1.27, h_align=hs, v_align=vs):
            pts = []
            for x, y in stroke:
                if mirror: x = -x
                xr = x * math.cos(rot) + y * math.sin(rot)
                yr = -x * math.sin(rot) + y * math.cos(rot)
                pts.append((self.at.x + xr, -(self.at.y + yr)))
            for p1, p2 in zip(pts[:-1], pts[1:]):
                yield go.Line(*p1, *p2, aperture=aperture, unit=MM)
    TextMixin.render = text_render
    gp._magd_patched = True


# ------------------------------------------------------------------ board -> layer stack
PORTRAIT = re.compile(r'\(paper\s+("[^"]*"|\S+)\s+portrait\s*\)')


FONT_FLAG = re.compile(r'(\(font(?:\s*\([^()]*\))*)\s+(bold|italic)(?=[\s)])')
FONT_COLOR = re.compile(r'(\(font(?:\s*\([^()]*\))*?)\s*\(color [^()]*\)')
KNOCKOUT = re.compile(r'\(layer\s+("[^"]*")\s+knockout\s*\)')


def clean_text(path):
    """The file's text with the few things the parser doesn't know smoothed over (nothing is written back).
    Returns (text, portrait)."""
    with open(path, encoding="utf-8", errors="replace") as f:
        t = f.read()
    portrait = bool(PORTRAIT.search(t))
    t = PORTRAIT.sub(lambda m: f"(paper {m.group(1)})", t)
    t = KNOCKOUT.sub(lambda m: f"(layer {m.group(1)})", t)   # knock-out text drawn as plain text
    for _ in range(2):                                          # KiCad 6/7 bare 'bold' / 'italic' in fonts
        t = FONT_FLAG.sub(lambda m: f"{m.group(1)} ({m.group(2)} yes)", t)
    t = FONT_COLOR.sub(lambda m: m.group(1), t)                 # text colour inside a font: drawn in the default colour
    return t, portrait


def open_board(path):
    _patch_gerbonara()
    from pathlib import Path
    from gerbonara.cad.kicad.pcb import Board
    text, _ = clean_text(path)
    return Board.load(text, original_filename=Path(path))


def board_stack(board):
    """Render the board's copper, mask, silk, paste, outline and drills into a gerbonara LayerStack."""
    import fnmatch
    from itertools import chain
    from gerbonara.layers import LayerStack
    from gerbonara.cad.kicad.pcb import LAYER_MAP_K2G
    from gerbonara.graphic_objects import Region
    from gerbonara.utils import MM
    stack = LayerStack()
    lmap = {k: g for k, g in LAYER_MAP_K2G.items() if g in stack}
    def lay(o):
        l = getattr(o, "layer", None)
        return l if isinstance(l, str) or l is None else getattr(l, "layer", None)
    for obj in chain(board.graphic_objects(text=True, images=False), board.tracks(vias=False), board.zones):
        if type(obj).__name__ == "Zone":
            for fp in (obj.fill_polygons or []):
                if fp.layer in lmap:
                    stack[lmap[fp.layer]].objects.append(Region([(p.x, -p.y) for p in fp.pts], unit=MM, polarity_dark=True))
            continue
        gl = lmap.get(lay(obj))
        if not gl:
            continue
        try:
            for fe in obj.render(variables={}):
                stack[gl].objects.append(fe)
        except Exception:
            pass
    for v in board.vias:
        for glob_ in v.layers or []:
            for L in fnmatch.filter(lmap, glob_):
                for fe in v.render():
                    stack[lmap[L]].objects.append(fe)
        for fe in v.render_drill():
            stack.drill_pth.append(fe)
    for fp in board.footprints:
        kw = dict(y=-2 * fp.at.y, rotation=-2 * math.radians(fp.at.rotation or 0))
        try:
            fp.render(stack, lmap, text=True, variables={"REFERENCE": _prop(fp, "Reference"), "VALUE": _prop(fp, "Value")}, **kw)
        except Exception:
            try:
                fp.render(stack, lmap, text=False, **kw)
            except Exception:
                pass
    _footprint_texts(board, stack, lmap)
    return stack


def _footprint_texts(board, stack, lmap):
    """Reference / value texts that KiCad 8 stores as footprint properties, drawn on their own layers."""
    from gerbonara.newstroke import Newstroke
    from gerbonara import apertures as ap, graphic_objects as go
    from gerbonara.utils import MM
    font = Newstroke.load()
    for fp in board.footprints:
        th = math.radians(fp.at.rotation or 0)
        for p in getattr(fp, "properties", []) or []:
            layer = getattr(p, "layer", None)
            layer = layer if isinstance(layer, str) or layer is None else getattr(layer, "layer", None)
            if layer not in lmap or not p.value or getattr(p, "hide", False):
                continue
            eff = getattr(p, "effects", None)
            if eff is None or getattr(eff, "hide", False) or p.at is None:
                continue
            lx, ly = p.at.x, p.at.y
            ax = fp.at.x + lx * math.cos(th) + ly * math.sin(th)
            ay = fp.at.y - lx * math.sin(th) + ly * math.cos(th)
            a = (p.at.rotation or 0) % 360
            if 90 < a <= 270:          # KiCad keeps text readable: never upside down
                a -= 180
            rot = math.radians(a)
            size = (eff.font.size.y if eff.font and eff.font.size else 1.0) or 1.0
            width = (eff.font.thickness if eff.font else None) or size * 0.15
            mirror = layer.startswith("B.")
            aperture = ap.CircleAperture(width, unit=MM)
            for stroke in font.render(str(p.value), size=size, h_align="center", v_align="middle"):
                pts = []
                for x, y in stroke:
                    if mirror: x = -x
                    xr = x * math.cos(rot) + y * math.sin(rot); yr = -x * math.sin(rot) + y * math.cos(rot)
                    pts.append((ax + xr, -(ay + yr)))
                for p1, p2 in zip(pts[:-1], pts[1:]):
                    stack[lmap[layer]].objects.append(go.Line(*p1, *p2, aperture=aperture, unit=MM))


def _prop(fp, key):
    for p in getattr(fp, "properties", []) or []:
        if p.key == key:
            return p.value
    for tx in getattr(fp, "texts", []) or []:
        if str(getattr(tx, "type", "")).lower() == key.lower():
            return tx.text
    return ""


def copper_layer_count(board_path):
    with open(board_path, encoding="utf-8", errors="replace") as f:
        head = f.read(20000)
    m = re.search(r"\(layers\b(.*?)\n\s*\)", head, re.S)
    return len(re.findall(r'\(\d+\s+"[^"]*\.Cu"\s+(?:signal|power|mixed|jumper)', m.group(1) if m else ""))


def stackup(board_path):
    """Mask/silk colours, finish and thickness as the board file states them (None when not stated)."""
    s = open(board_path, encoding="utf-8", errors="replace").read()
    out = {"thickness": 1.6, "mask": None, "silk": None, "finish": None}
    m = re.search(r"\(general\s*\(thickness ([\d.]+)\)", s)
    if m: out["thickness"] = float(m.group(1))
    m = re.search(r'\(layer "F\.Mask"\s*\(type "[^"]*"\)\s*\(color "([^"]+)"\)', s)
    if m: out["mask"] = m.group(1)
    m = re.search(r'\(layer "F\.SilkS"\s*\(type "[^"]*"\)\s*\(color "([^"]+)"\)', s)
    if m: out["silk"] = m.group(1)
    m = re.search(r'\(copper_finish "([^"]+)"\)', s)
    if m: out["finish"] = m.group(1)
    return out


# ------------------------------------------------------------------ 2D layer drawings (SVG)
LAYER_COLOURS = {"top copper": "#c9772f", "bottom copper": "#3b7dd8", "top mask": "#2f8a4c", "bottom mask": "#2f8a4c",
                 "top silk": "#f2f2f2", "bottom silk": "#cfd8dc", "top paste": "#a0a4a8", "bottom paste": "#8a8f94",
                 "mechanical outline": "#e6d98c", "drill": "#ffd166"}


def stack_layers(stack):
    """[(name, svg_text)] per layer with its own colour, for the 'layer colours' view."""
    out = []
    for (side, use), layer in stack.graphic_layers.items():
        if not layer.objects:
            continue
        key = f"{side} {use}"
        col = LAYER_COLOURS.get(key, LAYER_COLOURS.get(use, "#9a9da1"))
        try:
            svg = str(layer.to_svg(fg=col, bg="none", force_bounds=stack.board_bounds()))
            out.append((key, svg))
        except Exception:
            pass
    for name, dl in (("drill", stack.drill_pth), ("drill npth", stack.drill_npth)):
        if dl is not None and getattr(dl, "objects", None):
            try:
                out.append((name, str(dl.to_svg(fg="#101010", bg="none", force_bounds=stack.board_bounds()))))
            except Exception:
                pass
    return out


MASK_RGB = {"green": (28, 88, 42), "matte green": (36, 82, 44), "red": (150, 28, 30), "blue": (24, 52, 120), "black": (24, 24, 26),
            "matte black": (32, 32, 34), "white": (226, 226, 222), "yellow": (205, 175, 40), "purple": (78, 38, 110)}
SILK_RGB = {"white": (240, 240, 235), "black": (20, 20, 20), "yellow": (230, 200, 60)}


def _mix(img, col, a):
    a = a[..., None]
    img *= (1 - a); img += a * np.asarray(col, np.float32)


def board_image(stack, side="top", longest=4096, mask="Green", silk="White", finish=None):
    """A realistic picture of one side of the board, built from its own layers (copper, solder mask
    openings, silkscreen, drills) in the colours the file states. Returns (RGB array, viewBox x, y, w, h),
    the viewBox in the layers' SVG units (mm). Much faster than rastering the combined SVG."""
    bounds = stack.board_bounds()
    def alpha(layer, w):
        if layer is None or not getattr(layer, "objects", None):
            return None, None
        svg = str(layer.to_svg(fg="black", bg="none", force_bounds=bounds))
        return svg_to_image(svg, w)[..., 3].astype(np.float32) / 255.0, _view_box(svg)
    g = stack.graphic_layers
    probe = next((l for l in g.values() if l.objects), None)
    vb = _view_box(str(probe.to_svg(fg="black", bg="none", force_bounds=bounds)))
    w = int(longest if vb[2] >= vb[3] else max(64, longest * vb[2] / vb[3]))
    h = max(1, int(round(w * vb[3] / vb[2])))
    def get(key):
        a, _ = alpha(g.get(key), w)
        if a is None:
            return np.zeros((h, w), np.float32)
        return a[:h, :w] if a.shape[0] >= h else np.pad(a, ((0, h - a.shape[0]), (0, 0)))
    cu, mk, sk = get((side, "copper")), get((side, "mask")), get((side, "silk"))
    dr = np.zeros((h, w), np.float32)
    for dl in (stack.drill_pth, stack.drill_npth):
        a, _ = alpha(dl, w)
        if a is not None:
            dr = np.maximum(dr, a[:h, :w] if a.shape[0] >= h else np.pad(a, ((0, h - a.shape[0]), (0, 0))))
    m = MASK_RGB.get((mask or "green").strip().lower(), MASK_RGB["green"])
    over_cu = tuple(min(255, int(c * 1.45 + 12)) for c in m)
    gold = (finish or "").upper() in ("ENIG", "ENEPIG", "HARD GOLD", "IMMERSION GOLD")
    fin = (212, 176, 92) if gold else (196, 198, 202)
    img = np.empty((h, w, 3), np.float32); img[:] = m
    _mix(img, over_cu, cu * (1 - mk))
    _mix(img, (176, 158, 108), mk * (1 - cu))
    _mix(img, fin, mk * cu)
    _mix(img, SILK_RGB.get((silk or "white").strip().lower(), SILK_RGB["white"]), sk * (1 - mk))
    _mix(img, (22, 22, 22), dr)
    return np.clip(img, 0, 255).astype(np.uint8), vb


def realistic_svg(stack, side="top"):
    return str(stack.to_pretty_svg(side=side))


def svg_to_image(svg_text, width, bg=None):
    """Raster an SVG with Qt (no extra library). Returns an RGB numpy array."""
    from PySide6.QtGui import QImage, QPainter, QColor
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtCore import QByteArray
    from PySide6.QtGui import QGuiApplication
    if QGuiApplication.instance() is None:
        global _qapp
        _qapp = QGuiApplication([])
    r = QSvgRenderer(QByteArray(svg_text.encode()))
    sz = r.defaultSize(); h = max(1, int(width * sz.height() / max(1, sz.width())))
    im = QImage(width, h, QImage.Format_RGB888 if bg else QImage.Format_RGBA8888)
    im.fill(QColor(bg) if bg else QColor(0, 0, 0, 0))
    p = QPainter(im); p.setRenderHint(QPainter.Antialiasing); r.render(p); p.end()
    ptr = im.constBits(); ch = 3 if bg else 4
    arr = np.frombuffer(ptr, np.uint8, count=im.sizeInBytes()).reshape(h, im.bytesPerLine())[:, :width * ch].reshape(h, width, ch)
    return arr.copy()


def _view_box(svg):
    m = re.search(r'viewBox="([^"]+)"', svg)
    return [float(v) for v in m.group(1).split()] if m else None


# ------------------------------------------------------------------ 3D board
def model_dirs(board_path, extra=()):
    d = [os.path.dirname(os.path.abspath(board_path))]
    for k in sorted(os.environ):
        if re.match(r"KICAD\d*_3DMODEL_DIR", k):
            d.append(os.environ[k])
    d += list(extra)
    for base in (r"C:\Program Files\KiCad", "/usr/share/kicad", "/usr/local/share/kicad", "/Applications/KiCad/KiCad.app/Contents/SharedSupport"):
        d += glob.glob(os.path.join(base, "*", "share", "kicad", "3dmodels")) + glob.glob(os.path.join(base, "3dmodels"))
    seen = []; [seen.append(x) for x in d if x and os.path.isdir(x) and x not in seen]
    return seen


def find_model(name, board_path, dirs):
    rel = re.sub(r"^\$\{[^}]+\}[/\\]?", "", name).replace("\\", "/")
    stem, _ = os.path.splitext(rel)
    cands = []
    if "${KIPRJMOD}" in name:
        cands.append(os.path.join(os.path.dirname(os.path.abspath(board_path)), stem))
    for d in dirs:
        cands += [os.path.join(d, stem), os.path.join(d, os.path.basename(stem))]
    if os.path.isabs(name):
        cands.insert(0, os.path.splitext(name)[0])
    for c in cands:
        for e in (".step", ".stp", ".STEP", ".STP", ".wrl", ".WRL"):
            if os.path.isfile(c + e):
                return c + e
    return None


_cache = {}


def _model_mesh(path):
    if path in _cache:
        return _cache[path]
    from . import load3d
    import pyvista as pv
    if path.lower().endswith(".wrl"):
        a = load3d.load_vrml(path, scale=2.54)
    else:
        a = load3d.load_occt(path)
    ms = [p.mesh for p in a.parts]
    m = (pv.merge(ms) if len(ms) > 1 else ms[0]) if ms else None
    _cache[path] = m
    return m


def board_assembly(path, extra_model_dirs=(), labels=True, tex_width=4000, progress=None):
    import pyvista as pv, vtk
    board = open_board(path)
    st = stackup(path); T = st["thickness"] or 1.6
    stack = board_stack(board)
    polys = list(stack.outline_polygons())
    if not polys:
        raise IOError("The board has no outline (Edge.Cuts)")
    def pts_of(p):
        return [(float(s.x1), float(s.y1)) if hasattr(s, "x1") else (float(s[0]), float(s[1])) for s in p]
    outline = max((pts_of(p) for p in polys), key=len)
    base = _polygon(outline)
    slab = base.extrude((0, 0, T), capping=True).triangulate()
    slab.cell_data["rgb"] = np.tile(np.array([186, 170, 116], np.uint8), (slab.n_cells, 1))
    textured = []
    for side, z in (("top", T + 0.012), ("bottom", -0.012)):
        img, vb = board_image(stack, side, tex_width, st["mask"], st["silk"], st["finish"])
        m = base.copy(); m.points[:, 2] = z
        m.active_texture_coordinates = np.c_[(m.points[:, 0] - vb[0]) / vb[2], (m.points[:, 1] - vb[1]) / vb[3]].astype(np.float32)
        textured.append((m, img))
    bb = slab.bounds
    bprops = {"Name": "Board", "Size": f"{bb[1]-bb[0]:.2f} × {bb[3]-bb[2]:.2f} mm", "Thickness": f"{T} mm",
              "Solder mask": st["mask"] or "not in file", "Silkscreen": st["silk"] or "not in file",
              "Surface finish": st["finish"] if st["finish"] and st["finish"] != "None" else "not in file",
              "Copper layers": str(copper_layer_count(path) or "")}
    parts = [Part("Board", slab, ("Board",), bprops, textured=textured, roughness=0.6, group="Board")]
    entries = dict(enumerate(_model_blocks(open(path, encoding="utf-8", errors="replace").read())))
    dirs = model_dirs(path, extra_model_dirs)
    k = 0; missing = []; no_model = []
    for fp in board.footprints:
        props_all = {p.key: p.value for p in (fp.properties or []) if p.value not in (None, "")}
        for tx in getattr(fp, "texts", []) or []:          # KiCad 7 and older keep reference/value as fp_text
            kind = str(getattr(tx, "type", "")).lower()
            if kind in ("reference", "value") and getattr(tx, "text", None):
                props_all.setdefault(kind.title(), tx.text)
        ref = props_all.get("Reference") or fp.name
        bottom = fp.layer == "B.Cu"
        info = {"Reference": ref, "Value": props_all.get("Value", ""), "Footprint": props_all.get("Footprint") or fp.name}
        for key, val in props_all.items():
            if key not in info and key not in ("ki_fp_filters",):
                info[key] = val
        info["Side"] = "bottom" if bottom else "top"
        info["Position"] = f"X {fp.at.x:.2f}  Y {fp.at.y:.2f} mm"
        info["Rotation"] = f"{(fp.at.rotation or 0):g}°"
        meshes = []
        for md in fp.models:
            e = entries.get(k); k += 1
            if getattr(md, "hide", False):
                continue
            mp = find_model(md.name, path, dirs)
            if not mp:
                missing.append(os.path.basename(md.name)); info["3D model"] = os.path.basename(md.name) + " (not found)"; continue
            info["3D model"] = os.path.basename(mp)
            m = _model_mesh(mp)
            if m is None:
                continue
            ox, oy, oz, sx, sy, sz, rx, ry, rz = e[1:] if e else (0, 0, 0, 1, 1, 1, 0, 0, 0)
            t = vtk.vtkTransform(); t.PostMultiply()
            t.Scale(sx or 1, sy or 1, sz or 1); t.RotateX(-rx); t.RotateY(-ry); t.RotateZ(-rz); t.Translate(ox, oy, oz)
            if bottom: t.RotateY(180)
            t.RotateZ(fp.at.rotation or 0); t.Translate(fp.at.x, -fp.at.y, T if not bottom else 0)
            meshes.append(m.transform(pv.array_from_vtkmatrix(t.GetMatrix()), inplace=False))
        if not meshes:
            ph = _placeholder(fp, T, bottom)
            if ph is None:
                continue
            info.setdefault("3D model", "none in file")
            no_model.append(ref)
            parts.append(Part(ref, ph, ("Components", _group_of(ref), ref), info, roughness=0.8, opacity=0.85, group=_group_of(ref)))
            continue
        m = pv.merge(meshes) if len(meshes) > 1 else meshes[0]
        lab = None
        if labels and info.get("Value") and any(s in fp.name for s in ("DIP", "SOIC", "SOP", "QFP", "QFN", "TO-92", "TO-220", "TO-263", "SOT-223", "DPAK", "PLCC", "BGA", "LQFP", "TSSOP", "MSOP")):
            lab = _value_label(info["Value"], m.bounds, bottom)
        parts.append(Part(ref, m, ("Components", _group_of(ref), ref), info, labels=lab, roughness=0.4, metallic=0.1, group=_group_of(ref)))
    notes = []
    if missing:
        notes.append(f"{len(missing)} part model{'s' if len(missing) != 1 else ''} not found (KiCad's 3D library or the project folder). "
                     "Add the folder in CAD > 3D model folders for boards")
    if no_model or missing:
        notes.append(f"{len(no_model)} part{'s' if len(no_model) != 1 else ''} without a 3D model {'are' if len(no_model) != 1 else 'is'} shown as a flat grey block over the pads")
    if labels:
        notes.append("Text on chips is the Value field from the board file, not a real marking")
    a = Assembly(os.path.splitext(os.path.basename(path))[0], parts, fmt="KiCad board", notes=notes,
                 facts={"Format": "KiCad board", "Parts": str(len(parts) - 1), "Thickness": f"{T} mm"})
    a.stack = stack; a.board = board; a.missing = missing
    return a


def _placeholder(fp, T, bottom):
    """A thin grey block over a footprint's pads, so a part with no 3D model can still be seen and pointed at."""
    import pyvista as pv
    import vtk
    xs, ys = [], []
    for pad in getattr(fp, "pads", []) or []:
        try:
            w, h = float(pad.size.x), float(pad.size.y)
            px, py = float(pad.at.x), float(pad.at.y)
        except Exception:
            continue
        r = max(w, h) / 2
        xs += [px - r, px + r]; ys += [py - r, py + r]
    if not xs:
        return None
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    hgt = 0.35
    box = pv.Box(bounds=(x0, x1, -y1, -y0, 0, hgt)).triangulate()
    t = vtk.vtkTransform(); t.PostMultiply()
    if bottom:
        t.RotateY(180)
    t.RotateZ(fp.at.rotation or 0); t.Translate(fp.at.x, -fp.at.y, T if not bottom else 0)
    m = box.transform(pv.array_from_vtkmatrix(t.GetMatrix()), inplace=False)
    m.cell_data["rgb"] = np.tile(np.array([150, 154, 160], np.uint8), (m.n_cells, 1))
    return m


GROUP_NAMES = {"R": "Resistors", "RN": "Resistor arrays", "RV": "Potentiometers", "C": "Capacitors", "L": "Inductors", "FB": "Ferrite beads",
               "D": "Diodes", "LED": "LEDs", "Q": "Transistors", "U": "ICs", "IC": "ICs", "J": "Connectors", "P": "Connectors", "CN": "Connectors",
               "X": "Crystals", "Y": "Crystals", "SW": "Switches", "K": "Relays", "F": "Fuses", "T": "Transformers", "TP": "Test points",
               "H": "Mounting holes", "MH": "Mounting holes", "JP": "Jumpers", "BT": "Batteries", "FID": "Fiducials", "LS": "Speakers", "BUT": "Buttons", "CON": "Connectors", "USB": "Connectors", "UEXT": "Connectors", "VR": "Regulators", "FET": "Transistors"}


def _group_of(ref):
    m = re.match(r"[A-Za-z_]+", ref or "")
    k = (m.group(0) if m else "").upper()
    return GROUP_NAMES.get(k, f"{k} parts" if k else "Other parts")


def _value_label(text, b, bottom):
    import pyvista as pv
    x0, x1, y0, y1, z0, z1 = b
    w, d = x1 - x0, y1 - y0
    h = max(0.5, min(1.4, 0.16 * max(w, d)))
    t = pv.Text3D(text, depth=0.02, height=h)
    tb = t.bounds; tw = tb[1] - tb[0]
    if tw > 0.92 * max(w, d):
        t = t.scale(0.92 * max(w, d) / tw, inplace=False); tb = t.bounds; tw = tb[1] - tb[0]
    t = t.translate((-(tb[0] + tw / 2), -(tb[2] + tb[3]) / 2, 0), inplace=False)
    if d > w * 1.15:
        t = t.rotate_z(90, inplace=False)
    if bottom:
        t = t.rotate_x(180, inplace=False)
        return t.translate(((x0 + x1) / 2, (y0 + y1) / 2, z0 - 0.005), inplace=False)
    return t.translate(((x0 + x1) / 2, (y0 + y1) / 2, z1 + 0.005), inplace=False)


def _polygon(points):
    """Flat face from a closed outline (holes not cut; drill holes show in the printed faces)."""
    import pyvista as pv, vtk
    pts = np.array([(x, y, 0.0) for x, y in points], float)
    n = len(pts)
    lines = np.hstack([[n + 1], np.arange(n), [0]])
    pd = pv.PolyData(pts, lines=lines)
    tri = vtk.vtkContourTriangulator(); tri.SetInputData(pd); tri.Update()
    out = pv.wrap(tri.GetOutput())
    if out.n_cells == 0:
        out = pv.PolyData(pts, faces=np.hstack([[n], np.arange(n)])).triangulate()
    return out


def _model_blocks(raw):
    """(name, ox, oy, oz, sx, sy, sz, rx, ry, rz) for every (model ...) in file order, read straight from the text."""
    out = []
    starts = [m.start() for m in re.finditer(r'\(model "', raw)]
    for i, st in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(raw)
        blk = raw[st:min(end, st + 600)]
        name = re.match(r'\(model "([^"]*)"', blk).group(1)
        def xyz(tag, default):
            m = re.search(r"\(" + tag + r"\s*\(xyz ([-\d.e]+) ([-\d.e]+) ([-\d.e]+)\)", blk)
            return tuple(map(float, m.groups())) if m else default
        out.append((name,) + xyz("offset", (0, 0, 0)) + xyz("scale", (1, 1, 1)) + xyz("rotate", (0, 0, 0)))
    return out

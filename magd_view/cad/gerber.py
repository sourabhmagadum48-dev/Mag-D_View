"""Gerber + Excellon drill sets (a folder, a zip or single files): layers, realistic view and a 3D board.

Gerbers carry copper, mask, silk, paste, outline and drills only: no parts, no part numbers.
"""
import os
import numpy as np
from . import kicad, formats
from .model import Part, Assembly


def open_set(path):
    from gerbonara.layers import LayerStack
    kicad._patch_gerbonara()
    if os.path.isdir(path):
        return LayerStack.open_dir(path) if hasattr(LayerStack, "open_dir") else LayerStack.open(path)
    if path.lower().endswith(".zip"):
        return LayerStack.open_zip(path) if hasattr(LayerStack, "open_zip") else LayerStack.open(path)
    folder = os.path.dirname(path)
    files = formats.gerber_files(folder)
    if files:
        return LayerStack.from_files(files) if hasattr(LayerStack, "from_files") else LayerStack.open(folder)
    return LayerStack.from_files([path])


def layer_table(stack):
    """[(layer name, file name)] as recognised from the file names and Gerber X2 attributes."""
    rows = []
    for (side, use), layer in stack.graphic_layers.items():
        src = getattr(layer, "original_path", None) or getattr(layer, "filename", None) or ""
        rows.append((f"{side} {use}", os.path.basename(str(src)) if src else ""))
    for dl in getattr(stack, "drill_layers", []) or []:
        src = getattr(dl, "original_path", None) or ""
        rows.append(("drill", os.path.basename(str(src)) if src else ""))
    return rows


def board_assembly(stack, name="Gerber board", thickness=1.6, tex_width=4000):
    polys = list(stack.outline_polygons())
    notes = ["Gerbers hold layers only: no parts or part numbers. Open the board STEP for parts."]
    if polys:
        def pts_of(p):
            return [(float(s.x1), float(s.y1)) if hasattr(s, "x1") else (float(s[0]), float(s[1])) for s in p]
        outline = max((pts_of(p) for p in polys), key=len)
    else:
        (x0, y0), (x1, y1) = stack.board_bounds()
        outline = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        notes.append("No board outline layer found: the drawing's bounding box is used")
    base = kicad._polygon(outline)
    slab = base.extrude((0, 0, thickness), capping=True).triangulate()
    slab.cell_data["rgb"] = np.tile(np.array([186, 170, 116], np.uint8), (slab.n_cells, 1))
    textured = []
    for side, z in (("top", thickness + 0.012), ("bottom", -0.012)):
        try:
            img, vb = kicad.board_image(stack, side, tex_width)
        except Exception:
            continue
        m = base.copy(); m.points[:, 2] = z
        m.active_texture_coordinates = np.c_[(m.points[:, 0] - vb[0]) / vb[2], (m.points[:, 1] - vb[1]) / vb[3]].astype(np.float32)
        textured.append((m, img))
    b = slab.bounds
    props = {"Name": "Board", "Size": f"{b[1]-b[0]:.2f} × {b[3]-b[2]:.2f} mm", "Thickness": f"{thickness} mm (assumed: Gerbers don't say)",
             "Layers": str(len(stack.graphic_layers))}
    a = Assembly(name, [Part("Board", slab, ("Board",), props, textured=textured, roughness=0.6, group="Board")], fmt="Gerber",
                 notes=notes + ["Gerbers hold no colours: green solder mask, white silkscreen and a silver finish are assumed"],
                 facts={"Format": "Gerber + drill", "Layers": str(len(stack.graphic_layers))})
    a.stack = stack
    return a

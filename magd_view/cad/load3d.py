"""Read 3D files into an Assembly, keeping the file's own names, colours, structure and units.

STEP / IGES / BREP: OpenCascade (XCAF), the same kernel FreeCAD uses.
STL, OBJ, PLY, 3MF, glTF, OFF, COLLADA: trimesh.   VTK files: pyvista.   VRML: VTK's importer.
Where a format has no colour, names or units, the fallbacks are said in Assembly.notes.
"""
import re
import os
import numpy as np

from .model import Part, Assembly, FALLBACK_RGB, mesh_facts, rgb_hex
from . import formats


def load(path, progress=None):
    e = formats.ext_of(path)
    if e in formats.EXT_3D_CAD:
        a = load_occt(path, progress)
    elif e in (".wrl", ".vrml"):
        a = load_vrml(path)
    elif e in (".vtk", ".vtp"):
        a = load_vtk(path)
    elif e == ".3mf":
        try:
            a = load_3mf(path)
        except Exception:
            a = load_mesh(path)
            a.notes.append("3MF read in simple mode (colours and textures may be missing)")
    else:
        a = load_mesh(path)
    size = max(a.size()) if a.parts else 0
    if size and (size < 1.0 or size > 10000.0) and not any("across" in n for n in a.notes):
        a.notes.append(f"The model is {_human_mm(size)} across, as the file states it. If that looks wrong, "
                       "the file's unit setting is probably wrong; sizes are shown exactly as stored.")
    return a


def _human_mm(v):
    if v < 1.0:
        return f"{v:.4g} mm"
    if v > 10000.0:
        return f"{v / 1000:.4g} m"
    return f"{v:.4g} mm"


# ---------------------------------------------------------------- OpenCascade
def _occt_doc(path):
    from OCP.TDocStd import TDocStd_Document
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.IFSelect import IFSelect_RetDone
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    e = formats.ext_of(path)
    if e in (".brep", ".brp"):
        from OCP.BRepTools import BRepTools
        from OCP.BRep import BRep_Builder
        from OCP.TopoDS import TopoDS_Shape
        from OCP.XCAFDoc import XCAFDoc_DocumentTool
        shp = TopoDS_Shape()
        if not BRepTools.Read_s(shp, path, BRep_Builder()):
            raise IOError("Can't read this BREP file")
        XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()).AddShape(shp)
        return doc
    if e in (".iges", ".igs"):
        from OCP.IGESCAFControl import IGESCAFControl_Reader
        rd = IGESCAFControl_Reader()
    else:
        from OCP.STEPCAFControl import STEPCAFControl_Reader
        rd = STEPCAFControl_Reader()
    rd.SetColorMode(True); rd.SetNameMode(True)
    for m in ("SetLayerMode", "SetPropsMode", "SetMetaMode"):
        if hasattr(rd, m):
            getattr(rd, m)(True)
    if rd.ReadFile(path) != IFSelect_RetDone:
        raise IOError("This file couldn't be read as " + ("IGES" if "IGES" in type(rd).__name__ else "STEP"))
    rd.Transfer(doc)
    return doc


def _label_name(label):
    """The name the file gives this item, or "" when it has none (OpenCascade's own placeholders such
    as ASSEMBLY, SOLID, COMPOUND or =>[0:1:1:2] are not names from the file)."""
    from OCP.TDataStd import TDataStd_Name
    a = TDataStd_Name()
    try:
        if label.FindAttribute(TDataStd_Name.GetID_s(), a):
            n = a.Get().ToExtString().strip()
            if n and not re.match(r"^(=>|⇒)?\s*\[[\d:]+\]$", n) and n.upper() not in (
                    "ASSEMBLY", "SOLID", "COMPOUND", "SHELL", "COMPSOLID", "FACE", "SHAPE", "NONE", "OPEN CASCADE STEP TRANSLATOR"):
                return n
    except Exception:
        pass
    return ""


def _mesh_doc(doc, quality=1.0):
    from OCP.XCAFDoc import XCAFDoc_DocumentTool
    from OCP.collections import Sequence_TDF_Label
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    labels = Sequence_TDF_Label(); st.GetFreeShapes(labels)
    for i in range(1, labels.Length() + 1):
        shp = st.GetShape_s(labels.Value(i))
        bb = Bnd_Box(); BRepBndLib.Add_s(shp, bb)
        if bb.IsVoid():
            continue
        a, b = bb.CornerMin(), bb.CornerMax()
        diag = ((b.X() - a.X()) ** 2 + (b.Y() - a.Y()) ** 2 + (b.Z() - a.Z()) ** 2) ** .5
        BRepMesh_IncrementalMesh(shp, max(diag * 0.0008 / quality, 0.002), False, 0.2 / quality, True)
    return st


def _read_header(path):
    """Originating system and date from a STEP header (plain text, so read directly)."""
    out = {}
    try:
        with open(path, "r", errors="replace") as f:
            head = f.read(4000)
        import re
        m = re.search(r"FILE_NAME\s*\((.*?)\)\s*;", head, re.S)
        if m:
            items = re.findall(r"'([^']*)'", m.group(1))
            if len(items) >= 2 and items[1]: out["File date"] = items[1][:19]
            if len(items) >= 1 and items[-2:-1] and items[-2]: out["Made with"] = items[-2]
        m = re.search(r"FILE_SCHEMA\s*\(\(\s*'([^']+)'", head)
        if m: out["Schema"] = m.group(1)
        m = re.search(r"FILE_DESCRIPTION\s*\(\(\s*'([^']*)'", head)
        if m and m.group(1): out["Description"] = m.group(1)
    except Exception:
        pass
    return out


def load_occt(path, progress=None):
    import pyvista as pv
    from OCP.XCAFPrs import XCAFPrs_DocumentExplorer
    from OCP.RWMesh import RWMesh_FaceIterator
    from OCP.Quantity import Quantity_TOC_sRGB
    doc = _occt_doc(path)
    _mesh_doc(doc)
    fmt = formats.EXT_3D_CAD[formats.ext_of(path)]
    stem = os.path.splitext(os.path.basename(path))[0]
    ex = XCAFPrs_DocumentExplorer(doc, 0)
    stack = []; parts = []; any_colour = False
    while ex.More():
        node = ex.Current(); depth = ex.CurrentDepth()
        name = _label_name(node.Label) or _label_name(node.RefLabel) or (stem if depth == 0 else f"Part {len(parts)+1}")
        del stack[depth:]
        stack.append(name)
        if not node.IsAssembly:
            it = RWMesh_FaceIterator(node.RefLabel, node.Location, True, node.Style)
            P, T, C = [], [], []
            off = 0; cols = set()
            while it.More():
                if not it.IsEmptyMesh():
                    if it.HasFaceColor():
                        col = tuple(int(round(v * 255)) for v in it.FaceColor().GetRGB().Values(Quantity_TOC_sRGB)); any_colour = True
                    else:
                        col = FALLBACK_RGB
                    cols.add(col)
                    lo, up = it.NodeLower(), it.NodeUpper()
                    for k in range(lo, up + 1):
                        p = it.NodeTransformed(k); P.append((p.X(), p.Y(), p.Z()))
                    for k in range(it.ElemLower(), it.ElemUpper() + 1):
                        a, b, c = it.TriangleOriented(k).Get()
                        T.append((a - lo + off, b - lo + off, c - lo + off)); C.append(col)
                    off += up - lo + 1
                it.Next()
            if T:
                faces = np.hstack([np.full((len(T), 1), 3), np.array(T)]).ravel()
                m = pv.PolyData(np.array(P, float), faces=faces)
                m.cell_data["rgb"] = np.array(C, np.uint8)
                props = {"Name": name, "In assembly": " / ".join(stack[:-1]) or "(top level)"}
                props["Colour"] = ", ".join(rgb_hex(c) for c in sorted(cols)[:3]) if cols != {FALLBACK_RGB} else "none in file"
                props.update(mesh_facts(m))
                parts.append(Part(name=name, mesh=m, path=tuple(stack), props=props, group=stack[1] if len(stack) > 1 else stack[0]))
        ex.Next()
    notes = []
    if not any_colour:
        notes.append(f"No colours in this {fmt} file: neutral grey is used")
    facts = {"Format": fmt, **_read_header(path)} if fmt == "STEP" else {"Format": fmt}
    # one-level files: group by part so explode still works
    if len({p.group for p in parts}) <= 1 and len(parts) > 1:
        for p in parts: p.group = p.name
    return Assembly(name=stem, parts=parts, fmt=fmt, notes=notes, facts=facts)


# ---------------------------------------------------------------- mesh formats (trimesh)
def load_3mf(path):
    import pyvista as pv
    from . import threemf
    objs, info = threemf.load(path)
    stem = os.path.splitext(os.path.basename(path))[0]
    parts = []; any_colour = False; seen = {}
    for o in objs:
        name = o["name"]; seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            name = f"{name} ({seen[name]})"
        if len(o["faces"]):
            faces = np.hstack([np.full((len(o["faces"]), 1), 3), o["faces"]]).ravel()
            m = pv.PolyData(np.asarray(o["points"], float), faces=faces)
            m.cell_data["rgb"] = np.asarray(o["rgb"], np.uint8)
        else:
            m = None
        textured = []
        for tp, tf, tuv, img in o["textured"]:
            tm = pv.PolyData(np.asarray(tp, float), faces=np.hstack([np.full((len(tf), 1), 3), tf]).ravel())
            tm.active_texture_coordinates = np.asarray(tuv, np.float32)
            textured.append((tm, img))
        any_colour |= o["coloured"]
        props = {"Name": name, "Colour": ("textured" if o["textured"] else "from file") if o["coloured"] else "none in file"}
        if o["materials"]:
            props["Materials"] = ", ".join(o["materials"][:6])
        if m is not None:
            props.update(mesh_facts(m))
        parts.append(Part(name=name, mesh=m, path=(stem, name), props=props, textured=textured, group=name))
    if not parts:
        raise IOError("No triangles found in this 3MF file")
    notes = [f"3MF units: {info['unit']}" + (f" (shown in mm, ×{info['scale']:g})" if info["scale"] != 1 else "")]
    if not any_colour:
        notes.append("No colours in this 3MF file: neutral grey is used")
    facts = {"Format": "3MF"}
    for k in ("Title", "Designer", "Application"):
        if info["meta"].get(k):
            facts[k] = info["meta"][k]
    return Assembly(name=stem, parts=parts, fmt="3MF", units="mm", notes=notes, facts=facts)


def load_mesh(path):
    import trimesh
    import pyvista as pv
    e = formats.ext_of(path); fmt = formats.EXT_3D_MESH.get(e, e.upper())
    stem = os.path.splitext(os.path.basename(path))[0]
    sc = trimesh.load(path, force="scene", process=False)
    notes = []; parts = []
    scale = 1.0
    if e in (".glb", ".gltf"):
        scale = 1000.0; notes.append("glTF is in metres: shown in mm (×1000)")
    elif e == ".3mf":
        u = (sc.metadata or {}).get("units") or getattr(sc, "units", None)
        notes.append(f"3MF units: {u or 'mm'}")
    else:
        notes.append(f"{fmt} has no units: millimetres assumed")
    any_colour = False; named = False
    try:
        nodes = list(sc.graph.nodes_geometry)
    except Exception:
        nodes = []
    for node in nodes:
        T, gname = sc.graph[node]
        g = sc.geometry[gname]
        if not hasattr(g, "faces") or len(g.faces) == 0:
            continue
        g = g.copy(); g.apply_transform(T)
        if scale != 1.0: g.apply_scale(scale)
        faces = np.hstack([np.full((len(g.faces), 1), 3), g.faces]).ravel()
        m = pv.PolyData(np.asarray(g.vertices, float), faces=faces)
        tex = None
        vis = g.visual
        rgb = None; metallic = 0.0; rough = 0.45
        try:
            if vis.kind == "texture" and getattr(vis, "uv", None) is not None and len(vis.uv) == len(g.vertices):
                mat = vis.material
                img = getattr(mat, "baseColorTexture", None) or getattr(mat, "image", None)
                if img is not None:
                    tex = np.asarray(img.convert("RGBA")); m.active_texture_coordinates = np.asarray(vis.uv, np.float32); any_colour = True
                base = getattr(mat, "baseColorFactor", None)
                if base is not None and tex is None:
                    rgb = np.asarray(base[:3], float); rgb = rgb * 255 if rgb.max() <= 1.0 else rgb; any_colour = True
                metallic = float(getattr(mat, "metallicFactor", 0.0) or 0.0); rough = float(getattr(mat, "roughnessFactor", 0.45) or 0.45)
                if tex is None and rgb is None:
                    c = vis.to_color().face_colors; rgb = None
                    m.cell_data["rgb"] = np.asarray(c[:, :3], np.uint8); any_colour = True
            elif vis.kind in ("face", "vertex"):
                c = vis.face_colors[:, :3]
                if len(np.unique(c, axis=0)) > 1 or tuple(c[0]) != (102, 102, 102):
                    m.cell_data["rgb"] = np.asarray(c, np.uint8); any_colour = True
        except Exception:
            pass
        if "rgb" not in m.cell_data:
            m.cell_data["rgb"] = np.tile(np.array(rgb if rgb is not None else FALLBACK_RGB, np.uint8), (m.n_cells, 1))
        name = str(node) if node not in (None, "") else str(gname)
        if name and name != stem and not name.startswith("geometry_"):
            named = True
        props = {"Name": name or stem, "Colour": "from file" if any_colour else "none in file"}
        props.update(mesh_facts(m))
        parts.append(Part(name=name or stem, mesh=m, path=(stem, name or stem), props=props, texture=tex, metallic=metallic, roughness=rough,
                          group=name or stem))
    if not parts:
        raise IOError(f"No triangles found in this {fmt} file")
    if scale == 1.0 and e not in (".3mf",):
        big = max(max(p.mesh.bounds[1] - p.mesh.bounds[0], p.mesh.bounds[3] - p.mesh.bounds[2], p.mesh.bounds[5] - p.mesh.bounds[4])
                  for p in parts)
        if big < 20:
            notes.append(f"Only {big:.3g} mm across: if the part is bigger in real life, the file was probably saved "
                         f"in inches (× 25.4) or metres (× 1000). {fmt} doesn't say.")
    if not any_colour:
        notes.append(f"No colours in this {fmt} file: neutral grey is used")
    if not named:
        notes.append("No part names in file: the file name is used")
        if len(parts) == 1:
            parts[0].name = stem; parts[0].props["Name"] = stem; parts[0].path = (stem,)
    return Assembly(name=stem, parts=parts, fmt=fmt, notes=notes, facts={"Format": fmt})


def load_vtk(path):
    import pyvista as pv
    m = pv.read(path)
    if not isinstance(m, pv.PolyData):
        m = m.extract_surface()
    m = m.triangulate()
    m.cell_data["rgb"] = np.tile(np.array(FALLBACK_RGB, np.uint8), (m.n_cells, 1))
    stem = os.path.splitext(os.path.basename(path))[0]
    props = {"Name": stem}; props.update(mesh_facts(m))
    return Assembly(name=stem, parts=[Part(stem, m, (stem,), props, group=stem)], fmt="VTK",
                    notes=["VTK mesh: no colours or units, neutral grey and mm assumed"], facts={"Format": "VTK"})


def load_vrml(path, scale=1.0):
    import pyvista as pv
    pl = pv.Plotter(off_screen=True)
    try:
        pl.import_vrml(path)
        parts = []
        for k, a in enumerate(pl.renderer.actors.values()):
            inp = a.GetMapper().GetInput() if a.GetMapper() else None
            if inp is None or inp.GetNumberOfCells() == 0:
                continue
            m = pv.wrap(inp).extract_surface(algorithm=None).triangulate() if hasattr(pv.wrap(inp), "extract_surface") else pv.wrap(inp)
            m = m.transform(pv.array_from_vtkmatrix(a.GetMatrix()), inplace=False)
            if scale != 1.0: m = m.scale(scale, inplace=False)
            col = np.array(a.GetProperty().GetDiffuseColor())
            m.cell_data["rgb"] = np.tile((col * 255).astype(np.uint8), (m.n_cells, 1))
            nm = f"Shape {k+1}"; props = {"Name": nm}; props.update(mesh_facts(m))
            parts.append(Part(nm, m, (nm,), props, group=nm))
    finally:
        pl.close()
    stem = os.path.splitext(os.path.basename(path))[0]
    return Assembly(name=stem, parts=parts, fmt="VRML", notes=["VRML: colours from file, mm assumed"], facts={"Format": "VRML"})

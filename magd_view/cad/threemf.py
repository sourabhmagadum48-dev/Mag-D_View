"""3MF reader with the parts the generic mesh readers drop: per-triangle colours (colour groups and
base materials), textures, object names, components, build transforms, units, and the production
extension (objects in other model files of the package). View only."""
import io, os, zipfile
import xml.etree.ElementTree as ET
import numpy as np

CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
MAT = "http://schemas.microsoft.com/3dmanufacturing/material/2015/02"
PROD = "http://schemas.microsoft.com/3dmanufacturing/production/2015/06"
UNITS = {"micron": 0.001, "millimeter": 1.0, "centimeter": 10.0, "inch": 25.4, "foot": 304.8, "meter": 1000.0}
GREY = (167, 171, 176)


def _rgb(s):
    s = (s or "").lstrip("#")
    try:
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    except Exception:
        return GREY


def _matrix(s):
    if not s:
        return np.eye(4)
    v = [float(x) for x in s.split()]
    m = np.eye(4)
    m[:3, :3] = np.array(v[:9]).reshape(3, 3)      # rows are m00 m01 m02 / m10 ... (row-vector convention)
    m[3, :3] = v[9:12]
    return m


class _Model:
    def __init__(self, zf, path):
        self.zf, self.path = zf, path
        root = ET.fromstring(zf.read(path.lstrip("/")))
        self.root = root
        self.unit = root.get("unit", "millimeter")
        self.meta = {m.get("name"): (m.text or "").strip() for m in root.findall(f"{{{CORE}}}metadata")}
        res = root.find(f"{{{CORE}}}resources")
        self.colors, self.textures, self.texgroups, self.objects = {}, {}, {}, {}
        if res is None:
            return
        for bm in res.findall(f"{{{CORE}}}basematerials"):
            self.colors[bm.get("id")] = [(_rgb(b.get("displaycolor")), b.get("name") or "") for b in bm.findall(f"{{{CORE}}}base")]
        for cg in res.findall(f"{{{MAT}}}colorgroup"):
            self.colors[cg.get("id")] = [(_rgb(c.get("color")), "") for c in cg.findall(f"{{{MAT}}}color")]
        for tx in res.findall(f"{{{MAT}}}texture2d"):
            self.textures[tx.get("id")] = tx.get("path")
        for tg in res.findall(f"{{{MAT}}}texture2dgroup"):
            uv = np.array([(float(c.get("u")), float(c.get("v"))) for c in tg.findall(f"{{{MAT}}}tex2coord")], np.float32)
            self.texgroups[tg.get("id")] = (tg.get("texid"), uv)
        for ob in res.findall(f"{{{CORE}}}object"):
            self.objects[ob.get("id")] = ob

    def image(self, texid):
        from PIL import Image
        p = self.textures.get(texid)
        if not p:
            return None
        try:
            return np.asarray(Image.open(io.BytesIO(self.zf.read(p.lstrip("/")))).convert("RGB"))
        except Exception:
            return None


def load(path):
    """Returns a list of dicts: name, points (n,3) float, faces (m,3), rgb (m,3) uint8, textured [(pts, faces, uv, img)],
    materials (names), plus model facts (unit, metadata)."""
    zf = zipfile.ZipFile(path)
    names = zf.namelist()
    main = "3D/3dmodel.model" if "3D/3dmodel.model" in names else next(n for n in names if n.lower().endswith(".model"))
    models = {}

    def model(p):
        p = "/" + p.lstrip("/")
        if p not in models:
            models[p] = _Model(zf, p)
        return models[p]

    top = model(main)
    out = []

    def mesh_of(m, ob, xf, name):
        mesh = ob.find(f"{{{CORE}}}mesh")
        if mesh is None:
            return
        vs = mesh.find(f"{{{CORE}}}vertices"); ts = mesh.find(f"{{{CORE}}}triangles")
        pts = np.array([(float(v.get("x")), float(v.get("y")), float(v.get("z"))) for v in vs.findall(f"{{{CORE}}}vertex")], float)
        tris = ts.findall(f"{{{CORE}}}triangle")
        if not len(pts) or not tris:
            return
        faces = np.array([(int(t.get("v1")), int(t.get("v2")), int(t.get("v3"))) for t in tris], np.int64)
        opid, oidx = ob.get("pid"), int(ob.get("pindex", "0") or 0)
        rgb = np.empty((len(faces), 3), np.uint8); rgb[:] = GREY
        coloured = False; mats = set()
        texsets = {}
        for i, t in enumerate(tris):
            pid = t.get("pid", opid)
            if pid is None:
                continue
            p1 = t.get("p1"); idx = int(p1) if p1 is not None else oidx
            if pid in m.colors:
                cols = m.colors[pid]
                if 0 <= idx < len(cols):
                    rgb[i] = cols[idx][0]; coloured = True
                    if cols[idx][1]:
                        mats.add(cols[idx][1])
            elif pid in m.texgroups and p1 is not None:
                texsets.setdefault(pid, []).append((i, int(t.get("p1")), int(t.get("p2", p1)), int(t.get("p3", p1))))
        h = np.c_[pts, np.ones(len(pts))] @ xf
        pts_w = h[:, :3]
        textured = []
        keep = np.ones(len(faces), bool)
        for pid, rows in texsets.items():
            texid, uv = m.texgroups[pid]
            img = m.image(texid)
            if img is None:
                continue
            idx = np.array([r[0] for r in rows]); keep[idx] = False
            f = faces[idx]
            tp = pts_w[f.reshape(-1)]
            tuv = uv[np.array([[r[1], r[2], r[3]] for r in rows]).reshape(-1)]
            tf = np.arange(len(tp)).reshape(-1, 3)
            textured.append((tp, tf, tuv, img))
        out.append(dict(name=name, points=pts_w, faces=faces[keep], rgb=rgb[keep], coloured=coloured or bool(textured),
                        textured=textured, materials=sorted(mats)))

    def walk(m, ob, xf, name, depth=0):
        if depth > 32:
            return
        nm = ob.get("name") or name
        comps = ob.find(f"{{{CORE}}}components")
        if comps is not None:
            for c in comps.findall(f"{{{CORE}}}component"):
                cm = model(c.get(f"{{{PROD}}}path")) if c.get(f"{{{PROD}}}path") else m
                child = cm.objects.get(c.get("objectid"))
                if child is not None:
                    walk(cm, child, _matrix(c.get("transform")) @ xf, child.get("name") or nm, depth + 1)
        else:
            mesh_of(m, ob, xf, nm)

    build = top.root.find(f"{{{CORE}}}build")
    items = build.findall(f"{{{CORE}}}item") if build is not None else []
    for k, it in enumerate(items):
        m = model(it.get(f"{{{PROD}}}path")) if it.get(f"{{{PROD}}}path") else top
        ob = m.objects.get(it.get("objectid"))
        if ob is not None:
            walk(m, ob, _matrix(it.get("transform")), ob.get("name") or f"Object {it.get('objectid')}")
    s = UNITS.get(top.unit, 1.0)
    if s != 1.0:
        for o in out:
            o["points"] = o["points"] * s
            o["textured"] = [(tp * s, tf, tuv, img) for tp, tf, tuv, img in o["textured"]]
    return out, dict(unit=top.unit, scale=s, meta=top.meta)

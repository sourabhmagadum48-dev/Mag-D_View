"""What every 3D loader returns: an assembly of parts, each with its own mesh, colours and the facts the file holds."""
from dataclasses import dataclass, field
import numpy as np

FALLBACK_RGB = (167, 171, 176)     # neutral grey for files that carry no colour


@dataclass
class Part:
    name: str
    mesh: object                       # pyvista.PolyData with cell_data["rgb"] (uint8) or a texture
    path: tuple = ()                   # names from the assembly root down to this part
    props: dict = field(default_factory=dict)   # shown on hover, only facts read from the file
    texture: object = None             # numpy RGB(A) image for meshes with texture coordinates
    textured: list = field(default_factory=list)   # extra (mesh, image) pairs, e.g. a PCB's printed faces
    labels: object = None              # optional text meshes drawn on the part (from file fields)
    metallic: float = 0.0
    roughness: float = 0.45
    opacity: float = 1.0
    group: str = ""                    # top-level assembly item, used for show/hide and explode


@dataclass
class Assembly:
    name: str
    parts: list
    fmt: str = ""
    units: str = "mm"
    notes: list = field(default_factory=list)      # e.g. "STL has no colours: neutral grey"
    facts: dict = field(default_factory=dict)      # status-bar facts

    def bounds(self):
        b = [p.mesh.bounds for p in self.parts if p.mesh is not None and p.mesh.n_points]
        b += [tm.bounds for p in self.parts for tm, _ in (p.textured or []) if tm.n_points]
        b = np.array(b)
        if not len(b):
            return (0, 1, 0, 1, 0, 1)
        return (b[:, 0].min(), b[:, 1].max(), b[:, 2].min(), b[:, 3].max(), b[:, 4].min(), b[:, 5].max())

    def size(self):
        b = self.bounds()
        return b[1] - b[0], b[3] - b[2], b[5] - b[4]

    def n_triangles(self):
        return sum(p.mesh.n_cells for p in self.parts if p.mesh is not None) + \
            sum(tm.n_cells for p in self.parts for tm, _ in (p.textured or []))


def mesh_facts(m):
    """Size (and volume when the mesh is closed) of one part, for the hover card."""
    b = m.bounds
    out = {"Size": f"{b[1]-b[0]:.2f} × {b[3]-b[2]:.2f} × {b[5]-b[4]:.2f} mm"}
    try:
        if m.n_cells and m.is_manifold:
            out["Volume"] = f"{abs(m.volume) / 1000:.2f} cm³"
    except Exception:
        pass
    return out


def rgb_hex(rgb):
    return "#%02x%02x%02x" % tuple(int(v) for v in rgb[:3])

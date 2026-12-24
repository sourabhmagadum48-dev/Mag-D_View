"""Which files the CAD section opens, and what it says about the ones it can't."""
import os

KIND_3D, KIND_2D, KIND_PCB, KIND_SCH = "3d", "2d", "pcb", "sch"

EXT_3D_CAD = {".step": "STEP", ".stp": "STEP", ".p21": "STEP", ".iges": "IGES", ".igs": "IGES", ".brep": "BREP", ".brp": "BREP"}
EXT_3D_MESH = {".stl": "STL", ".obj": "OBJ", ".ply": "PLY", ".3mf": "3MF", ".glb": "glTF", ".gltf": "glTF", ".off": "OFF",
               ".vtk": "VTK", ".vtp": "VTK", ".wrl": "VRML", ".vrml": "VRML", ".dae": "COLLADA"}
EXT_2D = {".dxf": "DXF", ".dwg": "DWG", ".pdf": "PDF", ".svg": "SVG", ".png": "Image", ".jpg": "Image", ".jpeg": "Image", ".bmp": "Image", ".tif": "Image", ".tiff": "Image"}
EXT_PCB = {".kicad_pcb": "KiCad board"}
EXT_SCH = {".kicad_sch": "KiCad schematic"}
# Gerber / drill file name endings used by KiCad, Altium, Eagle, OrCAD and others.
EXT_GERBER = {".gbr", ".ger", ".gtl", ".gbl", ".gto", ".gbo", ".gts", ".gbs", ".gtp", ".gbp", ".gko", ".gm1", ".gml", ".gm",
              ".g1", ".g2", ".g3", ".g4", ".gp1", ".gp2", ".cmp", ".sol", ".stc", ".sts", ".plc", ".pls", ".crc", ".crs",
              ".drl", ".xln", ".exc", ".drd", ".nc", ".txt", ".art", ".pho", ".gdo", ".gpt", ".gpb", ".gdd"}
GERBER_STRICT = EXT_GERBER - {".txt", ".nc"}

NOT_SUPPORTED = {
    ".sldprt": "SolidWorks part", ".sldasm": "SolidWorks assembly", ".slddrw": "SolidWorks drawing",
    ".catpart": "CATIA part", ".catproduct": "CATIA assembly", ".catdrawing": "CATIA drawing",
    ".prt": "Creo / NX part", ".asm": "Creo assembly", ".ipt": "Inventor part", ".iam": "Inventor assembly", ".idw": "Inventor drawing",
    ".x_t": "Parasolid", ".x_b": "Parasolid", ".jt": "JT", ".f3d": "Fusion 360", ".f3z": "Fusion 360",
    ".pcbdoc": "Altium board", ".schdoc": "Altium schematic", ".prjpcb": "Altium project", ".brd": "Allegro / Eagle board",
    ".tgz": "ODB++ archive", ".lbr": "Eagle library", ".sch": "Eagle or KiCad 5 schematic", ".kicad_mod": "KiCad footprint",
    ".kicad_sym": "KiCad symbol library", ".kicad_pro": "KiCad project", ".pro": "KiCad 5 project", ".kicad_prl": "KiCad project settings", ".dsn": "OrCAD design", ".easm": "eDrawings", ".eprt": "eDrawings", ".skp": "SketchUp",
}
ASK_FOR = {"SolidWorks": "STEP (3D) or DXF/PDF (2D)", "CATIA": "STEP (3D) or DXF/PDF (2D)", "Creo": "STEP", "Inventor": "STEP or DXF/PDF",
           "Parasolid": "STEP", "JT": "STEP", "Fusion": "STEP", "Altium": "Gerber + drill files and a board STEP",
           "Allegro": "Gerber + drill files and a board STEP", "ODB++": "Gerber + drill files", "OrCAD": "Gerber + drill files and a PDF schematic",
           "eDrawings": "STEP", "SketchUp": "OBJ or STL", "Eagle": "Gerber + drill files, or open it in KiCad and save as .kicad_pcb / .kicad_sch",
           "KiCad 5": "open it in KiCad 6 or newer and save, or a PDF of the schematic",
           "KiCad footprint": "the board (.kicad_pcb)", "KiCad symbol": "the schematic (.kicad_sch)",
           "KiCad project": "the .kicad_pcb or .kicad_sch next to it"}

ALL_OPEN_EXTS = sorted(set(EXT_3D_CAD) | set(EXT_3D_MESH) | set(EXT_2D) | set(EXT_PCB) | set(EXT_SCH) | GERBER_STRICT | {".zip"})


def ext_of(path):
    p = path.lower()
    for e in (".kicad_pcb", ".kicad_sch"):
        if p.endswith(e):
            return e
    return os.path.splitext(p)[1]


def is_gerber_name(path):
    e = ext_of(path)
    return e in GERBER_STRICT


def kind_of(path):
    """('3d'|'2d'|'pcb'|'sch', format name) or (None, reason) for a file or a folder of Gerbers."""
    if os.path.isdir(path):
        return (KIND_PCB, "Gerber set") if gerber_files(path) else (None, "No CAD files in this folder")
    e = ext_of(path)
    if e in EXT_3D_CAD: return KIND_3D, EXT_3D_CAD[e]
    if e in EXT_3D_MESH: return KIND_3D, EXT_3D_MESH[e]
    if e in EXT_PCB: return KIND_PCB, EXT_PCB[e]
    if e in EXT_SCH: return KIND_SCH, EXT_SCH[e]
    if e in EXT_2D: return KIND_2D, EXT_2D[e]
    if e == ".zip": return (KIND_PCB, "Gerber zip") if zip_has_gerbers(path) else (None, "This zip has no Gerber files")
    if e in GERBER_STRICT: return KIND_PCB, "Gerber"
    if e in NOT_SUPPORTED: return None, not_supported_message(e)
    return None, f"{e or 'This file type'} isn't a CAD format Mag-D View knows"


SIDE_FILES = {
    ".kicad_pro": "This is the KiCad project file. Open the .kicad_pcb (board) or .kicad_sch (schematic) next to it.",
    ".pro": "This is a KiCad 5 project file. Open the board or schematic next to it (KiCad 6 or newer files open here).",
    ".kicad_prl": "This is KiCad's local project settings file. Open the .kicad_pcb or .kicad_sch next to it.",
    ".kicad_mod": "This is a single KiCad footprint, not a board. Open the .kicad_pcb that uses it.",
    ".kicad_sym": "This is a KiCad symbol library, not a schematic. Open the .kicad_sch that uses it.",
    ".lbr": "This is an Eagle parts library, not a board or drawing. Ask for the board's Gerber + drill files, "
            "or open the Eagle board in KiCad and save it as .kicad_pcb.",
    ".sch": "This is an Eagle or KiCad 5 schematic, which Mag-D View can't read. Open it in KiCad 6 or newer and save it "
            "(Eagle files import too), or ask for a PDF of the schematic.",
}


def not_supported_message(ext):
    if ext in SIDE_FILES:
        return SIDE_FILES[ext]
    what = NOT_SUPPORTED.get(ext, ext)
    ask = next((v for k, v in ASK_FOR.items() if k.lower() in what.lower()), "STEP, DXF, PDF or Gerber")
    return (f"{what} files are closed formats with no open reader, so Mag-D View can't open them. "
            f"Any CAD tool can export {ask}, and those open here.")


def gerber_files(folder):
    out = []
    try:
        for n in sorted(os.listdir(folder)):
            p = os.path.join(folder, n)
            if os.path.isfile(p) and is_gerber_name(p) and _looks_like_gerber(p):
                out.append(p)
    except OSError:
        pass
    return out if len(out) >= 2 else []


def _looks_like_gerber(p):
    try:
        with open(p, "rb") as f:
            head = f.read(4096)
    except OSError:
        return False
    return any(t in head for t in (b"%FS", b"%MO", b"G04", b"M48", b"%TF", b"FMAT", b"METRIC", b"INCH", b"%ADD"))


def zip_has_gerbers(path):
    import zipfile
    try:
        with zipfile.ZipFile(path) as z:
            return sum(1 for n in z.namelist() if is_gerber_name(n)) >= 2
    except Exception:
        return False


def scan_folder(folder):
    """Every CAD file below `folder`; a folder holding a Gerber set is listed once, as that set."""
    found = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        gset = gerber_files(root)
        if gset:
            found.append(root)
        for n in sorted(files):
            p = os.path.join(root, n)
            if gset and p in gset:
                continue
            k, _ = kind_of(p)
            if k and not (ext_of(p) == ".zip"):
                found.append(p)
            elif ext_of(p) == ".zip" and k:
                found.append(p)
    return found

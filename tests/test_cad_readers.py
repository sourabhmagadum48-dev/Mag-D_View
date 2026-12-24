"""0.6.0 CAD readers on small files made here (the real-world designs live outside the repo)."""
import os
import numpy as np
import pytest

pytest.importorskip("OCP")
pytest.importorskip("pyvista")


def _step_box(path, dx=10, dy=20, dz=30, colour=None):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.STEPCAFControl import STEPCAFControl_Writer
    from OCP.TDocStd import TDocStd_Document
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ColorType
    from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
    from OCP.TDataStd import TDataStd_Name
    shape = BRepPrimAPI_MakeBox(dx, dy, dz).Shape()
    doc = TDocStd_Document(TCollection_ExtendedString("doc"))
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    lab = st.AddShape(shape, False)
    TDataStd_Name.Set_s(lab, TCollection_ExtendedString("Lid"))
    if colour:
        ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
        ct.SetColor(lab, Quantity_Color(*colour, Quantity_TOC_RGB), XCAFDoc_ColorType.XCAFDoc_ColorSurf)
    w = STEPCAFControl_Writer(); w.SetColorMode(True); w.SetNameMode(True)
    w.Transfer(doc); w.Write(str(path))


def test_step_size_name_and_colour(tmp_path):
    from magd_view.cad import load3d
    p = tmp_path / "lid.step"
    _step_box(p, colour=(0.2, 0.4, 0.8))
    a = load3d.load(str(p))
    assert a.fmt == "STEP" and len(a.parts) == 1
    assert np.allclose(sorted(a.size()), [10, 20, 30], atol=0.01)
    part = a.parts[0]
    assert part.name == "Lid"
    assert part.props["Colour"].lower() != "none in file"
    rgb = np.asarray(part.mesh.cell_data["rgb"])[0]
    assert abs(int(rgb[2]) - 204) <= 30 and rgb[2] > rgb[0]


def test_step_without_colour_says_so(tmp_path):
    from magd_view.cad import load3d
    p = tmp_path / "plain.step"
    _step_box(p)
    a = load3d.load(str(p))
    assert any("colour" in n.lower() for n in a.notes)


def test_iges_reads(tmp_path):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.IGESControl import IGESControl_Writer
    w = IGESControl_Writer("MM", 1)
    w.AddShape(BRepPrimAPI_MakeCylinder(5, 12).Shape()); w.ComputeModel()
    p = tmp_path / "pin.igs"
    assert w.Write(str(p))
    from magd_view.cad import load3d
    a = load3d.load(str(p))
    assert a.fmt == "IGES" and a.n_triangles() > 10
    assert np.allclose(sorted(a.size()), [10, 10, 12], atol=0.1)


def test_meshes_and_their_fallback_notes(tmp_path):
    import trimesh
    from magd_view.cad import load3d
    box = trimesh.creation.box((4, 5, 6))
    for ext in ("stl", "obj", "ply", "glb"):
        p = tmp_path / f"box.{ext}"
        box.export(str(p))
        a = load3d.load(str(p))
        assert a.n_triangles() == 12, ext
        notes = " ".join(a.notes).lower()
        if ext == "glb":
            assert np.allclose(sorted(a.size()), [4000, 5000, 6000], rtol=1e-3)   # glTF is metres
            assert "metre" in notes
        else:
            assert np.allclose(sorted(a.size()), [4, 5, 6], atol=1e-6)
        if ext == "stl":
            assert "colour" in notes and "unit" in notes


def test_dxf_layers_and_units(tmp_path):
    import ezdxf
    from magd_view.cad import draw2d
    doc = ezdxf.new("R2018", units=4)
    doc.layers.add("OUTLINE"); doc.layers.add("HOLES")
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (100, 0), (100, 60), (0, 60)], close=True, dxfattribs={"layer": "OUTLINE"})
    msp.add_circle((10, 10), 1.6, dxfattribs={"layer": "HOLES"})
    p = tmp_path / "plate.dxf"; doc.saveas(p)
    d, _ = draw2d.read_dxf(str(p))
    f = draw2d.dxf_facts(d)
    assert f["units"] == "mm"
    names = [l["name"] for l in f["layers"]]
    assert "OUTLINE" in names and "HOLES" in names


def test_dwg_without_converter_explains(tmp_path, monkeypatch):
    from magd_view.cad import draw2d
    monkeypatch.setattr(draw2d, "oda_available", lambda: False)
    p = tmp_path / "x.dwg"; p.write_bytes(b"AC1032")
    with pytest.raises(Exception) as e:
        draw2d.dwg_to_dxf(str(p))
    assert "ODA" in str(e.value)


def test_3mf_colours_names_and_inches(tmp_path):
    import zipfile
    model = """<?xml version="1.0" encoding="UTF-8"?>
<model unit="inch" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
       xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02">
 <resources>
  <m:colorgroup id="2"><m:color color="#FF0000FF"/><m:color color="#0000FFFF"/></m:colorgroup>
  <object id="1" name="Wedge" type="model"><mesh>
   <vertices><vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/><vertex x="0" y="0" z="1"/></vertices>
   <triangles><triangle v1="0" v2="2" v3="1" pid="2" p1="0"/><triangle v1="0" v2="1" v3="3" pid="2" p1="1"/>
    <triangle v1="1" v2="2" v3="3" pid="2" p1="1"/><triangle v1="0" v2="3" v3="2" pid="2" p1="0"/></triangles>
  </mesh></object>
 </resources>
 <build><item objectid="1" transform="1 0 0 0 1 0 0 0 1 2 0 0"/></build>
</model>"""
    p = tmp_path / "wedge.3mf"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("3D/3dmodel.model", model)
    from magd_view.cad import load3d
    a = load3d.load(str(p))
    part = a.parts[0]
    assert part.name == "Wedge" and part.props["Colour"] == "from file"
    rgb = np.asarray(part.mesh.cell_data["rgb"])
    assert tuple(rgb[0]) == (255, 0, 0) and tuple(rgb[1]) == (0, 0, 255)
    b = part.mesh.bounds
    assert abs(b[0] - 50.8) < 1e-6 and abs(b[1] - 76.2) < 1e-6      # moved 2 in, 1 in wide, in mm
    assert "inch" in a.notes[0]


def test_finds_oda_in_versioned_folder(tmp_path, monkeypatch):
    """0.6.0 looked only in ...\\ODA\\ODAFileConverter\\, but ODA installs into a folder with the version in its name."""
    from magd_view.cad import draw2d
    monkeypatch.setenv("ProgramFiles", str(tmp_path)); monkeypatch.setenv("ProgramFiles(x86)", str(tmp_path / "x86"))
    for v in ("ODAFileConverter 25.12.0", "ODAFileConverter 26.10.0", "ODAFileConverter 26.4.0"):
        (tmp_path / "ODA" / v).mkdir(parents=True); (tmp_path / "ODA" / v / "ODAFileConverter.exe").write_text("")
    assert draw2d.find_oda().endswith("ODAFileConverter 26.10.0" + __import__("os").sep + "ODAFileConverter.exe")

"""0.6.0 CAD section: which files open where, and what it says about the ones it can't."""
import os
import pytest

from magd_view.cad import formats


@pytest.mark.parametrize("name,kind", [
    ("enclosure.STEP", "3d"), ("bracket.stp", "3d"), ("flange.igs", "3d"), ("part.brep", "3d"), ("scan.stl", "3d"),
    ("m.obj", "3d"), ("m.ply", "3d"), ("m.3mf", "3d"), ("m.glb", "3d"), ("m.gltf", "3d"), ("m.wrl", "3d"),
    ("layout.dxf", "2d"), ("layout.dwg", "2d"), ("drawing.pdf", "2d"), ("sheet.svg", "2d"), ("photo.png", "2d"),
    ("board.kicad_pcb", "pcb"), ("board.kicad_sch", "sch"), ("board-F_Cu.gbr", "pcb"), ("board.GTL", "pcb"),
])
def test_kind_of(name, kind, tmp_path):
    p = tmp_path / name
    p.write_text("x")
    assert formats.kind_of(str(p))[0] == kind


@pytest.mark.parametrize("name,hint", [("pump.SLDPRT", "STEP"), ("frame.CATPart", "STEP"), ("main.PcbDoc", "Gerber"),
                                       ("ctrl.brd", "Gerber"), ("x.ipt", "STEP")])
def test_native_formats_say_what_to_ask_for(name, hint, tmp_path):
    p = tmp_path / name
    p.write_text("x")
    kind, msg = formats.kind_of(str(p))
    assert kind is None and hint in msg


def test_unknown_file_is_refused_politely(tmp_path):
    p = tmp_path / "notes.xyz"
    p.write_text("x")
    kind, msg = formats.kind_of(str(p))
    assert kind is None and ".xyz" in msg


def test_gerber_folder_found_and_data_files_stay_in_data(tmp_path):
    for n, body in (("b-F_Cu.gbr", "%FSLAX46Y46*%\n%MOMM*%\nM02*\n"), ("b-B_Cu.gbr", "%FSLAX46Y46*%\n%MOMM*%\nM02*\n"),
                    ("b-PTH.drl", "M48\nMETRIC\n%\nM30\n")):
        (tmp_path / n).write_text(body)
    assert formats.kind_of(str(tmp_path)) == ("pcb", "Gerber set")
    from magd_view.ui.sections import is_cad_path
    assert is_cad_path(str(tmp_path / "b-F_Cu.gbr"))
    for n in ("run.csv", "run.tdms", "run.bin", "log.txt"):
        assert not is_cad_path(str(tmp_path / n))

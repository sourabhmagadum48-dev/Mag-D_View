"""2D drawings: DXF (ezdxf), DWG (via the free ODA File Converter, if installed), SVG and images. PDF uses Qt's PDF module."""
import os, shutil, tempfile


def oda_available():
    try:
        from ezdxf.addons import odafc
        return bool(odafc.is_installed())
    except Exception:
        return False


def dwg_to_dxf(path):
    if not oda_available():
        raise IOError("DWG needs the free ODA File Converter (opendesign.com). Install it once, then DWG files open here. "
                      "Or ask for a DXF or PDF export.")
    from ezdxf.addons import odafc
    out = os.path.join(tempfile.mkdtemp(prefix="magd_dwg_"), os.path.splitext(os.path.basename(path))[0] + ".dxf")
    odafc.convert(path, out, version="R2018", audit=True, replace=True)
    return out


def read_dxf(path):
    """Read a DXF, ASCII or binary. ASCII files go through ezdxf's recover mode, which also opens
    slightly damaged files (as CAD programs often write them)."""
    import ezdxf
    from ezdxf import recover
    with open(path, "rb") as f:
        binary = f.read(22).startswith(b"AutoCAD Binary DXF")
    if binary:
        doc = ezdxf.readfile(path)
        return doc, doc.audit()
    doc, auditor = recover.readfile(path)
    return doc, auditor


def dxf_facts(doc):
    from collections import Counter
    msp = doc.modelspace()
    by_layer = Counter(e.dxf.layer for e in msp)
    units = {0: "not set", 1: "in", 2: "ft", 4: "mm", 5: "cm", 6: "m"}.get(int(doc.header.get("$INSUNITS", 0) or 0), "other")
    layers = []
    for l in doc.layers:
        layers.append(dict(name=l.dxf.name, color=l.dxf.color, on=l.is_on() and not l.is_frozen(), count=by_layer.get(l.dxf.name, 0)))
    layouts = [lo.name for lo in doc.layouts]
    return dict(version=doc.dxfversion, entities=len(msp), units=units, layers=layers, layouts=layouts)


def draw_dxf(doc, scene, layout="Model", hidden=(), dark_bg=True):
    """Draw a DXF layout into a QGraphicsScene in drawing units (y up flipped by the view)."""
    from ezdxf.addons.drawing import RenderContext, Frontend, config
    from ezdxf.addons.drawing.pyqt import PyQtBackend
    ctx = RenderContext(doc)
    lay = doc.layouts.get(layout) if layout != "Model" else doc.modelspace()
    for name in hidden:
        if name in ctx.layers:
            ctx.layers[name].is_visible = False
    cfg = config.Configuration(background_policy=config.BackgroundPolicy.CUSTOM,
                               custom_bg_color="#060607" if dark_bg else "#ffffff",
                               color_policy=config.ColorPolicy.COLOR if dark_bg else config.ColorPolicy.COLOR_SWAP_BW,
                               lineweight_scaling=1.0)
    be = PyQtBackend(scene)
    Frontend(ctx, be, config=cfg).draw_layout(lay, finalize=True)
    return scene

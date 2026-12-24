"""Realistic 3D viewer for any 3D file: studio light, soft shadows, ambient occlusion, parts tree, explode/lift,
preset views, section plane, measuring, and part details on hover. View only: nothing here edits a file."""
import os, math, tempfile
import numpy as np
os.environ.setdefault("QT_API", "pyside6")

from PySide6.QtCore import Qt, QTimer, Signal, QPoint
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QTreeWidget, QTreeWidgetItem, QLabel,
                               QSlider, QCheckBox, QComboBox, QFileDialog, QFrame, QScrollArea, QSizePolicy)

from ...ui import theme
from .common import studio_colours, tool, button_row, section_label, info_html

_ENV_DIR = None


def _env_dir():
    """Soft studio light (a generated cube map, so no image files ship with the app)."""
    global _ENV_DIR
    if _ENV_DIR and os.path.isdir(_ENV_DIR):
        return _ENV_DIR
    from PIL import Image
    d = tempfile.mkdtemp(prefix="magd_env3_"); N = 128
    a = (np.arange(N) + .5) / N * 2 - 1; u, v = np.meshgrid(a, -a); one = np.ones_like(u)
    faces = {"posx": (one, v, -u), "negx": (-one, v, u), "posy": (u, one, -v), "negy": (u, -one, v), "posz": (u, v, one), "negz": (-u, v, -one)}
    for f, (x, y, z) in faces.items():
        n = np.sqrt(x * x + y * y + z * z); x, y, z = x / n, y / n, z / n
        # +y here is "up"; the renderer is told that it is the world's +Z (models are Z-up).
        # The map is read as sRGB, so walls must be fairly bright or metals (which only show what they reflect)
        # come out dark: 0.42 here was about 8% light after decoding.
        base = np.where(y > 0, 0.78 + 0.12 * y, 0.62 + 0.14 * (1 + y))      # soft white studio walls; the boxes add highlights
        for lx, ly, lz, sz, k in ((0.0, 1.0, 0.15, 0.22, 2.0),      # big soft box overhead (main light)
                                  (0.55, 0.55, 0.62, 0.10, 1.6),    # front-left strip
                                  (-0.65, 0.35, -0.65, 0.08, 1.1),  # back-right rim strip
                                  (0.0, -1.0, 0.0, 0.6, 0.35)):     # light bounced off the table
            l = np.array([lx, ly, lz]); l = l / np.linalg.norm(l)
            base = base + k * np.exp(-(1 - (x * l[0] + y * l[1] + z * l[2])) / sz * 6)
        img = np.clip(base * 190, 0, 255).astype(np.uint8)
        Image.fromarray(np.dstack([img, img, img])).save(os.path.join(d, f + ".jpg"))
    _ENV_DIR = d
    return d


def srgb_to_linear(rgb):
    c = np.asarray(rgb, np.float32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


def material_groups(mesh, part, span):
    """Split a small part (an electronic component or a fastener) into metal, gold and plastic surfaces by
    the colours its file gives them, so pins and shells shine like metal and bodies stay plastic.
    Large parts (enclosures, plates) keep one material: a light grey lid is not chrome."""
    import re
    name = (part.name or "").lower()
    # STEP files carry no materials. Finish by what the part is called, the way a CAD renderer guesses:
    # fasteners and standoffs are metal, enclosure shells are painted metal (a soft sheen, not chrome).
    if not part.metallic and re.search(r"standoff|spacer|screw|bolt|nut\b|washer|pem|rivet|insert", name):
        return [(mesh, 1.0, 0.32)]
    if not part.metallic and re.search(r"\b(base|lid|cover|case|enclosure|housing|chassis|bracket|panel)\b|_(base|lid)\b", name):
        return [(mesh, 0.35, 0.38)]
    rgb = np.asarray(mesh.cell_data["rgb"], np.float32) / 255.0
    b = mesh.bounds
    size = max(b[1] - b[0], b[3] - b[2], b[5] - b[4])
    n_cols = len(np.unique(np.asarray(mesh.cell_data["rgb"]).reshape(-1, 3), axis=0)) if len(rgb) else 0
    # A component opened on its own (a D-sub, a pin header) fills the whole view, so "small next to the rest"
    # isn't enough: a part with several colours that is component-sized (under 80 mm) is split too.
    small = size < 0.2 * span or (size < 80 and n_cols >= 2)
    if part.metallic or not small or not len(rgb):
        return [(mesh, part.metallic, part.roughness)]
    mx, mn = rgb.max(1), rgb.min(1); sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    r, g, bl = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    hue = (np.degrees(np.arctan2(np.sqrt(3) * (g - bl), 2 * r - g - bl)) + 360) % 360
    gold = (hue > 30) & (hue < 62) & (sat > 0.32) & (mx > 0.45)
    silver = (sat < 0.12) & (mx > 0.62)
    dark = (mx < 0.22) & ~gold & ~silver
    rest = ~(gold | silver | dark)
    out = []
    for mask, metal, rough in ((gold, 1.0, 0.28), (silver, 1.0, 0.32), (dark, 0.0, 0.55), (rest, 0.0, 0.42)):
        if mask.any():
            sub = mesh if mask.all() else mesh.extract_cells(np.where(mask)[0]).extract_surface()
            out.append((sub, metal, rough))
    return out


def software_renderer(plotter):
    """True when OpenGL is drawn by the CPU (no graphics driver), where shadows make every frame slow."""
    try:
        caps = plotter.ren_win.ReportCapabilities() or ""
    except Exception:
        return False
    low = caps.lower()
    return any(k in low for k in ("llvmpipe", "softpipe", "gdi generic", "microsoft basic render", "swiftshader", "software rasterizer"))


PART_NUMBER_WORDS = ("mpn", "part number", "partnumber", "part no", "p/n", "pn", "mfr", "manufacturer", "lcsc", "digikey",
                     "mouser", "description", "datasheet", "material")


def hover_keys(props, n=7):
    """What the hover card shows first: value, part numbers and maker, footprint, then size and colour."""
    keys = [k for k in ("Value",) if props.get(k)]
    keys += [k for k in props if k not in keys and props.get(k) and props.get(k) != "~"
             and any(w == k.lower() or w in k.lower().replace("_", " ") for w in PART_NUMBER_WORDS)]
    keys += [k for k in ("Footprint", "3D model", "In assembly", "Colour", "Materials", "Size", "Volume", "Side")
             if props.get(k) and k not in keys]
    return keys[:n]


class Viewer3D(QWidget):
    status = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        from pyvistaqt import QtInteractor
        self.asm = None
        self.actors = []          # per part: list of actors
        self.part_of = {}         # id(actor) -> part index
        self.offsets = None
        self.lift = {}            # part index -> lift mm
        self.selected = set()
        self.measure_pts = []
        self.measure_actors = []
        self.extra = []
        self.up = "Z"
        self.span = 100.0; self.center = np.zeros(3)
        self.quality = True
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        self.views = {}
        tb = [tool("FIT", "Fit everything (F)", cb=lambda: self.view("fit")), None]
        for n, k in (("ISO", "iso"), ("TOP", "top"), ("UNDERSIDE", "bottom"), ("FRONT", "front"), ("BACK", "back"), ("LEFT", "left"), ("RIGHT", "right")):
            tb.append(tool(n, f"{n.title()} view", cb=lambda _=False, k=k: self.view(k)))
        self.c_goto = QComboBox(); self.c_goto.setToolTip("Go to a group of parts (from the file's assembly and part references)")
        self.c_goto.setMinimumWidth(150); self.c_goto.activated.connect(self._goto)
        tb += [self.c_goto]
        self.b_measure = tool("MEASURE", "Click two points to measure", checkable=True, cb=self._measure_mode)
        self.b_quality = tool("STUDIO", "Soft shadows and ambient occlusion (turn off for very large models)", checkable=True, checked=True, cb=self._set_quality)
        self.b_floor = tool("FLOOR", "Show the floor and its shadow", checkable=True, checked=True, cb=self._set_floor)
        self.b_up = tool("UP: Z", "Which file axis points up (some tools export Y-up)", cb=self._toggle_up)
        tb += [None, self.b_measure, None, self.b_quality, self.b_floor, self.b_up, None,
               tool("PICTURE", "Save a PNG of this view", cb=self.save_picture), tool("+", "Zoom in", cb=lambda: self._zoom(1.25)),
               tool("−", "Zoom out", cb=lambda: self._zoom(0.8)), tool("RESET", "Reset view, explode, lift and section", cb=self.reset), None,
               tool("ADD FILE", "Add another 3D file or KiCad board to this view (for example the board inside its case)", cb=self.add_file_dialog),
               tool("FULL SCREEN", "Full screen (Esc or F11 comes back)", cb=self.toggle_full_screen)]
        lay.addWidget(button_row(*tb))
        split = QSplitter(Qt.Horizontal)
        self.plotter = QtInteractor(self, auto_update=False)
        self.plotter.enable_anti_aliasing("fxaa")
        split.addWidget(self.plotter.interactor)
        split.addWidget(self._side())
        split.setSizes([1000, 320]); split.setStretchFactor(0, 1)
        lay.addWidget(split, 1)
        self.hover = QLabel(self.plotter.interactor); self.hover.setVisible(False)
        self.hover.setStyleSheet(f"background:{theme.BG}; color:{theme.TEXT}; border:1px solid {theme.ACC}; border-radius:3px; padding:6px 8px;")
        self.hover.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._hover_timer = QTimer(self); self._hover_timer.setSingleShot(True); self._hover_timer.timeout.connect(self._do_hover)
        self._hover_pos = None
        iren = self.plotter.iren.interactor
        iren.AddObserver("MouseMoveEvent", self._on_move)
        iren.AddObserver("LeftButtonPressEvent", self._on_press, 1.0)
        # The camera style swallows VTK's LeftButtonRelease (0.6.0 bug: measure and click-to-pick never fired),
        # so clicks are read from Qt's own mouse events on the 3D widget.
        self.plotter.interactor.installEventFilter(self)
        self._press_xy = None
        iren.AddObserver("StartInteractionEvent", self._moving, 1.0)
        iren.AddObserver("EndInteractionEvent", self._still, 1.0)
        self._settle_timer = QTimer(self); self._settle_timer.setSingleShot(True); self._settle_timer.timeout.connect(self.settle)
        self._sharp = False
        self._fit_pending = False
        self.software = None          # found out once the window is on screen
        self._apply_background()

    def _detect_software(self):
        if self.software is not None:
            return
        self.software = software_renderer(self.plotter)
        if self.software and not os.environ.get("MAGD_FORCE_STUDIO"):
            self.b_quality.setChecked(False)
            self.b_quality.setToolTip("Studio light is off: this computer draws 3D without a graphics driver, so shadows "
                                      "would make it slow. Press to turn it on anyway.")

    # ------------------------------------------------------------------ side panel
    def _side(self):
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(8, 6, 8, 6); v.setSpacing(6)
        v.addWidget(section_label("Parts"))
        self.tree = QTreeWidget(); self.tree.setHeaderHidden(True); self.tree.setColumnCount(1)
        self.tree.itemChanged.connect(self._tree_changed); self.tree.itemSelectionChanged.connect(self._tree_selected)
        self.tree.setSelectionMode(QTreeWidget.ExtendedSelection)
        v.addWidget(self.tree, 3)
        v.addWidget(section_label("View"))
        def slider(name, lo, hi, cb, val=0):
            row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0)
            l = QLabel(name); l.setMinimumWidth(92); s = QSlider(Qt.Horizontal); s.setRange(lo, hi); s.setValue(val)
            r = QLabel(""); r.setObjectName("muted"); r.setMinimumWidth(52)
            s.valueChanged.connect(lambda x: cb(x, r)); h.addWidget(l); h.addWidget(s, 1); h.addWidget(r); v.addWidget(row)
            return s
        self.s_explode = slider("Explode", 0, 100, self._explode)
        self.s_lift = slider("Lift selected", 0, 100, self._lift)
        self.s_alpha = slider("See-through", 0, 90, self._alpha)
        row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(QLabel("Section")); self.c_sec = QComboBox(); self.c_sec.addItems(["Off", "X", "Y", "Z"]); h.addWidget(self.c_sec)
        self.chk_flip = QCheckBox("Flip"); h.addWidget(self.chk_flip); h.addStretch(1); v.addWidget(row)
        self.s_sec = slider("Section at", 0, 1000, self._section, 500)
        self.c_sec.currentIndexChanged.connect(lambda _: self._section(self.s_sec.value(), None))
        self.chk_flip.toggled.connect(lambda _: self._section(self.s_sec.value(), None))
        self.chk_labels = QCheckBox("Part values on chips (from the file)"); self.chk_labels.setChecked(True)
        self.chk_labels.toggled.connect(self._labels); v.addWidget(self.chk_labels)
        v.addWidget(section_label("Details"))
        self.info = QLabel("Point at a part to see what the file says about it."); self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(Qt.TextSelectableByMouse); self.info.setAlignment(Qt.AlignTop)
        sa = QScrollArea(); sa.setWidgetResizable(True); sa.setWidget(self.info); sa.setFrameShape(QFrame.NoFrame)
        v.addWidget(sa, 2)
        self.notes = QLabel(""); self.notes.setObjectName("muted"); self.notes.setWordWrap(True); v.addWidget(self.notes)
        w.setMinimumWidth(280)
        return w

    # ------------------------------------------------------------------ loading
    def set_assembly(self, asm):
        import pyvista as pv
        self._detect_software()
        self.asm = asm
        pl = self.plotter
        pl.clear_actors() if hasattr(pl, "clear_actors") else pl.clear()
        self.actors, self.part_of, self.lift, self.selected = [], {}, {}, set()
        self._picker = None
        self.extra = []
        self._clear_measure()
        b = np.array(asm.bounds()); c = np.array([(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2])
        self.center = c; self.span = max(b[1] - b[0], b[3] - b[2], b[5] - b[4], 1e-3)
        many = asm.n_triangles() > 3_000_000
        for i, p in enumerate(asm.parts):
            acts = []
            m = p.mesh
            if m is not None and m.n_cells:
                mm = m.compute_normals(cell_normals=False, split_vertices=True, feature_angle=35, consistent_normals=False,
                                       non_manifold_traversal=False) if not many else m
                if p.texture is not None and mm.active_texture_coordinates is not None:
                    t = pv.Texture(p.texture); t.SetUseSRGBColorSpace(True)
                    a = pl.add_mesh(mm, texture=t, pbr=True, roughness=p.roughness, metallic=p.metallic, smooth_shading=True,
                                    opacity=p.opacity, render=False, reset_camera=False)
                    a.prop.SetBaseColorTexture(t)
                else:
                    for sub, metal, rough in material_groups(mm, p, self.span):
                        # File colours are sRGB, but VTK's PBR shader takes colour scalars as linear light and
                        # brightens them again on output: a dark slate case (#33404c) came out light grey.
                        if "rgb" in sub.cell_data and "rgb_lin" not in sub.cell_data:
                            sub.cell_data["rgb_lin"] = srgb_to_linear(sub.cell_data["rgb"])
                        a = pl.add_mesh(sub, scalars="rgb_lin", rgb=True, pbr=True, roughness=rough, metallic=metal,
                                        smooth_shading=True, opacity=p.opacity, render=False, reset_camera=False, show_scalar_bar=False)
                        acts.append(a)
                    a = None
                if a is not None:
                    acts.append(a)
            for tm, img in p.textured:
                t = pv.Texture(img); t.SetUseSRGBColorSpace(True); t.SetInterpolate(True); t.SetMipmap(True)
                a = pl.add_mesh(tm.compute_normals(), texture=t, pbr=True, roughness=0.32, metallic=0.0, render=False, reset_camera=False)
                a.prop.SetBaseColorTexture(t); acts.append(a)
            if p.labels is not None:
                a = pl.add_mesh(p.labels, color="#ecebe6", pbr=True, roughness=0.6, render=False, reset_camera=False)
                a._magd_label = True; acts.append(a)
            for a in acts:
                self.part_of[id(a)] = i
            self.actors.append(acts)
        self._floor_actor = None
        self._build_floor()
        self._fill_tree()
        self._fill_goto()
        self.chk_labels.setVisible(any(p.labels is not None for p in asm.parts))
        notes = list(asm.notes)
        if self.software and not self.b_quality.isChecked():
            notes.append("Studio shadows are off because this computer has no 3D graphics driver (software drawing). "
                         "Press STUDIO to turn them on; it will be slow.")
        self.notes.setText("\n".join(notes))
        self.s_explode.setValue(0); self.s_lift.setValue(0); self.s_alpha.setValue(0); self.c_sec.setCurrentIndex(0)
        self.offsets = self._explode_dirs()
        self._apply_up()
        self._apply_background()
        self._set_quality(self.b_quality.isChecked() and not many)
        if many:
            self.b_quality.setChecked(False)
        self.view("iso")
        self._fit_pending = not (self.isVisible() and self.plotter.interactor.width() > 50)
        self._settle_timer.start(300)
        self.status.emit(self._facts())

    # ------------------------------------------------------------------ fit when first shown, sharpen when still
    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self._fit_if_pending)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._fit_if_pending)

    def _fit_if_pending(self):
        """A file opened in a tab that wasn't on screen was framed for a window of no size; frame it now."""
        if self._fit_pending and self.asm is not None and self.isVisible() and self.plotter.interactor.width() > 50:
            self._fit_pending = False
            self.view("iso")

    def _moving(self, *a):
        self._settle_timer.stop()

    def _still(self, *a):
        self._settle_timer.start(250)

    def settle(self):
        """Kept as a hook. 0.6.1 switched to 4x supersampling here and back to FXAA on every move; each switch
        added drawing passes on top of the shadow and occlusion passes, so the view got slower with every
        zoom until it hung. Edges stay smoothed by FXAA, which costs almost nothing."""
        return

    def _facts(self):
        a = self.asm; sx, sy, sz = a.size()
        bits = [a.fmt, f"{len(a.parts)} part{'s' if len(a.parts) != 1 else ''}", f"{a.n_triangles():,} triangles",
                f"{sx:.1f} × {sy:.1f} × {sz:.1f} mm"]
        bits += [f"{k}: {v}" for k, v in a.facts.items() if k not in ("Format",)][:3]
        return "   ·   ".join(bits)

    def _fill_tree(self):
        self.tree.blockSignals(True); self.tree.clear()
        root = QTreeWidgetItem([self.asm.name]); root.setFlags(root.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate)
        root.setCheckState(0, Qt.Checked); self.tree.addTopLevelItem(root)
        nodes = {(): root}
        for i, p in enumerate(self.asm.parts):
            path = tuple(p.path[:-1]) if len(p.path) > 1 else ()
            parent = root; key = ()
            for nm in path:
                key = key + (nm,)
                if key not in nodes:
                    it = QTreeWidgetItem([nm]); it.setFlags(it.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate)
                    it.setCheckState(0, Qt.Checked); parent.addChild(it); nodes[key] = it
                parent = nodes[key]
            label = p.name
            if p.props.get("Value") and p.props.get("Value") != p.name:
                label = f"{p.name}   {p.props['Value']}"
            it = QTreeWidgetItem([label]); it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(0, Qt.Checked)
            it.setData(0, Qt.UserRole, i); parent.addChild(it)
        root.setExpanded(True)
        if root.childCount() <= 12:
            for k in range(root.childCount()):
                root.child(k).setExpanded(root.child(k).childCount() <= 20)
        self.tree.blockSignals(False)

    def _leaf_items(self, item):
        out = []
        idx = item.data(0, Qt.UserRole)
        if idx is not None:
            out.append(idx)
        for k in range(item.childCount()):
            out += self._leaf_items(item.child(k))
        return out

    def _tree_changed(self, item, col):
        def walk(it):
            idx = it.data(0, Qt.UserRole)
            if idx is not None:
                vis = it.checkState(0) == Qt.Checked
                for a in self.actors[idx]:
                    a.SetVisibility(vis and (not getattr(a, "_magd_label", False) or self.chk_labels.isChecked()))
            for k in range(it.childCount()):
                walk(it.child(k))
        walk(item)
        self._render()

    def _tree_selected(self):
        sel = set()
        for it in self.tree.selectedItems():
            sel |= set(self._leaf_items(it))
        self.selected = sel
        if len(sel) == 1:
            p = self.asm.parts[next(iter(sel))]
            self.info.setText(info_html(p.name, p.props, "From the file. Empty fields are not in the file."))
        self._highlight()
        self.s_lift.blockSignals(True)
        self.s_lift.setValue(int(max([self.lift.get(i, 0) for i in sel] or [0]) / max(self.span, 1) * 100))
        self.s_lift.blockSignals(False)

    def _highlight(self):
        for a in getattr(self, "_hl", []):
            self.plotter.remove_actor(a, render=False)
        self._hl = []
        import pyvista as pv
        if self.selected and len(self.selected) < len(self.asm.parts):
            for i in list(self.selected)[:200]:
                m = self.asm.parts[i].mesh
                if m is None or not m.n_cells:
                    continue
                box = pv.Box(m.bounds).outline()
                a = self.plotter.add_mesh(box, color=theme.FLAME, line_width=2, render=False, reset_camera=False, lighting=False)
                a.SetPosition(*self._part_shift(i)); self._hl.append(a)
        self._render()

    # ------------------------------------------------------------------ look
    def _apply_background(self):
        bottom, top, floor = studio_colours()
        self.plotter.set_background(bottom, top=top)
        if getattr(self, "_floor_actor", None) is not None:
            self._floor_actor.prop.color = floor
        if self._light_only():
            try:
                self.plotter.remove_environment_texture()
            except Exception:
                pass
        else:
            try:
                ren = self.plotter.renderer
                ren.set_environment_texture(__import__("pyvista").cubemap(_env_dir(), prefix="", ext=".jpg"), is_srgb=True,
                                            show_background=False)
                ren.SetEnvironmentUp(0, 0, 1); ren.SetEnvironmentRight(1, 0, 0)   # the studio's ceiling is above Z-up models
            except Exception:
                pass
        self._lights()
        self.hover.setStyleSheet(f"background:{theme.BG}; color:{theme.TEXT}; border:1px solid {theme.ACC}; border-radius:3px; padding:6px 8px;")

    def _light_only(self):
        """Software OpenGL: skip image-based light (its first frame takes half a minute on the CPU)."""
        return bool(getattr(self, "software", False)) and not os.environ.get("MAGD_FORCE_STUDIO")

    def refresh_theme(self):
        self._apply_background(); self._render()

    def _lights(self):
        import pyvista as pv
        pl = self.plotter
        pl.remove_all_lights()
        c = getattr(self, "center", np.zeros(3)); s = getattr(self, "span", 100.0)
        key = pv.Light(position=(c[0] - s * 0.5, c[1] - s * 0.7, c[2] + s * 2.2), focal_point=tuple(c), intensity=1.3,
                       positional=True, cone_angle=60, show_actor=False)          # overhead soft key: shadows fall short and below
        fill = pv.Light(position=(c[0] + s * 1.4, c[1] - s * 0.6, c[2] + s * 0.6), focal_point=tuple(c), intensity=0.3)
        head = pv.Light(light_type="headlight", intensity=0.45 if self._light_only() else 0.08)
        for l in (key, fill, head):
            pl.add_light(l)

    def _build_floor(self):
        import pyvista as pv
        if self.asm is None:
            return
        b = self.asm.bounds(); s = self.span
        z = b[4] - s * 0.002
        f = pv.Plane(center=((b[0] + b[1]) / 2, (b[2] + b[3]) / 2, z), direction=(0, 0, 1), i_size=s * 12, j_size=s * 12)
        _, _, floor = studio_colours()
        self._floor_actor = self.plotter.add_mesh(f, color=floor, pbr=True, roughness=1.0, metallic=0.0, render=False, reset_camera=False, pickable=False)
        self._floor_actor.SetVisibility(self.b_floor.isChecked())

    def _set_floor(self, on):
        if getattr(self, "_floor_actor", None) is not None:
            self._floor_actor.SetVisibility(on); self._render()

    def _set_quality(self, on):
        pl = self.plotter; self.quality = on
        try:
            if on:
                r, b = max(self.span * 0.015, 0.3), max(self.span * 0.002, 0.02)
                pl.enable_shadows(); pl.enable_ssao(radius=r, bias=b, kernel_size=16, blur=True)
                # pyvista keeps the first SSAO pass, so a later model would get the first model's shading
                # radius (too wide or too thin); set it for this model.
                ssao = getattr(getattr(pl.renderer, "_render_passes", None), "_ssao_pass", None)
                if ssao is not None:
                    ssao.SetRadius(r); ssao.SetBias(b)
            else:
                pl.disable_shadows(); pl.disable_ssao()
        except Exception:
            pass
        self._render()

    def _toggle_up(self):
        self.up = "Y" if self.up == "Z" else "Z"
        self.b_up.setText(f"UP: {self.up}")
        self._apply_up(); self.view("iso")

    def _apply_up(self):
        for i, acts in enumerate(self.actors):
            for a in acts:
                a.SetOrientation(90 if self.up == "Y" else 0, 0, 0)
        if getattr(self, "_floor_actor", None) is not None:
            self._floor_actor.SetVisibility(self.up == "Z" and self.b_floor.isChecked())
        self._place()

    # ------------------------------------------------------------------ explode / lift / see-through / section
    def _explode_dirs(self):
        groups = {}
        for i, p in enumerate(self.asm.parts):
            groups.setdefault(p.group or p.name, []).append(i)
        dirs = np.zeros((len(self.asm.parts), 3))
        if len(groups) < 2:
            return dirs
        for g, idx in groups.items():
            bs = np.array([self.asm.parts[i].mesh.bounds for i in idx if self.asm.parts[i].mesh is not None])
            if not len(bs):
                continue
            gc = np.array([(bs[:, 0].min() + bs[:, 1].max()) / 2, (bs[:, 2].min() + bs[:, 3].max()) / 2, (bs[:, 4].min() + bs[:, 5].max()) / 2])
            d = gc - self.center
            for i in idx:
                dirs[i] = d
        return dirs

    def _part_shift(self, i):
        k = self.s_explode.value() / 100.0 * 1.2
        d = self.offsets[i] * k if self.offsets is not None else np.zeros(3)
        d = d + np.array([0, 0, self.lift.get(i, 0.0)])
        if self.up == "Y":
            d = np.array([d[0], -d[2], d[1]]) if False else np.array([d[0], d[1], d[2]])
        return tuple(d)

    def _place(self):
        for i, acts in enumerate(self.actors):
            pos = self._part_shift(i)
            for a in acts:
                a.SetPosition(*pos)
        self._highlight()

    def _explode(self, v, lab):
        if lab is not None: lab.setText(f"{v}%")
        self._place()

    def _lift(self, v, lab):
        mm = v / 100.0 * self.span * 0.8 if self.asm else 0
        if lab is not None: lab.setText(f"{mm:.0f} mm")
        targets = self.selected or self._auto_lid()
        for i in targets:
            self.lift[i] = mm
        self._place()

    def _auto_lid(self):
        """With nothing selected, lift the part group that sits highest (usually the lid or cover)."""
        if not self.asm or len(self.asm.parts) < 2:
            return set()
        tops = {}
        for i, p in enumerate(self.asm.parts):
            if p.mesh is not None and p.mesh.n_cells:
                g = p.group or p.name; tops[g] = max(tops.get(g, -1e18), p.mesh.bounds[5])
        g = max(tops, key=tops.get)
        return {i for i, p in enumerate(self.asm.parts) if (p.group or p.name) == g}

    def _shell_parts(self):
        """With nothing selected, see-through goes to the case: the biggest parts (within 70% of the largest)."""
        size = {}
        for i, p in enumerate(self.asm.parts):
            if p.mesh is not None and p.mesh.n_cells:
                b = p.mesh.bounds; size[i] = math.dist(b[0::2], b[1::2])
        if not size:
            return set()
        big = max(size.values())
        return {i for i, d in size.items() if d >= 0.7 * big}

    def _alpha(self, v, lab):
        if lab is not None: lab.setText(f"{v}%")
        if self.asm is None: return
        targets = self.selected or self._shell_parts()
        for i, acts in enumerate(self.actors):
            for a in acts:
                a.prop.opacity = 1 - v / 100.0 if i in targets else 1.0
        self._translucent(v > 0)

    def _translucent(self, on):
        """VTK's shadow and ambient-occlusion passes can't draw see-through parts (0.6.0 drew an empty view),
        so while anything is see-through those two passes pause and depth peeling sorts the glass."""
        pl = self.plotter
        try:
            if on:
                pl.disable_shadows(); pl.disable_ssao(); pl.enable_depth_peeling(number_of_peels=8)
            else:
                pl.disable_depth_peeling(); self._set_quality(self.quality); return
        except Exception:
            pass
        self._render()

    def _section(self, v, lab):
        import vtk
        axis = self.c_sec.currentText()
        for acts in self.actors:
            for a in acts:
                a.GetMapper().RemoveAllClippingPlanes()
        if axis != "Off" and self.asm is not None:
            b = self.asm.bounds(); k = "XYZ".index(axis)
            lo, hi = b[2 * k], b[2 * k + 1]; at = lo + (hi - lo) * v / 1000.0
            n = [0, 0, 0]; n[k] = 1 if self.chk_flip.isChecked() else -1
            o = [0, 0, 0]; o[k] = at
            plane = vtk.vtkPlane(); plane.SetOrigin(*o); plane.SetNormal(*n)
            for acts in self.actors:
                for a in acts:
                    a.GetMapper().AddClippingPlane(plane)
            if lab is not None: lab.setText(f"{at:.1f}")
        elif lab is not None:
            lab.setText("")
        self._render()

    def _labels(self, on):
        for acts in self.actors:
            for a in acts:
                if getattr(a, "_magd_label", False):
                    a.SetVisibility(on)
        self._render()

    # ------------------------------------------------------------------ camera
    def view(self, which):
        pl = self.plotter
        if self.asm is None:
            return
        b = self._shown_bounds()
        c = np.array([(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2]); s = self.span * 1.9
        dirs = {"iso": (-0.55, -0.85, 0.75), "top": (0, 0, 1), "bottom": (0, 0, -1), "front": (0, -1, 0.0001), "back": (0, 1, 0.0001),
                "left": (-1, 0, 0.0001), "right": (1, 0, 0.0001)}
        if which == "fit":
            pl.reset_camera(bounds=b); pl.camera.zoom(1.15); self._render(); return
        d = np.array(dirs.get(which, dirs["iso"]), float)
        if self.up == "Y":
            d = np.array([d[0], d[2], -d[1]])
        d = d / np.linalg.norm(d)
        up = (0, 1, 0) if which in ("top", "bottom") else ((0, 1, 0) if self.up == "Y" else (0, 0, 1))
        pl.camera.focal_point = tuple(c); pl.camera.position = tuple(c + d * s); pl.camera.up = up
        pl.camera.view_angle = 30
        pl.reset_camera(bounds=b); pl.camera.zoom(1.2)
        self._render()

    def frame(self, bounds, pad=1.6):
        """Keep the view direction, centre on `bounds` and zoom so they fill the view."""
        pl = self.plotter; b = np.array(bounds, float)
        c = np.array([(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2])
        r = max(np.linalg.norm(b[1::2] - b[0::2]) / 2, self.span * 0.01)
        cam = pl.camera; d = np.array(cam.position) - np.array(cam.focal_point); d /= (np.linalg.norm(d) or 1)
        dist = r * pad / math.tan(math.radians(cam.view_angle / 2))
        cam.focal_point = tuple(c); cam.position = tuple(c + d * dist)
        pl.renderer.ResetCameraClippingRange(); self._render()

    def _part_bounds(self, idxs):
        lo = np.full(3, np.inf); hi = np.full(3, -np.inf)
        for i in idxs:
            for a in self.actors[i]:
                if a.GetVisibility():
                    bb = a.GetBounds(); lo = np.minimum(lo, bb[0::2]); hi = np.maximum(hi, bb[1::2])
        return None if not np.all(np.isfinite(lo)) else [lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]]

    def _zoom_to_part(self, xy):
        """Double-click a part: zoom to it and show its details."""
        idx, _ = self._pick(xy)
        if idx is None:
            self.view("fit"); return
        b = self._part_bounds([idx])
        if b is not None:
            self.frame(b, pad=2.2)
        self._on_release(None, None, xy) if not self.b_measure.isChecked() else None

    # named groups: the file's own top-level groups, plus kinds read from part references (J1, U3, K2 ...)
    REF_KINDS = (("J", "Connectors"), ("P", "Connectors"), ("CN", "Connectors"), ("USB", "Connectors"), ("K", "Relays"),
                 ("U", "Chips (U)"), ("IC", "Chips (U)"), ("Q", "Transistors"), ("D", "Diodes and LEDs"), ("LED", "Diodes and LEDs"),
                 ("C", "Capacitors"), ("L", "Inductors"), ("F", "Fuses"), ("SW", "Switches"), ("Y", "Crystals"), ("X", "Crystals"),
                 ("TP", "Test points"), ("H", "Mounting holes"), ("MH", "Mounting holes"), ("R", "Resistors"))

    def view_groups(self):
        import re
        groups = {}
        if self.asm is None:
            return groups
        for i, p in enumerate(self.asm.parts):
            g = p.group
            if g:
                groups.setdefault(g, []).append(i)
            m = re.match(r"^([A-Z]{1,3})\d+\b", p.name or "")
            if m:
                for pre, kind in self.REF_KINDS:
                    if m.group(1) == pre:
                        groups.setdefault(kind, []).append(i); break
        kinds = {k for _, k in self.REF_KINDS}
        ref = {g: v for g, v in groups.items() if g in kinds}
        same = {frozenset(v) for v in ref.values()}
        # the file's own groups, minus one-off "X parts" bins and any that repeat a reference group
        top = {g: v for g, v in groups.items() if g not in kinds and len(v) < len(self.asm.parts)
               and not (len(v) == 1 and g.endswith(" parts")) and frozenset(v) not in same}
        return dict(list(top.items())[:12] + sorted(ref.items()))

    def _fill_goto(self):
        self.c_goto.blockSignals(True); self.c_goto.clear(); self.c_goto.addItem("GO TO …")
        self._groups = self.view_groups()
        for g, v in self._groups.items():
            self.c_goto.addItem(f"{g} ({len(v)})", g)
        self.c_goto.setVisible(bool(self._groups)); self.c_goto.blockSignals(False)

    def _goto(self, i):
        g = self.c_goto.itemData(i)
        if not g:
            return
        idxs = self._groups.get(g, [])
        self.tree.clearSelection()
        for k in idxs:
            it = self._item_for(k)
            if it is not None:
                it.setSelected(True)
        b = self._part_bounds(idxs)
        if b is not None:
            self.frame(b, pad=1.8)
        self.status.emit(f"{g}: {len(idxs)} part{'s' if len(idxs) != 1 else ''}")
        self.c_goto.setCurrentIndex(0)

    def toggle_full_screen(self):
        w = self.window()
        if w.isFullScreen():
            w.showNormal() if not getattr(self, "_was_max", False) else w.showMaximized()
        else:
            self._was_max = w.isMaximized(); w.showFullScreen()
            self.status.emit("Full screen: Esc or F11 comes back")

    # ------------------------------------------------------------------ add a second file to the scene
    def add_file_dialog(self):
        from .. import formats
        f, _ = QFileDialog.getOpenFileName(self, "Add a 3D file or KiCad board to this view", "",
                                           "3D files and KiCad boards (*.step *.stp *.iges *.igs *.brep *.stl *.obj *.ply *.3mf *.glb *.gltf *.wrl *.kicad_pcb);;All files (*)")
        if f:
            self.add_file(f)

    def add_file(self, path):
        """Put another file's parts into this view at the file's own coordinates (both files from the same design
        usually share an origin). If the two don't overlap at all, the new one is centred over the first in X and Y."""
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import QSettings
        from .. import load3d, kicad
        from ..model import Assembly
        if self.asm is None:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if path.lower().endswith(".kicad_pcb"):
                d = QSettings().value("cad/model_dirs", []) or []
                new = kicad.board_assembly(path, extra_model_dirs=[x for x in (d if isinstance(d, list) else [d]) if x])
            else:
                new = load3d.load(path)
        except Exception as e:
            QApplication.restoreOverrideCursor(); self.status.emit(f"Couldn't add {os.path.basename(path)}: {e}"); return
        stem = os.path.splitext(os.path.basename(path))[0]
        first = self.asm.name or "First file"
        for p in self.asm.parts:
            p.group = p.group or first
        def move(fn):
            for p in new.parts:
                if p.mesh is not None: p.mesh = fn(p.mesh)
                p.textured = [(fn(tm), img) for tm, img in (p.textured or [])]
                if p.labels is not None: p.labels = fn(p.labels)
        hide = []
        target = None
        if path.lower().endswith(".kicad_pcb"):
            # The case file may carry its own simple PCB and stand-in parts (named like the board's references).
            # Put the real board where the case's PCB is, and hide the stand-ins the real board replaces.
            for i, p in enumerate(self.asm.parts):
                if p.mesh is not None and p.name.split(":")[0].strip().lower() in ("pcb", "board"):
                    target = i; break
        overlap = True
        if target is not None:
            tb = np.array(self.asm.parts[target].mesh.bounds); bb = np.array(new.parts[0].mesh.bounds)
            tx, ty = tb[1] - tb[0], tb[3] - tb[2]; bx, by = bb[1] - bb[0], bb[3] - bb[2]
            if abs(tx - by) + abs(ty - bx) < abs(tx - bx) + abs(ty - by):
                c0 = ((bb[0] + bb[1]) / 2, (bb[2] + bb[3]) / 2, 0)
                move(lambda m: m.rotate_z(90, point=c0, inplace=False))
                bb = np.array(new.parts[0].mesh.bounds)
            shift = np.array([(tb[0] + tb[1]) / 2 - (bb[0] + bb[1]) / 2, (tb[2] + tb[3]) / 2 - (bb[2] + bb[3]) / 2, tb[4] - bb[4]])
            move(lambda m: m.translate(shift, inplace=False))
            refs = {p.name.strip().upper() for p in new.parts}
            hide = [target] + [i for i, p in enumerate(self.asm.parts)
                               if i != target and p.name.split(":")[0].strip().upper() in refs]
        else:
            a, b = np.array(self.asm.bounds()), np.array(new.bounds())
            overlap = a[0] <= b[1] and b[0] <= a[1] and a[2] <= b[3] and b[2] <= a[3]
            if not overlap:
                shift = np.array([(a[0] + a[1]) / 2 - (b[0] + b[1]) / 2, (a[2] + a[3]) / 2 - (b[2] + b[3]) / 2, 0])
                move(lambda m: m.translate(shift, inplace=False))
        for p in new.parts:
            p.path = (stem,) + tuple(p.path or (p.name,)); p.group = p.group or stem
        msg = f"Added {os.path.basename(path)}"
        if target is not None:
            msg += (f": placed on the case's {self.asm.parts[target].name}; hid {len(hide)} simple stand-in part(s) it replaces "
                    "(tick them in the parts list to see them again)")
        elif not overlap:
            msg += ": the two files don't share an origin, so it is centred over the first in X and Y"
        notes = list(self.asm.notes) + [msg]
        merged = Assembly(self.asm.name + " + " + stem, list(self.asm.parts) + list(new.parts), self.asm.fmt, self.asm.units, notes, dict(self.asm.facts))
        QApplication.restoreOverrideCursor()
        self.set_assembly(merged)
        for i in hide:
            it = self._item_for(i)
            if it is not None:
                it.setCheckState(0, Qt.Unchecked)

    def _shown_bounds(self):
        """Bounds of the parts on screen (never the floor), so Fit frames the model."""
        lo = np.full(3, np.inf); hi = np.full(3, -np.inf)
        for acts in self.actors:
            for a in acts:
                if a.GetVisibility():
                    bb = a.GetBounds()
                    if bb[0] <= bb[1]:
                        lo = np.minimum(lo, bb[0::2]); hi = np.maximum(hi, bb[1::2])
        if not np.all(np.isfinite(lo)):
            bb = self.asm.bounds(); return list(bb)
        return [lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]]

    def _zoom(self, f):
        self.plotter.camera.zoom(f); self._render()

    def reset(self):
        self.s_explode.setValue(0); self.s_alpha.setValue(0); self.c_sec.setCurrentIndex(0)
        self.lift = {}; self.selected = set(); self.tree.clearSelection(); self._place(); self._clear_measure(); self.view("iso")

    def save_picture(self):
        fn, _ = QFileDialog.getSaveFileName(self, "Save picture", (self.asm.name if self.asm else "view") + ".png", "PNG (*.png)")
        if fn:
            self.plotter.screenshot(fn); self.status.emit(f"Saved {fn}")

    def _render(self):
        try:
            self.plotter.render()
        except Exception:
            pass

    # ------------------------------------------------------------------ hover, click, measure
    def _on_move(self, obj, ev):
        self._hover_pos = obj.GetEventPosition()
        self._hover_timer.start(70)

    def _pick(self, xy):
        """Which part is under the pointer. 0.6.1 asked the graphics card to redraw the whole scene for every
        hover (about as slow as a frame with shadows), which made the view hang; now a ray is cast against
        per-part search trees built once per model, which takes about a millisecond."""
        import vtk
        if getattr(self, "_picker", None) is None:
            cp = vtk.vtkCellPicker(); cp.SetTolerance(0.0005); cp.PickFromListOn()
            for acts in self.actors:
                for a in acts:
                    cp.AddPickList(a)
                    try:
                        loc = vtk.vtkStaticCellLocator(); loc.SetDataSet(a.GetMapper().GetInput()); loc.BuildLocator()
                        cp.AddLocator(loc)
                    except Exception:
                        pass
            self._picker = cp
        p = self._picker
        if p.Pick(xy[0], xy[1], 0, self.plotter.renderer):
            a = p.GetActor()
            if a is not None and id(a) in self.part_of:
                return self.part_of[id(a)], p.GetPickPosition()
        return None, None

    def _do_hover(self):
        if self.asm is None or self._hover_pos is None or self.b_measure.isChecked():
            self.hover.setVisible(False); return
        idx, _ = self._pick(self._hover_pos)
        if idx is None:
            self.hover.setVisible(False); return
        p = self.asm.parts[idx]
        show = {k: p.props[k] for k in hover_keys(p.props)}
        self.hover.setText(info_html(p.name, show, "Click for every field in the file"))
        self.hover.adjustSize()
        x, y = self._hover_pos; h = self.plotter.interactor.height()
        px, py = x + 18, h - y + 14
        if px + self.hover.width() > self.plotter.interactor.width(): px = x - self.hover.width() - 12
        if py + self.hover.height() > h: py = h - y - self.hover.height() - 10
        self.hover.move(px, py); self.hover.setVisible(True); self.hover.raise_()

    def _on_press(self, obj, ev):
        self._press_xy = obj.GetEventPosition()

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if obj is self.plotter.interactor and ev.type() == QEvent.MouseButtonDblClick and ev.button() == Qt.LeftButton:
            r = obj.devicePixelRatioF()
            xy = (int(ev.position().x() * r), int((obj.height() - ev.position().y()) * r - 1))
            QTimer.singleShot(0, lambda: self._zoom_to_part(xy)); return True
        if obj is self.plotter.interactor and ev.type() == QEvent.KeyPress and ev.key() in (Qt.Key_Escape, Qt.Key_F11) \
                and self.window().isFullScreen() and not self.measure_pts:
            self.toggle_full_screen(); return True
        if obj is self.plotter.interactor and ev.type() == QEvent.MouseButtonRelease and ev.button() == Qt.LeftButton:
            r = obj.devicePixelRatioF()
            x, y = ev.position().x() * r, (obj.height() - ev.position().y()) * r - 1
            QTimer.singleShot(0, lambda xy=(int(round(x)), int(round(y))): self._on_release(None, None, xy))
        elif obj is self.plotter.interactor and ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_Escape and self.measure_pts:
            self._clear_measure(); return True
        return False

    def _on_release(self, obj, ev, xy=None):
        xy = xy if xy is not None else obj.GetEventPosition()
        if self._press_xy is None or abs(xy[0] - self._press_xy[0]) + abs(xy[1] - self._press_xy[1]) > 3:
            return
        if self.b_measure.isChecked():
            self._measure_click(xy); return
        idx, _ = self._pick(xy)
        self.tree.clearSelection()
        if idx is not None:
            p = self.asm.parts[idx]
            self.info.setText(info_html(p.name, p.props, "From the file. Empty fields are not in the file."))
            it = self._item_for(idx)
            if it is not None:
                it.setSelected(True); self.tree.scrollToItem(it)

    def _item_for(self, idx):
        stack = [self.tree.topLevelItem(k) for k in range(self.tree.topLevelItemCount())]
        while stack:
            it = stack.pop()
            if it.data(0, Qt.UserRole) == idx:
                return it
            stack += [it.child(k) for k in range(it.childCount())]
        return None

    def _measure_mode(self, on):
        self._clear_measure()
        self.status.emit("Measure: click two points on the model; points snap to corners near the cursor" if on else self._facts() if self.asm else "")

    def _measure_click(self, xy):
        import vtk, pyvista as pv
        self._pick(xy); cp = self._picker
        if cp is None or cp.GetActor() is None or id(cp.GetActor()) not in self.part_of:
            return
        pt = np.array(cp.GetPickPosition())
        pt, snapped = self._snap(cp, pt, xy)
        if len(self.measure_pts) >= 2:
            self._clear_measure()
        self.measure_pts.append(pt)
        a = self.plotter.add_mesh(pv.Sphere(radius=self.span * (0.006 if snapped else 0.004), center=pt), color=theme.LIMIT, render=False, reset_camera=False, pickable=False)
        self.measure_actors.append(a)
        if len(self.measure_pts) == 2:
            p0, p1 = self.measure_pts; d = np.linalg.norm(p1 - p0); dx, dy, dz = np.abs(p1 - p0)
            ln = self.plotter.add_mesh(pv.Line(p0, p1), color=theme.LIMIT, line_width=3, render=False, reset_camera=False, pickable=False, lighting=False)
            lb = self.plotter.add_point_labels([(p0 + p1) / 2], [f"{d:.3f} mm"], font_size=14, text_color="#111111",
                                               shape_color="#ffb020", shape_opacity=0.95, always_visible=True, render=False, reset_camera=False)
            self.measure_actors += [ln, lb]
            self.status.emit(f"Distance {d:.3f} mm   ΔX {dx:.3f}   ΔY {dy:.3f}   ΔZ {dz:.3f}   (third click starts again, Esc clears)")
        else:
            self.status.emit("Measure: first point set" + (" on a corner" if snapped else "") + ", click the second point")
        self._render()

    def _snap(self, cp, pt, xy, px=10):
        """Snap to the nearest corner of the face under the cursor when it is within `px` screen pixels."""
        try:
            ds, cid = cp.GetDataSet(), cp.GetCellId()
            if ds is None or cid < 0:
                return pt, False
            cell = ds.GetCell(cid); ids = cell.GetPointIds()
            a = cp.GetActor(); m = a.GetMatrix() if a is not None else None
            ren = self.plotter.renderer; best, bd = None, px
            for k in range(ids.GetNumberOfIds()):
                q = list(ds.GetPoint(ids.GetId(k))) + [1.0]
                if m is not None:
                    q = [sum(m.GetElement(i, j) * q[j] for j in range(4)) for i in range(4)]
                ren.SetWorldPoint(*q); ren.WorldToDisplay(); dx, dy, _ = ren.GetDisplayPoint()
                d = math.hypot(dx - xy[0], dy - xy[1])
                if d < bd:
                    best, bd = np.array(q[:3]), d
            return (best, True) if best is not None else (pt, False)
        except Exception:
            return pt, False

    def _clear_measure(self):
        for a in self.measure_actors:
            try: self.plotter.remove_actor(a, render=False)
            except Exception: pass
        self.measure_actors, self.measure_pts = [], []
        self._render()

    def close_view(self):
        try:
            self.plotter.close()
        except Exception:
            pass

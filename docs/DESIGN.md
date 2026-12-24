# Mag-D View design notes

## Goal
Open long, many-channel test records (TDMS, CSV or HBM catman .bin) and pan and zoom them as smoothly as a
short one. The drawing idea (min and max per pixel column) is a common one for big-data
viewers; no code from any other viewer is used.

## Data model
- Every channel is held in memory as a `numpy.float32` array with its own start time and
  sample interval (`model/channel.py`). Channels may have different rates.
- At load, `model/pyramid.py` builds a min/max pyramid: min and max of every 64 samples,
  then every 4,096, and so on (about 3% extra memory).

## Drawing
- `view/decimate.py`: for the visible time range and the plot width in pixels, returns min
  and max per pixel column from the coarsest pyramid level that still gives 2 blocks per
  column. At 2 samples per pixel or fewer it returns the raw samples (with dots when
  View > Show sample dots is on).
- Cursors, markers and limit lines are separate plot items, so moving them never recomputes
  the traces.
- Files load on a `QThread` with a progress bar and Cancel.

## File formats
- **TDMS** (`io/tdms_reader.py`, npTDMS): every numeric waveform channel, using
  `wf_increment`, `wf_start_offset` and `unit_string`. Mixed rates are fine.
- **CSV / TXT** (`io/csv_reader.py`): read in 32 MB chunks. Timing is treated as even:
  dt = (last time - first time) / (rows - 1).
- **catman binary .bin** (`io/catman_reader.py`, own code, no HBK library): little-endian.
  File header: int16 format ID, int32 data offset, comment and 32 reserved strings (int16
  length + text), int16 channel count, int32 max length, one int32 pointer per channel
  (header position + 2), int32 reduction factor. Channel header: int16 location, int32
  samples, name, unit, comment, int16 format (0 = numeric), int16 width (8 or 4), double date,
  int32 extended-header size and that block (double T0, double sample interval in ms, ...,
  byte 137 export format). Data follows at the data offset, channel after channel in header
  order. Time channels (unit s, evenly spaced, matching the header's interval) are hidden and
  give t0 to channels with the same length and rate. Reads use seek + `numpy.fromfile`
  for just the chosen channels and range. The layout is checked (pointers inside the header
  area, data inside the file) before anything is listed. `tools/make_catman_bin.py` writes
  the same layout for tests; a copy of the Rosette demo rebuilt with it matches the real
  file's size, data offset, data and trailer byte for byte.

## Calculated channels (0.5.0)
- **Formulas** (`calc/formula.py`): `[Name]` references are swapped for plain variable names, then
  the text is parsed with `ast.parse(mode="eval")`. Every node must be a number, a channel, a
  constant (pi, e, g0), an arithmetic or comparison operator, or a call to one of the listed
  functions with the right number of values; anything else (dots, indexing, strings, lambda,
  and/or, keywords) is refused with a plain message. The tree is then worked out with NumPy in
  float64 and stored as float32 in a normal `Channel` with `kind="formula"`.
- **Time base** (`calc/timebase.py`): the grid covers the time where all inputs have data. Default
  step is the fastest input's, starting on one of its own samples so it is sliced, not
  interpolated. Other inputs are linearly interpolated by index. Choices: fastest, slowest, a
  channel, a fixed rate. Scripts use the same rule in `align()`.
- **Dependencies:** a formula channel records its inputs' keys. Editing one hides itself and the
  channels that depend on it from its own channel list (no loops). After an edit, recalculation or
  rename, the channels that use it are worked out again in list order.
- **Saving** (`calc/store.py`): name, unit, formula, time base and colour, in the `calculations`
  list of `<file>.magd.json` or a `.magdcalc.json` set. Rebuilt in order on open or import;
  failures are reported, not dropped silently. Saving markers keeps the formulas and the other way
  round.
- **Scripts** (`calc/script.py`, `ui/script_panel.py`): the code is compiled and run with `exec` on a
  QThread. Its namespace holds `ch` (read-only views of the channel arrays, cut to the chosen
  range), `C1 C2 VIEW np align add_channel figure print`. Results (new channels, figures, output)
  are collected and handed to the main window only after a clean finish. Stop raises
  KeyboardInterrupt in the script's thread (`PyThreadState_SetAsyncExc`), so it acts between
  Python steps, not inside one long NumPy call.
- **Trust:** scripts opened from a file are run only after the trust prompt unless their SHA-256 is
  in the trusted list (QSettings `scripts/trusted`) or they are one of the bundled examples. Scripts
  typed or saved in the panel are trusted. Nothing runs scripts automatically.

## Looks (0.5.1)
- `ui/palettes.py` holds the three looks (light, medium, dark) as plain colour values: UI colours,
  stock trace colours (same position in each look, so a trace keeps its place) and code colours.
  No Qt, so any part of the app, the CAD section included, can use the same colours.
- `ui/theme.py` applies a look: module-level colour names, the app's style sheet and palette, and
  pyqtgraph's defaults. `MainWindow.set_theme` then redraws the plots, recolours stock traces,
  re-colours the script panel's code and every open script plot window, and saves the choice.

## CAD section (0.6.0)
- One window, two sections. `ui/sections.py` puts the existing central widget into a stack and
  adds the DATA | CAD switch after the logo. `magd_view.cad` is imported only when CAD is first
  opened (`cad.create_section`), so the Data section's start-up and memory are unchanged and it
  still works where the CAD libraries are missing. In CAD the Data actions are disabled and
  their menus and toolbar buttons hidden; leaving CAD restores exactly what was enabled before.
- Reading is always off the screen thread (`cad/ui/common.run_in_thread`, results delivered back
  through a QObject on the screen thread). Widgets are only made on the screen thread.
- 3D: OpenCascade XCAF reads STEP/IGES/BREP with the assembly tree, names and colours, meshed per
  face so colours stay per face. Meshes come in through trimesh (glTF converted from metres).
  Everything becomes `cad/model.Assembly` of `Part`s (mesh with per-cell RGB, props, path).
  `cad/ui/view3d.Viewer3D` draws it with PyVista/VTK: PBR, image-based light from a soft-box
  cubemap, key/fill/head lights, floor, shadows and SSAO (off when the OpenGL is software-only).
- KiCad: gerbonara parses boards and schematics (a few KiCad 8 details it doesn't know, like
  portrait paper, knock-out text, bare bold flags and font colours, are smoothed in memory
  first; nothing is written back). Board pictures are built from the copper, mask, silk and
  drill layers rastered separately and mixed in the file's colours (one combined SVG was up to
  60x slower). Part models are placed with the footprint's offset, scale and rotation read
  from the file text. Schematics are drawn by our own SVG writer in KiCad's colours.
- 2D: ezdxf's drawing add-on into a QGraphicsScene (layers, layouts, file colours); PDF with
  QtPdf; SVG with QtSvg.

## Memory sizing (float32)
| Rate | Per channel per hour |
|---|---|
| 10 kHz | about 144 MB |
| 1 kHz | about 14 MB |
| 100 Hz | under 2 MB |

A 150 to 200 channel, mixed-rate, one-hour test fits as TDMS when only the slow channels
are many; untick channels or set a time range in the Open dialog for larger files.

## Known limits
- **CSV with mixed rates:** one CSV forces every channel onto the fastest rate's rows
  (for example about 29 GB for 200 channels at 10 kHz for an hour). Use TDMS for such tests.
- **Blank CSV cells:** `_parse_block` splits on whitespace, so blank cells shift the
  columns. Not fixed yet.
- **catman .bin:** tested only on format ID 5012 and on simulated data; packed 16-bit
  integer exports are skipped; data is assumed to be stored in header order.
- No read-from-disk mode yet for files bigger than half the PC's RAM.

## Code layout
```
magd_view/
  app.py              start-up, theme, Windows taskbar icon
  model/              Channel, min/max pyramid, marks (markers, limits, crossings, stats)
  io/                 tdms_reader, csv_reader, catman_reader, export, reader registry
  view/decimate.py    per-pixel min/max
  calc/               formula, timebase, store, script, examples/
  ui/                 main_window, plot_area, plot_tools, channel_panel, readout,
                      open_dialog, formula_dialog, script_panel, figure_window, theme, brand
  live/base.py        LiveSource hook (live streaming on hold)
```

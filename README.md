# Mag-D View 0.7.0: offline viewer for big test data and CAD files

Part of the Mag-D tools. Earlier builds were called Mad G Viewer.
0.3.0 brought the graphite look: black and dark gray, white HUD lines, logo G and icon 7,
with red kept for cursor C1. 0.4.0 adds the right-click plot menu: measure, markers,
limit lines, raw sample table and statistics. 0.4.1 reads the standard test CSV
(row 1 channel names, row 2 units, column 1 time in seconds). 0.4.4 takes the legend
off the plot; colours are changed in the channel list. 0.4.5 keeps negative (T minus)
start times from the Open dialog, labels each strip's Y axis with its units, and adds
View > Show sample dots. 0.4.6 opens HBM catman binary (.bin) files. 0.4.7 adds a light
theme, a plot-only view (F11, F2, Esc), a choice of overview channel, and fixes CSVs
bigger than 32 MB failing to open. 0.5.0 adds calculated channels: formulas
(Calc > New calculated channel) and a Python script panel (F8). 0.5.1 adds a third look,
Medium, between Light and Dark. 0.6.0 adds the CAD section: a DATA | CAD switch in the toolbar
opens a view-only viewer for 3D models, 2D drawings, PCB boards and schematics. 0.6.1 fixes
measure, see-through, the DATA button and blank tabs, adds a theme switch at the top right, a side
list of open files, a check before switching sections, and a more realistic 3D look. 0.6.2 fixes a 3D lag, true
colours for dark parts, metal pins on single parts, and puts a KiCad board into its case file. 0.7.0 brings the
Console look: Light, Slate and Dark, bundled fonts, an icon toolbar and a live readout strip above the plots.

A fast viewer for large test data files. It opens TDMS, CSV and HBM catman .bin files, keeps every
channel in memory as 32-bit floats, and draws only the min and max of each pixel
column, so a long, many-channel record pans and zooms as smoothly as a short one.
Live streaming is on hold; `magd_view/live/base.py` is the hook for it.

## Run it on Windows (MadG or any PC with Python)
1. Install Python 3.12, 64-bit, from python.org (tick "Add python.exe to PATH").
2. Double-click `setup_windows.bat` once. It makes a `.venv` folder here and installs
   numpy, PySide6, pyqtgraph, npTDMS, the CAD libraries (OpenCascade, VTK, PyVista, trimesh,
   ezdxf, gerbonara), pytest and PyInstaller. The CAD libraries make the download bigger
   (several hundred MB); the Data section never loads them.
3. Double-click `run_viewer.bat`, or drag a .tdms, .csv or .bin file onto it.

`setup_windows.bat` only installs the libraries; it does not make an .exe.

## Make the .exe (Windows only)
Double-click `build_exe.bat`. It runs `setup_windows.bat` first if there is no `.venv`,
installs PyInstaller, and builds **`dist\MagD-View-v<version>.exe`** (for example `MagD-View-v0.6.0.exe`): one file with the Mag-D View
icon built in and no console window. It takes a few minutes. Copy that one file anywhere
and double-click it, or drop a .tdms, .csv or .bin file on it; Python is not needed to run it.
The first start of a one-file .exe takes a few seconds while it unpacks. The `build`
folder and `MagD-View-v<version>.spec` it leaves behind can be deleted.

From a terminal instead:
```
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m magd_view sample-data\HF-SAMPLE.tdms
```

## Using it
- **Open:** File > Open (Ctrl+O), or drop a file on the window. The open dialog lists
  the channels with a memory estimate; untick channels or set a time range for big files.
- **Zoom:** drag across a plot to zoom to that span. Wheel zooms time around the pointer.
  Ctrl+wheel zooms one strip's Y axis. Shift+drag pans. Double-click or Home fits all.
  Backspace goes back to the previous zoom.
- **Overview bar:** under the plots. Click to jump there, or drag the highlighted box.
  The dropdown at its left picks the channel it shows; right-click a channel in the list >
  Show in overview does the same. The choice stays while you tick or untick others.
- **Light, Slate or Dark:** the sun / half / moon switch at the right of the toolbar, or View > Theme > Light, Slate or Dark. Ctrl+Shift+T goes to the next
  one (light, medium, dark, light...). The app remembers it; dark is the default. Windows,
  dialogs, plots, the script panel and script plots all follow it. Stock trace colours follow the
  look; a colour you picked yourself stays. The colours are in `magd_view/ui/palettes.py`.
- **Plot only:** F11 hides the channel list, cursor table and toolbar and fills the screen.
  F2 shows the channel list over the plot (F2 again, or a click on the plot, hides it).
  Esc or F11 brings back the view as it was. Ctrl+B hides or shows just the channel list.
  Esc first hides the channels over the plot, then clears a measure box, then leaves plot only.
- **Channels shown:** every channel is ticked when a file opens. View > Hide all channels
  unticks them all, then tick the ones you want; View > Show all channels brings them all back.
  The plot has no legend: each channel's name, colour, unit and strip are in the channel list.
  Each strip's Y axis is labelled with its unit, or its units joined ("bar, K") when it mixes them.
- **Negative time:** a time column that starts below zero (a T minus countdown) is kept as it is,
  from the Open dialog too. Leaving the dialog's time range as it opened reads the whole file.
- **Sample dots:** View > Show sample dots (off when the app starts) marks each sample with a
  dot once you zoom in far enough to see single samples.
- **Colours:** click a channel's colour in the channel list, or right-click it and choose
  Change colour…, to pick a new colour for that trace. Select several channels first to give
  them all one colour. Colours go back to the defaults when the file is opened again.
- **Strips:** channels with the same unit share a strip. Right-click channels in the list
  to move them to another strip, show only them, or show all. Tick boxes show and hide.
- **Cursors:** drag C1 and C2. The table shows values at each cursor, the difference,
  and min, max and mean between them. V brings both cursors into view; C hides them.
- **Export:** Ctrl+E writes the channels shown, between the cursors (or the view when
  cursors are off), to CSV. Ctrl+P saves a PNG of the plots.
- **Status bar:** samples in view, points drawn, values read and redraw time.

## CAD section (0.6.0, 0.6.1)
Click **CAD** in the toolbar (Ctrl+2; **DATA** or Ctrl+1 goes back). Mag-D View asks before it
switches (tick "Don't ask again" to stop the question). The **THEME** switch at the top right
(LIGHT, MEDIUM, DARK) works in both sections. The Data section stays as it
was, with its file still open. The CAD libraries load the first time you open CAD, so the Data
section starts as fast as before. Nothing in CAD edits, converts or uploads a file.

- **Open:** CAD > Open CAD files (Ctrl+O while in CAD), CAD > Open folder (a Gerber set, or a
  folder of CAD files), or drop files on the window. Open files are listed under OPEN FILES on the
  left (scroll bar, CLOSE FILE, CLOSE ALL); the library below keeps recent files by kind. Dropping a CAD file while in Data switches to CAD.
- **3D (STEP, IGES, BREP, STL, OBJ, PLY, 3MF, glTF/GLB, OFF, VTK, VRML, COLLADA):** studio
  light with soft shadows and ambient occlusion, the colours and part names from the file,
  parts tree with tick boxes, Explode, Lift selected (a lid), See-through, Section (X, Y or Z
  with flip), preset views, Measure (two clicks; points snap to corners; Esc clears), Picture (PNG).
  See-through with nothing selected makes the case clear and keeps the parts inside solid.
  GO TO frames a group of parts (Connectors, Chips, Relays and so on); double-click a part to zoom
  to it; FULL SCREEN (Esc comes back); ADD FILE puts a second 3D file or KiCad board in the same
  view, for example the board inside its enclosure (files that share an origin line up). When the case
  file has its own simple PCB part, the KiCad board is placed on it and the case's stand-in blocks
  named like the board's parts are hidden. Point at a part for its name,
  assembly path, colour and size; click it for everything the file says.
  When a file has no colours (STL, most OBJ) parts are drawn in neutral grey, and the notes
  under the details say so. STL, OBJ and PLY have no units: millimetres are assumed and said.
  glTF is in metres and shown in millimetres.
  On a PC without a 3D graphics driver the studio shadows start switched off (STUDIO turns them on).
- **PCB (KiCad .kicad_pcb, Gerber + drill folder or zip):** 2D LAYOUT (realistic, top or
  bottom, in the mask, silkscreen and finish colours from the file, or LAYER COLOURS with
  each layer on or off), 3D BOARD (the board with every part's 3D model placed as in KiCad;
  hover a part for reference, value, footprint, any other fields such as part numbers, side,
  position and rotation), and SCHEMATIC when the .kicad_sch is next to the board.
  3D models are found in the board's folder, KiCad's 3D library when KiCad is installed
  (KICAD*_3DMODEL_DIR), and folders you add in CAD > 3D model folders for boards. A part
  whose model isn't found is a flat grey block over its pads, and the notes count them.
  The text on chips is the Value field from the file, not a real marking.
  Gerbers carry no thickness or colours: 1.6 mm and green are assumed and said.
- **Schematic (.kicad_sch):** all sheets of a hierarchy, sheet picker, point at a symbol for
  its fields, Find part (for example U3).
- **2D (DXF, DWG, PDF, SVG, images):** DXF with its layers (tick to hide), layouts and the
  file's own colours, on black or white paper; binary DXF too. DWG needs the free ODA File
  Converter installed; without it the message says so. PDF drawings stay vector at any zoom.
  Measure in the file's units.
- **Closed formats** (SolidWorks, CATIA, Creo, NX, Inventor, Parasolid, JT, Fusion, Altium,
  Allegro, Eagle, OrCAD, eDrawings) have no open reader. Opening one says which export to ask
  for (STEP, DXF/PDF or Gerber).
- **Looks:** CAD follows View > Theme (Light, Slate, Dark), including the 3D studio backdrop.

## Calculated channels (Calc menu)
- **Formula channel:** Calc > New calculated channel (Ctrl+N, or the ƒ+ Calc button). Give it
  a name and unit and type a formula, for example `[P tank LOX] - [Pc chamber]` or
  `Thrust * 1000 / g0`. Double-click a channel or a function to insert it. The check line
  says what's wrong as you type, or how many samples and how much memory it will take; Preview
  draws it first. The channel goes in the **Calculated** group (`ƒ` in front) and works like
  any other: cursors, readout, statistics, limits, CSV export.
- **Formula language:** channels in square brackets (`[Pc chamber]`), or bare when the name has
  no spaces (`Thrust`); `[Group/Name]` when two groups share a name. `+ - * / **`, brackets,
  comparisons give 1 or 0. Functions: `abs sqrt exp log log10 sin cos tan atan2`,
  `min(a, b) max(a, b) clip(x, lo, hi) where(cond, a, b)`, `deriv(x)` (per second),
  `integ(x)` (running integral), `smooth(x, s)` (moving mean over s seconds), `tare(x, s)`
  (minus its mean over the first s seconds), `shift(x, s)` (later by s seconds).
  Constants `pi e g0`. A formula can use another calculated channel.
- **Different rates:** the time base is the fastest input unless you pick the slowest input,
  a channel or a fixed rate. Other inputs are interpolated onto it (the check line names
  them), over the time where every input has data.
- **Safe:** a formula is checked against a short list of what's allowed before it is worked
  out; it can't run code or touch files.
- **Edit, copy, delete:** right-click a calculated channel: Edit formula…, Duplicate,
  Recalculate, Delete. Renaming one updates the formulas that use it; deleting one asks before
  deleting the channels that use it.
- **Keep them:** Calc > Save calculations with the file writes the formulas into
  `<file>.magd.json` (next to markers and limits); they come back by themselves when you open
  that file. Calc > Export calculation set / Import calculation set (`.magdcalc.json`) reuses
  the formulas on another test with the same channel names; any it can't make are listed.

## Script panel (Calc > Script panel, F8)
- Python editor under the plots. Run (F5), Stop, New, Open…, Save, Save as…. The Script list
  shows your scripts folder (`Documents\Mag-D View\scripts`) and three examples
  (thrust_vs_pc.py, spectrum.py, channel_list.py). Data picks what the script gets: the whole
  record, the time in view, or C1 to C2.
- What a script gets: `ch["Pc chamber"]` (channels, with `.t .y .dt .t0 .unit .name`,
  `.between(t1, t2)`, `.at(t)`, `.resample(dt)`; `ch.names()` lists them), `C1`, `C2`,
  `VIEW`, `np` (NumPy) and `align(a, b, ...)`, which returns `t, ya, yb, ...` on one time base.
- What it gives back: `add_channel("name", values, like=channel)` (or `dt=`, `t0=`, `unit=`,
  `strip=`) adds a `py` channel to the Calculated group; `fig = figure("title")` then
  `fig.plot(x, y, name=..., x="axis title", y="axis title")` or `fig.scatter(...)` opens a plot
  window with Copy picture, Export PNG and Export CSV; `print()` goes to Output.
- It runs in the background, so the app stays usable; Stop interrupts it. The test data is
  read-only to scripts. Nothing is added when a script fails: Output shows the error and
  the editor marks the line. Running a script again replaces its own channels.
- Script channels are not saved with the file; run the script again to bring them back.
- **Trust:** a script is a Python program with your rights on the PC (files, network).
  Scripts never run by themselves. One you typed here, saved from here or an example runs
  straight away; one opened from anywhere else asks first: Run once, Trust this file and run
  (remembered for those exact contents), or Cancel. Share formulas rather than scripts where
  you can.
- In the .exe, scripts can use NumPy and the parts of Python the app itself uses. For SciPy
  or other libraries, run Mag-D View from Python (`run_viewer.bat`) with them installed.

## Right-click plot menu
Right-click any strip. The keys work too, at the spot under the pointer.

| Section | Item | Key |
|---|---|---|
| Zoom | Zoom back, Fit all | Backspace, Home |
| | Set time range… (type From and To) | Ctrl+R |
| | Fit Y of this strip | Y |
| Measure | Measure here: crosshair and a box with the time and every channel's value at the nearest sample. Click the plot or press Esc to clear | M, Esc |
| | Put C1 here, Put C2 here | 1, 2 |
| | Measure C1 to C2 (table): cursors on, table shown | |
| Mark | Add marker here…: labelled line across every strip | K |
| | Add limit line on this strip…: labelled level with a count of crossings in view | L |
| | Show as table: raw samples of this strip in view, up to 100,000 rows, Copy for Excel | T |
| Edit | Copy picture of the plots, Copy values at cursors, Export CSV and PNG, Remove this marker or limit (right-click on the line), Clear all | Ctrl+Shift+C |
| View | Cursors, Grid, Show sample dots; Set Y range of this strip…; Y range auto or fixed; Move channel to strip; Hide this strip; Show all channels | C, G |
| Extras | Put C1 on the max or min in view (of the trace you right-clicked), Statistics of the view… (min, max, mean, RMS, std dev), Save and Load markers and limits | |

Markers and limits are saved next to the data file as `<file>.magd.json` (for example
`run.tdms.magd.json`). When that file exists, the status bar says so on open; load it with
Mark > Load markers and limits. Limit crossings are counted when up to 20 million samples
are in view; zoom in to see the count on bigger views. The same items are in the
Edit, View, Measure, Mark and Data menus at the top.

## Files it reads
- **TDMS:** every numeric waveform channel, using `wf_increment`, `wf_start_offset` and
  `unit_string`. Channels may have different rates. Without `wf_increment`, time counts samples.
- **Standard test CSV (default):** row 1 channel names, row 2 units (for example
  `Time, PPR-O, PT-3, TC-01` over `Sec, Bar (Abs), Bar (Abs), C`), column 1 time in
  seconds (ms, us and min in the units row are converted).
- **Files outside that layout still load (0.4.2):** no units row means blank units, so all
  channels share one strip; no header at all names the channels Ch1, Ch2 and so on; a first
  column that isn't an increasing time column is loaded as a channel, and the x axis counts
  samples, labelled "Samples (no time column in the file)".
- **Other CSV / TXT:** comma, semicolon or tab separated, decimal point or comma, header lines
  skipped, names like `Pc chamber (bar)` or `Druck [bar]` split into name and unit. The
  first column is time when its name says so (time, zeit, t, timestamp) or it holds
  date-time text. Timing is treated as even: dt = (last time - first time) / (rows - 1).
- **HBM catman binary (.bin, 0.4.6):** read directly, no HBK library needed. Every numeric
  channel (64-bit and 32-bit floats) with its name and unit. The sample rate comes from each
  channel's header, and catman's own time channels ("Time 1 - default sample rate",
  "Zeit - Standardmessrate") give the start time; they are not listed as data channels.
  Text and date channels are skipped. Only the ticked channels and the chosen time range are
  read from disk. Tested on catman's format ID 5012 (the Rosette demo file and our own
  `sample-data/CATMAN-SAMPLE.bin`); other versions open only if their layout checks out,
  otherwise a message names the format ID. A .bin that isn't from catman (for example a
  LabVIEW raw binary) gets a clear message; LabVIEW raw .bin is planned separately.

## How it stays fast
- `model/pyramid.py`: at load, min and max of every 64 samples, then every 4,096, and so on
  (about 3% extra memory).
- `view/decimate.py`: for the visible range and plot width, min and max per pixel column,
  read from the coarsest pyramid level that still gives 2 blocks per column. At 2 samples
  per pixel or fewer it returns the raw samples, with dots when they are far apart.
- Files load on a background thread with a progress bar and Cancel.
- Cursors are separate items, so moving one never recomputes the traces.

## Tests and timing
```
.venv\Scripts\python -m pytest -q tests
.venv\Scripts\python tools\make_big.py D:\MadG\BIG.tdms 64 10
.venv\Scripts\python tools\perf_check.py D:\MadG\BIG.tdms 16
```
`perf_check.py` loads the file and times redraws at several zoom levels with 16 channels
shown at 1920 px. Measured on a 4-core cloud machine without a GPU (Dec 14, 2026):

| Case | Result |
|---|---|
| Load 1.54 GB TDMS, 64 ch x 6,000,000 samples, incl. summary | 3.0 to 4.8 s |
| Min/max work per redraw, 16 channels | 5 to 16 ms |
| Full redraw including painting | 28 to 51 ms |
| HF-SAMPLE.tdms spike at 9.37 s | 41.32 bar at Fit all, 12 raw samples zoomed in |

## Code layout
```
magd_view/
  app.py              start-up, theme, Windows taskbar icon
  model/              Channel, min/max pyramid, marks (markers, limits, crossings, stats)
  io/                 tdms_reader, csv_reader, catman_reader, export, reader registry
  view/decimate.py    per-pixel min/max
  calc/               formula (safe formula language), timebase (common time base),
                      store (saving formulas), script (script runner and API), examples/
  ui/                 main_window (incl. the plot menu and Calc menu), plot_area, plot_tools
                      (dialogs), channel_panel, readout, open_dialog, formula_dialog,
                      script_panel, figure_window, theme,
                      brand (Mag-D View icon and Mag-D logo, built in as SVG)
  live/base.py        LiveSource hook (live streaming on hold)
  ui/sections.py      the DATA | CAD switch (CAD loads on first use)
  cad/                CAD section: formats (what opens), load3d (STEP/IGES/BREP via OpenCascade,
                      meshes via trimesh), kicad (boards, 3D board, board pictures), schematic,
                      gerber, draw2d (DXF/DWG), model (parts), ui/ (section, view3d, view2d, pcbview)
tests/                pytest, uses sample-data/
tools/                make_big.py, perf_check.py, make_catman_bin.py (writes a test .bin)
assets/               magd-view.ico (icon, 16 to 256 px), magd-view.svg/.png, Mag-D logo (SVG, PNG)
```

## Not built yet
- Live streaming (on hold).
- Read-from-disk mode for files bigger than half the PC's RAM (the dialog asks you to
  untick channels or narrow the time range instead).
- A TDMS copy of CSV files for faster repeat opens; saved workspaces.
- Markers can't be dragged yet; remove one and add it again to move it.
- Calculated channels on live streams; a built-in lowpass filter (use a script with SciPy).
- catman .bin: not yet checked on a real QuantumX recording, on catman versions other than
  format ID 5012, or on 32-bit float exports from catman itself (only our own test file).
  Packed 16-bit integer exports are skipped.
- The .exe has been built and started only on Linux here; `build_exe.bat` is untested on
  Windows until it runs on MadG. With the CAD libraries the .exe is much bigger than 0.5.1's.
- CAD: Altium, Eagle and other closed board formats need Gerbers or a KiCad import; DWG needs
  the ODA File Converter; KiCad 5 and older files need saving in KiCad 6 or newer; knock-out
  text and coloured text in KiCad files are drawn as plain text; images placed in a KiCad
  schematic are not drawn yet.

## Documentation
- [docs/CHANGELOG.md](docs/CHANGELOG.md): what changed in each version
- [docs/DESIGN.md](docs/DESIGN.md): how it works, file formats, memory sizing, known limits
- [docs/BUILD.md](docs/BUILD.md): testing, building the .exe and releasing
- [docs/ROADMAP.md](docs/ROADMAP.md): ideas not built yet
- [docs/screenshots](docs/screenshots): screenshots from 0.3.0 to 0.6.0 (formula dialog, script panel, looks, CAD section on open-source designs)

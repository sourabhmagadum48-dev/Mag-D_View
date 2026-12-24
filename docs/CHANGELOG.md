# Changelog

## 0.7.0 (Dec 24, 2026)
The Console look, designed, compared with two other directions and approved on Dec 24. Look only:
every 0.6.2 feature and fix is kept.
- Three looks, Light, Slate and Dark (Dark is the default). Medium is now Slate: a blue-grey frame
  around a dark plot area, in place of one flat mid-grey. Settings saved by 0.6 still pick the same look.
- Colour is kept for signals: the frame is quiet grey, teal marks only what is selected or active,
  orange-red is cursor C1, amber limits, green OK. No trace is red.
- Fonts bundled with the app (SIL Open Font License): Inter for words, JetBrains Mono for captions,
  numbers and switches. Tables and axes use equal-width figures, so columns of numbers line up.
- Toolbar: Lucide line icons (ISC licence) with tooltips in place of text buttons, grouped as file,
  zoom, cursors and tables, calculations, and view. Open is the one filled button. Data | CAD switch
  with icons. Light / Slate / Dark switch and Help at the right end, in both sections; the mouse hint
  sits beside them and hides itself when the window is narrow.
- New live readout strip above the plots: the time at C1 and the value at C1 of up to five shown
  channels (the first of each strip first) in large figures, plus the sample rate. It stays in plot only (F11).
- Channel list: a card for the open file (name, kind, rate, length, time range), a CHANNELS caption with
  a count, a search icon in the filter, round colour dots, a shorter hint.
- Cursor table: C1, C2, time between and samples between as chips above the table; rows with hairlines.
- Plots: each strip in a hairline frame with a small gap between strips; quieter grid; axis numbers in
  equal-width figures; the overview curve in grey with a teal window.
- CAD section: same colours, fonts and outlined buttons; icon buttons for fit, zoom, picture, reset and
  full screen; short labels (OPEN, FOLDER, CLOSE, CLOSE ALL, CLEAR) that no longer show cut off.
- build_exe.bat packs the fonts and icons (magd_view/ui/res) into the .exe.

## 0.6.2 (Dec 24, 2026)
Fixes from running 0.6.1 on MadG, and checks against 17 free KiCad part models (D-subs, headers, IDC,
Molex KK, terminal blocks, SOIC, LQFP, DIP, relay, crystal, capacitors, USB-C, RJ45, push button), the
Kokio case and OpenCascade samples. Approved on Dec 24.
- Fixed: the 3D view lagged and hung. Pointing at a part asked the graphics card to redraw the whole scene
  with shadows to find it; parts are now found by a ray against search trees built once per model
  (about 1 ms). The sharpen-when-still step switched to 4x supersampling and back on every move and left
  extra drawing passes behind, so the view got slower with use; it is gone (FXAA stays). The soft
  shading pass does a quarter of the work, and its radius now fits each model (it kept the first one's).
- Fixed: dark colours came out light (a slate #33404c case looked light grey). File colours are sRGB;
  the renderer took them as linear light. Colours now match the file.
- Fixed: gold pins and nickel shells looked like matte plastic when a connector or chip was opened on its
  own; metal finishes now apply to any component-sized part with several colours. The studio light map
  was too dim for metals to reflect; it is brighter.
- Finishes by part name: standoffs, screws, nuts and inserts are metal; parts named base, lid, cover,
  case, enclosure, housing, chassis, bracket or panel get a painted-metal sheen. STEP files hold no materials.
- ADD FILE with a KiCad board on a case that has its own simple PCB part: the board goes where that PCB
  is (turned to match), and the case's stand-in blocks named like the board's parts (J1, U26, C7 ...) are
  hidden. Tick them in the parts list to see them again.
- setup_windows.bat: when winget has no ODA package ("No package found"), setup opens ODA's own download
  page instead of saying Done.

## 0.6.1 (Dec 24, 2026)
Fixes from running 0.6.0 on a real PC, a more realistic 3D look, and layout changes, all approved on Dec 24.
- Fixed: DATA could not be clicked after going into CAD (entering CAD disabled the switch itself).
- Fixed: MEASURE in 3D never took a point, and clicking a part showed nothing (the camera control
  swallowed the mouse release). Points now snap to a corner within a few pixels; Esc clears;
  a third click starts again; the status bar shows distance and dX, dY, dZ.
- Fixed: a board, schematic, drawing or 3D model that finished loading in a tab you weren't
  looking at was framed at zero size (blank canvas or model off-screen). It now frames itself when shown.
- Fixed: See-through made the whole 3D view blank with the studio look on. Now the shadow and
  ambient-occlusion passes pause while anything is see-through. With nothing selected,
  See-through applies to the case (the biggest parts), so the board inside stays solid.
- Fixed: DWG said the ODA File Converter wasn't installed when it was (ODA installs into a folder
  with the version in its name). The newest installed version is found.
- 3D look: studio light now overhead for Z-up models (it came from the side), the light map is no
  longer drawn as the background (the grey bands), light seamless backdrop and floor, metal and
  gold finishes on small parts, a sharper picture once the view stops moving.
- Switching between Data and CAD asks first (Switch or Cancel, with a "Don't ask again" box).
  Opening a CAD file still switches straight away.
- Open files are listed down the left side (name, type and folder, with a scroll bar, CLOSE FILE,
  CLOSE ALL) in place of the tabs along the top.
- Theme switch (LIGHT | MEDIUM | DARK) at the top right in both sections; View > Theme and
  Ctrl+Shift+T still work.
- 3D: GO TO list of part groups (the file's own groups and kinds from part references, such as
  Connectors, Chips, Relays, Capacitors), double-click a part to zoom to it, FULL SCREEN (Esc comes back),
  ADD FILE to put a second 3D file or KiCad board in the same view (for example a board inside its
  case). Files that share an origin line up; if they don't overlap at all, the new one is centred.
- setup_windows.bat offers to start ODA's own installer for the free ODA File Converter (DWG).
  It is not bundled (ODA doesn't allow it), and you accept ODA's terms yourself.
  ODA allows non-members non-commercial use only.

## 0.6.0 (Dec 24, 2026)
The CAD section, from the design and 3D look approved on Dec 24. One app, two sections.
- DATA | CAD switch in the toolbar (Ctrl+1, Ctrl+2). CAD libraries load only when CAD is first
  opened; in CAD the Data menus and toolbar are put away and come back as they were.
- View only: nothing in CAD edits, converts, saves into or uploads a file.
- 3D: STEP, IGES, BREP (OpenCascade, with assembly names and colours), STL, OBJ, PLY, 3MF,
  glTF/GLB, OFF, VTK, VRML, COLLADA. Studio light, soft shadows, ambient occlusion, PBR
  materials. Parts tree, explode, lift, see-through, section plane, preset views, measure,
  picture, hover and click details. Fallbacks (grey, mm assumed) are stated in the notes.
- PCB: KiCad boards (2D realistic or per-layer, top/bottom, 3D board with part models and hover
  details incl. part numbers, schematic tab) and Gerber + drill sets (folder or zip).
- Schematic: KiCad schematics with hierarchy, hover fields, find part.
- 2D: DXF (ASCII and binary, layers, layouts), DWG through the ODA File Converter, PDF, SVG, images.
- Closed formats get a message naming the export to ask for.
- CAD follows the Light, Medium and Dark looks.
- Tested on 15 real open-source designs (KiCad demos, OLIMEX ESP32-PoE-ISO, Cowfish Kokio case,
  OpenCascade samples, Prusa, Khronos, 3MF Consortium, Stanford bunny, ezdxf, FreeCAD); the
  designs and results are kept outside the repo.

## 0.5.1 (Dec 24, 2026)
- Three looks: View > Theme > Light, Medium or Dark. Medium is a mid-grey graphite between the
  other two. Ctrl+Shift+T goes light, medium, dark and round again. The app remembers the look;
  dark stays the default.
- Every part follows the look: windows, dialogs, plots, the formula dialog, the script panel's
  code colours and script plot windows (they change at once when you switch).
- All theme colours are in one file, `magd_view/ui/palettes.py` (no Qt), for every part of the app.

## 0.5.0 (Dec 24, 2026)
Calculated channels, from the design approved on Dec 24.
- Calc menu and two toolbar buttons (ƒ+ Calc, Script).
- Formula channels: Calc > New calculated channel (Ctrl+N). `[Name]` or bare names, arithmetic,
  comparisons, abs sqrt exp log log10 sin cos tan atan2 min max clip where deriv integ smooth tare
  shift, constants pi e g0. Checked against an allow-list (Python's ast), never run as code.
  Check line as you type, preview, time base (fastest, slowest, a channel or a fixed rate) with
  interpolation over the overlap, choice of strip.
- Calculated group in the channel list (ƒ for formulas, py for scripts) with Edit formula,
  Duplicate, Recalculate and Delete; renaming updates the formulas that use it.
- Formulas saved with the file (in `<file>.magd.json`, markers and limits kept) and restored on
  open; calculation sets (`.magdcalc.json`) to export and import.
- Script panel (F8): Python editor, Run (F5) on a background thread, Stop, Output, scripts folder,
  three examples. Script API: ch, C1, C2, VIEW, np, align, add_channel, figure, print.
  Test data is read-only to scripts; a failed script adds nothing and its line is marked.
- Script plot windows with Copy picture, Export PNG and Export CSV.
- Trust prompt before a script opened from elsewhere runs (Run once, Trust this file, Cancel).
- Channel list name column a little wider.

## 0.4.7 (Dec 24, 2026)
From a colleague's feedback on 0.4.6.
- Fix: CSV files bigger than 32 MB failed to open with "telling position disabled by
  next() call" (seen on 1000 Hz test files). Progress now counts the characters read.
- Fix: the progress box could throw an error as a load finished.
- Fix: a strip of small values showed its axis as "g (x0.001)" with numbers up to 500;
  the axis now shows the file's own numbers.
- View > Theme > Dark or Light, Ctrl+Shift+T. Remembered for next time; dark is the default.
- Plot only: F11 (full screen, plots only), F2 (channel list over the plot), Esc or F11
  (back to the view as it was). Ctrl+B hides or shows the channel list.
- Overview: a dropdown picks the channel it shows; channel list right-click > Show in overview.

## 0.4.6 (Dec 15, 2026)
- Opens HBM catman binary (.bin) files through File > Open and drag-drop, with the same
  Open dialog as TDMS. Own reader, no HBK library.
- Sample rate from each channel's header; catman's time channels give the start time and
  are not listed. Text and date channels are skipped.
- Only the ticked channels and the chosen time range are read from disk.
- A .bin that isn't a catman file, or an unknown catman version, gets a clear message.
- New `sample-data/CATMAN-SAMPLE.bin` (our own signals) and `tools/make_catman_bin.py`.

## 0.4.5 (Dec 14, 2026)
- Negative (T minus) start times are kept when a file is opened through the Open dialog.
- Each strip's Y axis is labelled with its unit, or its units joined ("bar, K") when it mixes them.
- View > Show sample dots (also in the right-click View menu), off when the app starts.
- `build_exe.bat` names the build after the version: `dist\MagD-View-v0.4.5.exe`.

## 0.4.4
- Legend taken off the plot. Channel colours are changed in the channel list
  (click the colour, or right-click > Change colour…).
- Every channel is ticked when a file opens; View > Hide all channels and Show all channels.

## 0.4.2
- CSV files outside the standard layout still load: no units row, no header,
  or no time column (x axis counts samples).

## 0.4.1
- Standard test CSV: row 1 channel names, row 2 units, column 1 time in seconds
  (ms, us and min converted).

## 0.4.0
- Right-click plot menu: measure, C1/C2 placement, markers, limit lines with crossing
  counts, raw sample table, statistics, save and load markers and limits (`<file>.magd.json`).

## 0.3.0
- Graphite look (black and dark gray, white HUD lines), Mag-D logo and icon.

## 0.2.0
- Renamed from Mad G Viewer to Mag-D View.

## 0.1.0
- First Python build: TDMS and CSV reading, min/max pyramid, per-pixel decimation,
  background loading with Cancel, cursors, CSV and PNG export.

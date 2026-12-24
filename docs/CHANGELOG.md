# Changelog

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

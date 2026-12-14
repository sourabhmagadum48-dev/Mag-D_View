# Changelog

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

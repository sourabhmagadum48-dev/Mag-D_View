# Changelog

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

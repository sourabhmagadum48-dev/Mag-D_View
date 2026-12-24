# Roadmap

Ideas discussed, not started. Nothing here is committed to.

- LabVIEW raw .bin files (needs the channel count, data type and rate from the user).
- Fix blank cells in CSV files (columns shift today).
- CSV with mixed rates: read sparse columns without filling every row.
- Show the C1 to C2 time gap on the graph itself (today it is in the readout's top line).
- T-0 alignment and run overlay: line up several tests on the countdown clock.
- Event import from the LabVIEW sequence, shown as markers.
- Read-from-disk mode for files bigger than half the PC's RAM.
- TDMS copy of CSV files for faster repeat opens; saved workspaces.
- Draggable markers.
- Live streaming (on hold; hook in `magd_view/live/base.py`).
- CAD: images placed in KiCad schematics; knock-out text; Altium/Eagle board import;
  STEP AP242 PMI (dimensions shown in the model); bundling the ODA File Converter is not allowed,
  so DWG keeps needing it installed (setup_windows.bat offers to start ODA's installer).
- CAD: board inside its enclosure in one view; views named after part groups; double-click a part to zoom.
- CAD: put a board inside its enclosure when both are opened (align by mounting holes).

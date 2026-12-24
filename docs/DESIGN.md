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
  ui/                 main_window, plot_area, plot_tools, channel_panel, readout,
                      open_dialog, theme, brand
  live/base.py        LiveSource hook (live streaming on hold)
```

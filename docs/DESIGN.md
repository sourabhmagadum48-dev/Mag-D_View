# Mag-D View design notes

## Goal
Open long, many-channel test records (TDMS or CSV) and pan and zoom them as smoothly as a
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
- No read-from-disk mode yet for files bigger than half the PC's RAM.

## Code layout
```
magd_view/
  app.py              start-up, theme, Windows taskbar icon
  model/              Channel, min/max pyramid, marks (markers, limits, crossings, stats)
  io/                 tdms_reader, csv_reader, export, reader registry
  view/decimate.py    per-pixel min/max
  ui/                 main_window, plot_area, plot_tools, channel_panel, readout,
                      open_dialog, theme, brand
  live/base.py        LiveSource hook (live streaming on hold)
```

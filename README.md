# MuRAL Lab — water quality maps

*Multi-Robot Autonomy and Learning Lab.* Measured water quality across Indian rivers and lakes.

A static website (no server code, no build step) in the style of the Thoreau
Watermaps desktop viewer: settings sidebar (Interpolate, River, Experiment Site,
Water Quality Parameter, Experiment Date, Local/Global scale) beside a satellite
map coloured by value, with Prev/Next experiment,
Download Data, and an **Interpolate** switch that fits a Gaussian process in the
browser.

## Data — all measured

| Water body | Where | Kind | Source |
|---|---|---|---|
| N-Choe → Ghaggar | Mohali–Patiala, Punjab | 18 sampling sites, 20–21 May 2026, 22 parameters (sonde averages + lab) | your lab survey (pre-monsoon) |
| River Ganga | Varanasi, UP | boat survey, 31 Jan 2018, 2 runs, 1,795 readings | Thoreau / University of Chicago |
| Dal Lake | Srinagar, J&K | 12 stations, 31 months | CPCB NWMP via NWDP |
| Wular Lake | Bandipora, J&K | 8 stations, 24 months | CPCB NWMP via NWDP |
| Loktak Lake | Bishnupur, Manipur | 4 stations, 40 months | CPCB NWMP via NWDP |
| Upper Lake (Bhojtal) | Bhopal, MP | 4 stations, 36 months | CPCB NWMP via NWDP |
| River Sabarmati | Gandhinagar–Ahmedabad, Gujarat | 11 stations, 38 months | CPCB NWMP via NWDP |
| River Hindon | Saharanpur–Noida, UP | 13 stations, 28 months | CPCB NWMP via NWDP |

**Boat survey** (Thoreau): a probe on a boat logs every 10 s with GPS. The
consolidated CSV is used as given.

**Station records** (CPCB): the Central Pollution Control Board's National Water
Quality Monitoring Programme, published on the National Water Data Portal
(nwdp.nwic.gov.in) as *Surface Water Quality (Manual) – Physical / Chemical /
Biological Parameters – CPCB*. Monthly lab samples at fixed, geocoded stations,
2018–2021. `tools/build_cpcb_data.py` selects the stations, merges the three
parameter files per sample and writes `data/*.csv`. Values are as published
(including the odd likely typo); text values such as "BDL" are left blank.
The raw CSVs were read from a copy in
github.com/EmmanuelJobin/indian_water_quality_analysis
(`indian_water_quality_project/data/raw/nwdp_cpcb`).

```bash
python3 tools/build_cpcb_data.py /path/to/raw/nwdp_cpcb   # rebuild data/
python3 tools/embed_builtin.py                            # refresh the built-in copy
```

**Your survey** (N-Choe → Ghaggar): imported from the Summary sheet of
`Premonsoon_20-21_May2026_NChoe_to_Ghaggar.xlsx` with `tools/import_lab_xlsx.py`
("Average" columns kept, "SD" dropped, 0 read as not measured, so S1 is left out).
S4 Jagatpura drain, S8 Banur drain and S10 an unnamed stream are side drains.

```bash
python3 tools/import_lab_xlsx.py WORKBOOK.xlsx --id my-survey-2026-06 --name "N-Choe → Ghaggar" \
    --place "Mohali–Patiala" --state Punjab --type river --first
python3 tools/embed_builtin.py
```

The page's **Open files…** reads the same workbook layout in the browser (.xlsx),
so a new survey can be viewed without rebuilding the site.

## Keeping predictions off land

With **Clip to water** on (default), the visitor's browser fetches water areas
(`natural=water`, `waterway=riverbank`) and river lines (`waterway=river|canal|
stream|drain|ditch`) for the survey area from OpenStreetMap (Overpass API) and
predicts only inside them. River lines count as water within half their `width`
tag (defaults: river 40 m, canal 15 m, drain 10 m, stream 8 m) plus 8 m.

* Boat surveys and lakes: grid cells outside the water outline are dropped.
* River sites far apart (station records, your N-Choe survey): predictions are
  made along the river's own line between the sites, not as a filled area. If no
  river line is found, along straight lines between sites (side drains, i.e.
  sources with a single site, are left off that path).
* Offline, or OpenStreetMap unreachable: not clipped, and the panel says so.
  **Load water boundary (GeoJSON)** uses your own outline instead (polygons for
  water, lines for channels), e.g. digitised in QGIS.

## Shapefile export

**Shapefile (.zip)** in Interpolation settings downloads the current prediction:
grid cells as polygons (boat surveys, lakes) or line segments along the channel
(river sites), with fields `MEAN`, `STD` (1σ), `PARAM`, `UNIT`, `SURVEY`, in WGS 84
(EPSG:4326, `.prj` included). Checked to open in GDAL/QGIS. **Grid as CSV** gives
the same points as lat, lon, mean, std.

## How the page treats the two kinds

| | Boat survey | Station records |
|---|---|---|
| Experiment (Prev/Next) | one boat run (split where readings stop > 10 min) | one sampling month |
| Dots | small, along the track | large, one per station, named |
| Colour scale | 2nd–98th percentile of the run | 2nd–98th percentile of the whole record, so months compare |
| Chart | value along the track | value over time, one line per station + median |
| Interpolate | yes (river: along track, clipped to water) | ≥ 4 sites; lakes: clipped area; rivers: along the channel |

"Across water bodies" compares each water body's range and median for the chosen
parameter (log scale when values span > 30×).

## Deploy

`index.html` is self-contained: all survey data is built into it, so it is the
only file a host needs. Upload it to GitHub Pages, Netlify, or any web server, or
open it straight from disk. Satellite tiles need internet. The footer shows the
version (e.g. `version 2026-12-09b`) so you can confirm which copy is live.

## Adding data

Put the CSV in `data/`, list it in `data/experiments.json`, then run
`python3 tools/embed_builtin.py` to build it into `index.html`:

```json
{"id": "godavari-rajahmundry-2017-04-19", "name": "River Godavari", "place": "Rajahmundry",
 "state": "Andhra Pradesh", "type": "river", "kind": "survey", "date": "2017-04-19",
 "source": "measured", "provider": "Thoreau / University of Chicago",
 "file": "data/GDVR_RJMY_20170419_Consolidated.csv"}
```

Accepted files: Thoreau consolidated CSVs (`Date`, `Time`, `GPS Lat.`, `GPS Long.`,
sonde columns), station CSVs with `Experiment` and `Station` columns, or any CSV
with `time, lat, lon`. **Open files…** on the page views a CSV without uploading it.

## The Gaussian process

Squared-exponential kernel over distance in metres plus white noise, on
standardised values; up to 400 training points. Length-scale (from half the
median nearest-neighbour spacing upward, √2 steps) and noise are chosen by
maximising the log marginal likelihood. Prediction mean and ±1σ on a grid inside
a buffer around the track (rivers) or the convex hull of the points (lakes).
Matches scikit-learn's `GaussianProcessRegressor` with the same fixed
hyper-parameters to 8 significant figures.

Limits: isotropic kernel (ignores along-river vs across-river mixing); cells far
from readings show the model's prior; a lake with 4–12 stations gives only a sketch.

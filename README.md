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

## How the page treats the two kinds

| | Boat survey | Station records |
|---|---|---|
| Experiment (Prev/Next) | one boat run (split where readings stop > 10 min) | one sampling month |
| Dots | small, along the track | large, one per station, named |
| Colour scale | 2nd–98th percentile of the run | 2nd–98th percentile of the whole record, so months compare |
| Chart | value along the track | value over time, one line per station + median |
| Interpolate | yes (river: along track) | lakes with ≥ 4 stations only, marked as a rough sketch; not for rivers |

"Across water bodies" compares each water body's range and median for the chosen
parameter (log scale when values span > 30×).

## Deploy

Any static host: GitHub Pages (Settings → Pages → main / root), Netlify drop,
or `python3 -m http.server` in this folder. Opening `index.html` from disk can't
read `data/`; the page then uses a built-in copy and says so. Satellite tiles
need internet.

## Adding data

Drop a CSV in `data/` and list it in `data/experiments.json`:

```json
{"id": "godavari-rajahmundry-2017-04-19", "name": "River Godavari", "place": "Rajahmundry",
 "state": "Andhra Pradesh", "type": "river", "kind": "survey", "date": "2017-04-19",
 "source": "measured", "provider": "Thoreau / University of Chicago",
 "file": "data/GDVR_RJMY_20170419_Consolidated.csv"}
```

Accepted files: Thoreau consolidated CSVs (`Date`, `Time`, `GPS Lat.`, `GPS Long.`,
sonde columns), station CSVs with `Experiment` and `Station` columns, any CSV with
`time, lat, lon`, or the Pi's `wq_spool.jsonl`. **Open files…** on the page views
a file without uploading it.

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

"""Build data/ from MEASURED data only.

Sources
* River Ganga, Varanasi — Thoreau / UChicago boat survey, 31 Jan 2018
  (data/GNGA_VRNS_20180131_Consolidated.csv, kept as given).
* CPCB National Water Quality Monitoring Programme, published on the National
  Water Data Portal (NWDP, nwdp.nwic.gov.in) as "Surface Water Quality (Manual)
  – Physical / Chemical / Biological Parameters – CPCB". Monthly lab samples at
  fixed, geocoded stations. The raw state-wise CSVs are read from a copy in
  github.com/EmmanuelJobin/indian_water_quality_analysis
  (indian_water_quality_project/data/raw/nwdp_cpcb/{physical,chemical,biological}).

Nothing here is generated: rows are selected, merged across the three parameter
files (same station, same sampling time) and written out with tidy column names.
Values reported as text (e.g. "BDL") are left blank.

    python3 tools/build_cpcb_data.py /path/to/raw/nwdp_cpcb
"""
import glob, json, re, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data"
RAW = Path(sys.argv[1] if len(sys.argv) > 1 else "raw/nwdp_cpcb")

# CPCB column -> name used on the site ("Label[unit]", same style as the Thoreau file)
COLS = {
    "Temperature (ºC)": "Temp[C]",
    "Potential of Hydrogen (pH)": "pH",
    "Dissolved oxygen (mg/L)": "D.O.[ppm]",
    "Electric Conductivity (μS/cm)": "EC[muS per cm]",
    "Turbidity (NTU)": "Turb[NTU]",
    "Total Dissolved Solids (mg/L)": "TDS[mg/L]",
    "Biochemical Oxygen Demand (mg/L)": "BOD[mg/L]",
    "Chemical Oxygen Demand (mg/L)": "COD[mg/L]",
    "Fecal Coliform (MPN/100mL)": "Fecal coliform[MPN/100mL]",
    "Total Coliform (MPN/100mL)": "Total coliform[MPN/100mL]",
    "Amonia N (mgN/L)": "Ammonia-N[mgN/L]",
    "Nitrate N (mgN/L)": "Nitrate-N[mgN/L]",
    "Total Phosphorus (mgP/L)": "Total phosphorus[mgP/L]",
    "Chloride (mg/L)": "Chloride[mg/L]",
    "Total Hardness (mgCaCO3/L)": "Total hardness[mg CaCO3/L]",
}

# water body: station-name pattern, state pattern, metadata
BODIES = [
    dict(id="dal-lake-srinagar", name="Dal Lake", place="Srinagar", state="Jammu & Kashmir", type="lake",
         pat=r"^DAL LAKE", st=r"Jammu"),
    dict(id="wular-lake", name="Wular Lake", place="Bandipora", state="Jammu & Kashmir", type="lake",
         pat=r"WULAR", st=r"Jammu"),
    dict(id="loktak-lake", name="Loktak Lake", place="Bishnupur", state="Manipur", type="lake",
         pat=r"^LOKTAK LAKE", st=r"Manipur"),
    dict(id="upper-lake-bhopal", name="Upper Lake (Bhojtal)", place="Bhopal", state="Madhya Pradesh", type="lake",
         pat=r"^UPPER LAKE", st=r"Madhya"),
    dict(id="sabarmati-river", name="River Sabarmati", place="Gandhinagar–Ahmedabad", state="Gujarat", type="river",
         pat=r"SABARMATI", st=r"Gujarat"),
    dict(id="hindon-river", name="River Hindon", place="Saharanpur–Noida", state="Uttar Pradesh", type="river",
         pat=r"HINDON", st=r"Uttar"),
]


def num(s):
    s = pd.to_numeric(s, errors="coerce")
    return s.where(s.notna())


def main():
    frames = []
    for kind in ("physical", "chemical", "biological"):
        for f in glob.glob(str(RAW / kind / "*.csv")):
            frames.append(pd.read_csv(f, dtype=str, low_memory=False))
    if not frames:
        sys.exit(f"no CSVs under {RAW}")
    raw = pd.concat(frames, ignore_index=True)
    raw["Station"] = raw["Station"].str.strip().str.replace(r"\s+", " ", regex=True)
    OUT.mkdir(exist_ok=True)
    ids = {b["id"] for b in BODIES}
    for old in OUT.glob("*.csv"):
        if old.stem in ids:
            old.unlink()
    man_p = OUT / "experiments.json"
    others = [e for e in (json.loads(man_p.read_text())["experiments"] if man_p.exists() else [])
              if e["id"] not in ids and e["id"] != "ganga-varanasi-2018-01-31"]

    exps = [dict(id="ganga-varanasi-2018-01-31", name="River Ganga", place="Varanasi", state="Uttar Pradesh",
                 type="river", kind="survey", date="2018-01-31", file="data/GNGA_VRNS_20180131_Consolidated.csv",
                 source="measured", provider="Thoreau / University of Chicago",
                 note="Boat survey, one reading every 10 s with GPS (two runs).")]
    for b in BODIES:
        d = raw[raw.Station.str.upper().str.contains(b["pat"], regex=True, na=False)
                & raw.State.str.contains(b["st"], na=False)].copy()
        d["lat"] = num(d.Latitude); d["lon"] = num(d.Longitude)
        d["when"] = pd.to_datetime(d["Data Acquisition Time"], format="%d-%m-%Y %H:%M", errors="coerce")
        d = d.dropna(subset=["lat", "lon", "when"])
        keep = [c for c in COLS if c in d.columns]
        for c in keep:
            d[c] = num(d[c])
        # merge physical / chemical / biological rows of the same sample
        g = d.groupby(["Station", "lat", "lon", "when"], as_index=False)[keep].first()
        g = g.dropna(subset=keep, how="all")
        g["month"] = g.when.dt.to_period("M")
        n_st = g.Station.nunique()
        # an "experiment" is one sampling month in which most stations were sampled
        per = g.groupby("month").Station.nunique()
        good = per[per >= max(2, round(0.6 * n_st))].index
        g = g[g.month.isin(good)].sort_values(["when", "Station"])
        out = pd.DataFrame({
            "Experiment": g.month.dt.strftime("%b %Y"),
            "Station": g.Station,
            "Date": g.when.dt.strftime("%d/%m/%y"), "Time": g.when.dt.strftime("%H:%M:%S"),
            "GPS Lat.": g.lat.round(6), "GPS Long.": g.lon.round(6),
        })
        for c in keep:
            if g[c].notna().sum():
                out[COLS[c]] = g[c].values
        fn = f"{b['id']}.csv"
        out.to_csv(OUT / fn, index=False)
        months = sorted(g.month.unique())
        exps.append(dict(id=b["id"], name=b["name"], place=b["place"], state=b["state"], type=b["type"],
                         kind="stations", date=f"{months[0].strftime('%b %Y')} – {months[-1].strftime('%b %Y')}", file=f"data/{fn}",
                         source="measured", provider="CPCB NWMP via National Water Data Portal",
                         note=f"{n_st} fixed monitoring stations, monthly lab samples ({len(months)} months)."))
        print(f"{b['name']:22s} {n_st:2d} stations  {len(months):3d} months  {len(out):5d} samples  cols={len(out.columns)-6}")
    first = [e for e in others if e.get("first")]
    rest = [e for e in others if not e.get("first")]
    (OUT / "experiments.json").write_text(json.dumps({"experiments": first + exps + rest}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

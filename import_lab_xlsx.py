"""Import a lab survey workbook (Summary-sheet layout) into data/.

Layout read (as in Premonsoon_20-21_May2026_NChoe_to_Ghaggar.xlsx, sheet "Summary"):
  header row:     S.No | Source | Location Name | Coordinates | | Date | Temperature | | pH | | TDS (mg/L) | ...
  sub-header row:      |        |               | Latitude | Longitude | | Average | SD | Average | SD | ...
  one row per site; single-column lab results (TOC, TSS, coliforms...) have no sub-header.
"Average" columns are kept, "SD" columns dropped. A value of 0 means "not measured"
in this workbook and is written as blank; sites with nothing measured are dropped.

    python3 tools/import_lab_xlsx.py WORKBOOK.xlsx --id nchoe-ghaggar-2026-05 \
        --name "N-Choe → Ghaggar" --place "Mohali–Patiala" --state Punjab --type river
"""
import argparse, csv, json, re
from datetime import datetime
from pathlib import Path
import openpyxl

ROOT = Path(__file__).resolve().parent.parent


def clean_name(s):
    s = re.sub(r"\s+", " ", str(s)).strip()
    m = re.match(r"^(.*?)\s*\(([^)]*)\)\s*(.*)$", s)
    return f"{(m.group(1) + ' ' + m.group(3)).strip()}[{m.group(2).strip()}]" if m else s


def num(v):
    if isinstance(v, (int, float)):
        return float(v)
    m = re.search(r"-?\d+(\.\d+)?", str(v or ""))
    if not m:
        return None
    x = float(m.group(0))
    return -x if re.search(r"[SW]\s*$", str(v)) else x


def find_sheet(wb):
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        for h in range(min(len(rows) - 1, 15)):
            r0 = [str(v).strip() if v is not None else "" for v in rows[h]]
            r1 = [str(v).strip() if v is not None else "" for v in rows[h + 1]]
            def find(rx):
                for r in (r0, r1):
                    for j, v in enumerate(r):
                        if re.match(rx, v, re.I):
                            return j
                return -1
            la, lo = find(r"^(gps\s*)?lat(itude)?\.?$"), find(r"^(gps\s*)?(lon|long|longitude|lng)\.?$")
            if la >= 0 and lo >= 0:
                return ws.title, rows, h, r0, r1, la, lo
    raise SystemExit("no sheet with Latitude / Longitude columns")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx"); ap.add_argument("--id", required=True); ap.add_argument("--name", required=True)
    ap.add_argument("--place", default=""); ap.add_argument("--state", default=""); ap.add_argument("--type", default="river")
    ap.add_argument("--provider", default="Your lab"); ap.add_argument("--first", action="store_true",
                    help="list this survey first, so the page opens on it")
    a = ap.parse_args()
    wb = openpyxl.load_workbook(a.xlsx, data_only=True)
    sheet, rows, h, r0, r1, la, lo = find_sheet(wb)
    sub = any(re.match(r"^(average|mean|latitude)$", v, re.I) for v in r1)
    start = h + (2 if sub else 1)
    idx = lambda rx: next((j for j, v in enumerate(r0) if re.match(rx, v, re.I)), -1)
    idc, nmc, src, dc = idx(r"^(s\.?\s*no\.?|id|site\s*id|station\s*id)$"), idx(r"location\s*name|^site|^station|^name$"), idx(r"^source$"), idx(r"^date$")
    skip = {la, lo, idc, nmc, src, dc}
    cols, last = [], ""
    for j in range(max(len(r0), len(r1))):
        m = r0[j] if j < len(r0) else ""
        last = m or last
        s = (r1[j] if j < len(r1) else "") if sub else ""
        name = m or last
        if j in skip or not name or re.match(r"^(sd|std|std\.?dev|stdev)$", s, re.I):
            continue
        if sub and s and not re.match(r"^(average|mean)$", s, re.I):
            continue
        if re.match(r"^(coordinates|s\.?\s*no|location|source|date)", name, re.I):
            continue
        cols.append((j, clean_name(name)))
    out, dates = [], []
    for r in rows[start:]:
        lat, lon = num(r[la]), num(r[lo])
        if not lat or not lon:
            continue
        vals = {n: float(r[j]) for j, n in cols if isinstance(r[j], (int, float)) and r[j] != 0}
        if not vals:
            continue  # nothing measured at this site (all zeros)
        d = r[dc] if dc >= 0 else None
        if isinstance(d, datetime):
            dates.append(d)
        station = " · ".join(str(x).strip() for x in (r[idc] if idc >= 0 else None, r[nmc] if nmc >= 0 else None) if x and str(x).strip())
        out.append(dict(Station=station, Source=str(r[src]).strip() if src >= 0 and r[src] else "",
                        Date=d.strftime("%d/%m/%y") if isinstance(d, datetime) else "", Time="12:00:00" if isinstance(d, datetime) else "",
                        **{"GPS Lat.": lat, "GPS Long.": lon}, **vals))
    d0, d1 = (min(dates), max(dates)) if dates else (None, None)
    label = (f"{d0.day}–{d1.day} {d1:%b %Y}" if d0 and d0.date() != d1.date() and d0.month == d1.month
             else f"{d0:%d %b %Y}" if d0 else "Survey")
    names = [n for _, n in cols if any(n in o for o in out)]
    fields = ["Experiment", "Station", "Source", "Date", "Time", "GPS Lat.", "GPS Long."] + names
    data = ROOT / "data"; data.mkdir(exist_ok=True)
    fn = f"{a.id}.csv"
    with open(data / fn, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
        for o in out:
            w.writerow({"Experiment": label, **o})
    man_p = data / "experiments.json"
    man = json.loads(man_p.read_text()) if man_p.exists() else {"experiments": []}
    man["experiments"] = [e for e in man["experiments"] if e["id"] != a.id]
    entry = dict(id=a.id, name=a.name, place=a.place, state=a.state, type=a.type, kind="stations",
                 date=label, file=f"data/{fn}", source="measured", provider=a.provider,
                 note=f"{len(out)} sampling sites from sheet “{sheet}” of {Path(a.xlsx).name}; site averages and lab results. Zeros in the workbook are treated as not measured.")
    if a.first:
        entry["first"] = True
        man["experiments"].insert(0, entry)
    else:
        man["experiments"].append(entry)
    man_p.write_text(json.dumps(man, indent=2, ensure_ascii=False))
    print(f"{a.name}: {len(out)} sites, {len(names)} parameters, experiment '{label}' -> data/{fn}")


if __name__ == "__main__":
    main()

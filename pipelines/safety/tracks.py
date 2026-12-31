"""Tropical cyclones near Andhra Pradesh since 1975 from IBTrACS, North Indian basin.

    PYTHONPATH=. python pipelines/safety/tracks.py ibtracs.NI.list.v04r01.csv OUT.json CHECK.json
Wind: only the column NEWDELHI_WIND (India Meteorological Department, highest 3-minute mean, knots); empty there = null. The 1-minute winds of the
American centre (USA_WIND) are not mixed in, because they are higher for the same storm.
"""
import csv, datetime, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import shapely
from shapely.geometry import shape
from shapely.ops import transform
from pipelines.safety.common import ROOT, cut_track, km, kmh, storm_name, strength

URL = "https://www.ncei.noaa.gov/products/international-best-track-archive"
METHOD = {"en": "Cyclones and depressions since 1975 whose centre came within 150 km of the state; the line is drawn up to about 400 km around it. The position is that of the centre; wind and rain reach much farther. Wind: highest mean of 3 minutes, from the India Meteorological Department; missing for many early storms and for the newest ones. Tracks of the current year are provisional.",
          "te": "1975 నుంచి, కేంద్రం రాష్ట్రానికి 150 కి.మీ. లోపు వచ్చిన తుఫానులు, వాయుగుండాలు; గీతను రాష్ట్రం చుట్టూ సుమారు 400 కి.మీ. వరకు గీశాం. చూపిన చోటు తుఫాను కేంద్రం మాత్రమే; గాలి, వాన ఇంకా చాలా దూరం చేరతాయి. గాలి వేగం: 3 నిమిషాల సగటుల్లో అత్యధికం, భారత వాతావరణ శాఖ లెక్క; పాత తుఫానుల్లో చాలావాటికి, అన్నిటికంటే కొత్త వాటికి ఇది లేదు. ఈ ఏడాది తుఫానుల దారులు తాత్కాలికం, తర్వాత మారవచ్చు."}
SINCE, NEAR, KEEP = 1975, 150, 400
TOWNS = {"Visakhapatnam": (83.30, 17.70), "Kakinada": (82.24, 16.96), "Amalapuram": (82.00, 16.58), "Machilipatnam": (81.14, 16.18), "Bapatla": (80.47, 15.90), "Repalle": (80.83, 16.02), "Nellore": (79.99, 14.44), "Srikakulam": (83.90, 18.30)}


def main(src: str, out: str, check: str) -> None:
    g = json.loads((ROOT / "out/units/states.geojson").read_text("utf-8"))
    state = next(f for f in g["features"] if "s:28" in (f.get("id"), f["properties"].get("id")))
    land = transform(lambda x, y, z=None: (x * km(1, 0)[0], y * km(0, 1)[1]), shapely.make_valid(shape(state["geometry"]))); shapely.prepare(land)
    storms = defaultdict(list); newest = ""
    with open(src, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f); next(r)                     # the second line holds the units
        for row in r:
            if row["TRACK_TYPE"].strip().lower().startswith("spur") or row["TRACK_TYPE"].strip().lower().endswith("spur"): continue
            newest = max(newest, row["ISO_TIME"][:10])
            if int(row["SEASON"]) >= SINCE: storms[row["SID"]].append(row)
    rows, tell, cover = [], [], Counter()
    for sid, pts in storms.items():
        pts.sort(key=lambda p: p["ISO_TIME"])
        xy = [km(float(p["LON"]), float(p["LAT"])) for p in pts]
        line = shapely.LineString(xy) if len(xy) > 1 else shapely.Point(xy[0])
        d = line.distance(land)
        if d > NEAR: continue
        keep = cut_track(pts, [shapely.Point(q).distance(land) for q in xy], KEEP) or pts
        points = [[round(float(p["LON"]), 2), round(float(p["LAT"]), 2), p["ISO_TIME"][:10], kmh(p["NEWDELHI_WIND"])] for p in keep]
        year = int(pts[0]["ISO_TIME"][:4])
        kind, by = strength([p["NEWDELHI_WIND"] for p in keep], [p["USA_WIND"] for p in keep])
        top = max((q[3] or 0 for q in points), default=0)
        rows.append({"id": sid, "name": storm_name(pts[0]["NAME"]), "year": year, "start": pts[0]["ISO_TIME"][:10], "km": round(d), "kind": kind, "kind_by": by, "top_kmh": top or None, "points": points,
                     **({"provisional": True} if "PROV" in pts[0]["TRACK_TYPE"].upper() else {})})
        wd, us = ([kmh(p[c]) or 0 for p in keep] for c in ("NEWDELHI_WIND", "USA_WIND"))
        cover[f"{year // 5 * 5}: imd {'yes' if max(wd) else 'no'}, usa {'yes' if max(us) else 'no'}"] += 1
        tell.append({"id": sid, "name": pts[0]["NAME"], "start": pts[0]["ISO_TIME"][:10], "end": pts[-1]["ISO_TIME"][:10], "agency": pts[0]["WMO_AGENCY"], "nature": sorted({p["NATURE"] for p in pts}), "imd_max": max(wd), "usa_max": max(us),
                     "towns_km": {n: round(line.distance(shapely.Point(km(*c)))) for n, c in TOWNS.items()}})
    rows.sort(key=lambda s: (s["start"], s["id"]))
    Path(out).write_text(json.dumps({"as_of": newest, "source": "src:ibtracs", "url": URL, "method": METHOD, "storms": rows}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    Path(check).write_text(json.dumps({"run": datetime.date.today().isoformat(), "cover": sorted(cover.items()), "storms": tell}, indent=0), "utf-8")
    print(len(rows), "storms; newest line", newest)


if __name__ == "__main__":
    main(*sys.argv[1:4])

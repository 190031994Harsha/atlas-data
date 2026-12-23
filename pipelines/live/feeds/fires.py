"""Heat points seen by satellite in the last 24 hours, inside Andhra Pradesh only. NASA FIRMS, NOAA-20 and NOAA-21."""
from __future__ import annotations
import csv, datetime as dt, io
from ..common import AP_BOX, FeedError, feed, fetch, have_outline, in_andhra, iso, units

NAME = "fires"
EVERY = 55
HOSTS = ("firms.modaps.eosdis.nasa.gov", "firms2.modaps.eosdis.nasa.gov")
FILES = {"NOAA-20": "noaa-20-viirs-c2/csv/J1_VIIRS_C2_South_Asia_24h.csv", "NOAA-21": "noaa-21-viirs-c2/csv/J2_VIIRS_C2_South_Asia_24h.csv"}
SURE = {"high": 3, "nominal": 2, "low": 1, "h": 3, "n": 2, "l": 1}


def table(path: str) -> list[dict]:
    error = None
    for host in HOSTS:
        try:
            text = fetch(f"https://{host}/data/active_fire/{path}", limit=20_000_000, timeout=20, tries=1).decode("utf-8", "replace")
            if not text.startswith("latitude"):
                raise FeedError(f"{host}: not the expected table")
            return list(csv.DictReader(io.StringIO(text)))
        except FeedError as e:
            error = e
    raise error


def run(old: dict) -> dict:
    if not have_outline():
        raise FeedError("fires: outline of the state is not published yet")
    items, failed = [], []
    for satellite, path in FILES.items():
        try:
            rows = table(path)
        except FeedError as e:
            failed.append(str(e)); continue
        for r in rows:
            x, y = float(r["longitude"]), float(r["latitude"])
            if not (AP_BOX[0] <= x <= AP_BOX[2] and AP_BOX[1] <= y <= AP_BOX[3]):
                continue
            sure = SURE.get(r["confidence"].strip().lower(), 0)
            if sure < 2 or not in_andhra(x, y):
                continue
            unit = units().at(x, y)
            time = dt.datetime.strptime(f"{r['acq_date']} {int(r['acq_time']):04d}", "%Y-%m-%d %H%M").replace(tzinfo=dt.timezone.utc)
            items.append({"id": f"f:{satellite[-2:]}:{x:.4f},{y:.4f},{r['acq_time']}", "time": iso(time), "level": 1, "at": [round(x, 4), round(y, 4)],
                          "units": [unit] if unit else [], "frp": round(float(r["frp"]), 1), "sat": satellite, "sure": "high" if sure == 3 else "nominal", "night": r["daynight"] == "N"})
    if len(failed) == len(FILES):
        raise FeedError("; ".join(failed))
    items.sort(key=lambda i: i["time"], reverse=True)
    return feed(NAME, "src:firms", "NASA FIRMS, VIIRS on NOAA-20 and NOAA-21", items, 8, url="https://firms.modaps.eosdis.nasa.gov/map/",
                note="Heat points: burning fields and forest, but also factories and kilns. A point is a pixel of about 375 m.", **({"missing": failed} if failed else {}))

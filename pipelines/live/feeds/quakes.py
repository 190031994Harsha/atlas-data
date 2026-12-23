"""Earthquakes of the last 7 days in India and near Andhra Pradesh. United States Geological Survey."""
from __future__ import annotations
import datetime as dt
from ..common import FeedError, feed, fetch_json, inside_india, iso, km, now, units, where
from ..places import PLACES

NAME = "quakes"
EVERY = 0


def run(old: dict) -> dict:
    start = (now() - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
    data = fetch_json("https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&minlatitude=5&maxlatitude=38&minlongitude=66"
                      f"&maxlongitude=99&minmagnitude=2.5&orderby=time&limit=300&starttime={start}")
    if "features" not in data:
        raise FeedError("usgs: unexpected answer")
    items = []
    for f in data["features"]:
        x, y, *z = f["geometry"]["coordinates"]; p = f["properties"]
        if p.get("type") != "earthquake" or p.get("mag") is None:
            continue
        near = min(km(x, y, q[3], q[4]) for q in PLACES)
        if not (inside_india(x, y) or near < 400):
            continue
        mag = round(p["mag"], 1); en, te = where(x, y); unit = units().at(x, y)
        lvl = 3 if near < 150 and mag >= 5.5 else 2 if (near < 150 and mag >= 4.5) or mag >= 6 else 1
        items.append({"id": f"q:{f['id']}", "title": {"en": f"Earthquake, magnitude {mag}", "te": f"భూకంపం, తీవ్రత {mag}"}, "text": {"en": en, "te": te},
                      "time": iso(dt.datetime.fromtimestamp(p["time"] / 1000, dt.timezone.utc)), "level": lvl, "at": [round(x, 3), round(y, 3)],
                      "units": [unit] if unit else [], "mag": mag, "depth_km": round(z[0], 1) if z else None, "ap": near < 150,
                      "checked": p.get("status") == "reviewed", "url": p["url"]})
    # The place text of the source is left out on purpose: it can name regions differently from the Survey of India.
    return feed(NAME, "src:usgs-quakes", "United States Geological Survey", items, 6)

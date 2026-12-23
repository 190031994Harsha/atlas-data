"""River flow at hand-picked cells of the GloFAS model through Open-Meteo. A model, not a gauge."""
from __future__ import annotations
import datetime as dt, json
from pathlib import Path
from ..common import IST, FeedError, feed, fetch_json, iso, now, units

NAME = "rivers"
EVERY = 350  # the model has one value a day
POINTS = Path(__file__).resolve().parents[1] / "river_points.json"


def run(old: dict) -> dict:
    points = json.loads(POINTS.read_text("utf-8"))
    lat = ",".join(str(p["cell"][1]) for p in points); lon = ",".join(str(p["cell"][0]) for p in points)
    data = fetch_json(f"https://flood-api.open-meteo.com/v1/flood?latitude={lat}&longitude={lon}&daily=river_discharge,river_discharge_max&past_days=3&forecast_days=8")
    if not isinstance(data, list) or len(data) != len(points):
        raise FeedError("rivers: wrong number of places in the answer")
    today = now().astimezone(IST).date().isoformat(); items = []
    for p, d in zip(points, data):
        days = [{"date": t, "flow": v, "high": h} for t, v, h in zip(d["daily"]["time"], d["daily"]["river_discharge"], d["daily"]["river_discharge_max"])]
        this = next((x for x in days if x["date"] == today and x["flow"] is not None), None)
        if not this:
            continue
        top = max(x["flow"] for x in days if x["date"] >= today and x["flow"] is not None)
        lvl = 3 if top >= p["peak5"] else 2 if top >= p["peak2"] else 1
        unit = units().at(*p["at"])
        items.append({"id": f"r:{p['id']}", "title": {k: f"{p['river'][k]}, {p['place'][k]}" for k in ("en", "te")}, "time": today, "level": lvl, "at": p["at"],
                      "units": [unit] if unit else [], "river": p["river"], "flow": this["flow"], "days": days, "peak2": p["peak2"], "peak5": p["peak5"],
                      "url": "https://open-meteo.com/en/docs/flood-api"})
    if not items:
        raise FeedError("rivers: no values for today")
    return feed(NAME, "src:open-meteo", "River flow model: GloFAS (Copernicus) through Open-Meteo.com (CC BY 4.0)", items, 30,
                note="Model, not a gauge. It does not know how dams and barrages are opened or closed.", unit="m³/s")

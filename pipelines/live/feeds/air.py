"""Air quality. With the secret DATA_GOV_IN_KEY: CPCB stations through data.gov.in. Always: Open-Meteo (CAMS) values for our places, marked as model."""
from __future__ import annotations
import datetime as dt, json, os, re, urllib.parse
from ..common import FeedError, IST, feed, fetch, fetch_json, iso, unit_named, units
from ..places import PLACES

NAME = "air"
EVERY = 55
RESOURCE = "3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"  # "Real time Air Quality Index from various locations", data.gov.in
# CPCB, National Air Quality Index: breakpoints of the 24-hour mean, micrograms per cubic metre
PM25 = [(0, 30, 0, 50), (30, 60, 51, 100), (60, 90, 101, 200), (90, 120, 201, 300), (120, 250, 301, 400), (250, 380, 401, 500)]
PM10 = [(0, 50, 0, 50), (50, 100, 51, 100), (100, 250, 101, 200), (250, 350, 201, 300), (350, 430, 301, 400), (430, 510, 401, 500)]


def sub_index(value: float, table) -> int:
    for lo, hi, a, b in table:
        if value <= hi:
            return round(a + (b - a) * (value - lo) / (hi - lo))
    return 500


def level(index: int) -> int:
    return 3 if index > 300 else 2 if index > 200 else 1


def model() -> list:
    lat = ",".join(str(p[4]) for p in PLACES); lon = ",".join(str(p[3]) for p in PLACES)
    data = fetch_json(f"https://air-quality-api.open-meteo.com/v1/air-quality?latitude={lat}&longitude={lon}"
                      "&current=pm2_5,pm10,nitrogen_dioxide,ozone&hourly=pm2_5,pm10&past_hours=23&forecast_hours=1")
    if not isinstance(data, list) or len(data) != len(PLACES):
        raise FeedError("air: wrong number of places in the answer")
    out = []
    for (pid, en, te, x, y, district, _), d in zip(PLACES, data):
        c = d["current"]
        p25 = [v for v in d["hourly"]["pm2_5"] if v is not None]; p10 = [v for v in d["hourly"]["pm10"] if v is not None]
        if c["pm2_5"] is None or len(p25) < 16 or len(p10) < 16:
            continue
        m25, m10 = sum(p25) / len(p25), sum(p10) / len(p10)
        index = max(sub_index(m25, PM25), sub_index(m10, PM10)); unit = unit_named(district)
        out.append({"id": f"a:{pid}", "title": {"en": en, "te": te}, "time": iso(dt.datetime.fromisoformat(c["time"]).replace(tzinfo=dt.timezone.utc)),
                    "level": level(index), "at": [x, y], "units": [unit] if unit else [], "model": True, "index": index,
                    "pm2_5": c["pm2_5"], "pm10": c["pm10"], "no2": c["nitrogen_dioxide"], "o3": c["ozone"],
                    "pm2_5_24h": round(m25, 1), "pm10_24h": round(m10, 1), "url": "https://open-meteo.com/en/docs/air-quality-api"})
    return out


def stations(key: str) -> list:
    query = urllib.parse.urlencode({"api-key": key, "format": "json", "limit": 500, "filters[state]": "Andhra_Pradesh"})
    try:
        rows = json.loads(fetch(f"https://api.data.gov.in/resource/{RESOURCE}?{query}", timeout=30))["records"]
    except (KeyError, ValueError) as e:
        raise FeedError("api.data.gov.in: unexpected answer") from e
    found: dict[str, dict] = {}
    for r in rows:
        try:
            x, y = float(r["longitude"]), float(r["latitude"]); value = float(r.get("avg_value") or r.get("pollutant_avg"))
            time = dt.datetime.strptime(r["last_update"], "%d-%m-%Y %H:%M:%S").replace(tzinfo=IST)
        except (KeyError, TypeError, ValueError):
            continue  # "NA": this station did not measure this substance
        if dt.datetime.now(IST) - time > dt.timedelta(hours=6):
            continue
        name = re.sub(r"\s*-\s*[A-Z]+$", "", r["station"])
        s = found.setdefault(r["station"], {"id": "cpcb:" + re.sub(r"[^a-z0-9]+", "-", r["station"].lower()).strip("-"), "title": {"en": name},
                                            "time": iso(time), "at": [round(x, 4), round(y, 4)], "units": [u for u in [units().at(x, y)] if u], "model": False, "sub": {}})
        s["sub"][r["pollutant_id"].upper()] = round(value)
    out = []
    for s in found.values():
        # data.gov.in publishes sub-indices. CPCB asks for at least three substances, one of them PM2.5 or PM10.
        if len(s["sub"]) >= 3 and {"PM2.5", "PM10"} & set(s["sub"]):
            s["index"] = max(s["sub"].values()); s["level"] = level(s["index"]); s["url"] = "https://airquality.cpcb.gov.in/AQI_India/"
            out.append(s)
    return out


def run(old: dict) -> dict:
    items = model(); key = os.environ.get("DATA_GOV_IN_KEY", ""); measured = []; note = "no key for data.gov.in"
    if key:
        try:
            measured = stations(key); note = None
        except FeedError as e:
            note = str(e).replace(key, "***")
    if not items and not measured:
        raise FeedError("air: no values")
    credit = "Air model: Copernicus Atmosphere Monitoring Service through Open-Meteo.com (CC BY 4.0)"
    if measured: credit = "Stations: Central Pollution Control Board through data.gov.in (GODL-India). " + credit
    return feed(NAME, "src:cpcb" if measured else "src:open-meteo", credit, measured + items, 4, **({"note": note} if note else {}))

"""Weather now, next 48 hours and 5 days for 40 places. Open-Meteo forecast model (not a station reading)."""
from __future__ import annotations
import math
from ..common import FeedError, IST, feed, fetch_json, iso, unit_named
from ..places import PLACES
import datetime as dt

NAME = "weather"
EVERY = 30  # minutes between good fetches
CURRENT = "temperature_2m,apparent_temperature,relative_humidity_2m,precipitation,weather_code,cloud_cover,wind_speed_10m,wind_gusts_10m,wind_direction_10m,visibility,is_day"
HOURLY = "temperature_2m,precipitation,precipitation_probability,weather_code"
DAILY = "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,wind_gusts_10m_max"


def clamp(x: float) -> float:
    return round(max(0.0, min(1.0, x)), 2)


def effects(rain_now: float, rain_before: list[float], cloud, visibility, pm25, wind) -> dict:
    """Numbers from 0 to 1 for the deep-town view (order 04). Our own simple rules, explained in CONTRACT.md, Additions."""
    wetness = rain_now + sum(r * w for r, w in zip(rain_before, (0.6, 0.35, 0.15)))
    out = {"wet": clamp(1 - math.exp(-wetness)), "rain": clamp(rain_now * 4 / 10)}  # 15-minute sum to mm per hour; 10 mm/h = 1
    haze = [math.log(20_000 / max(visibility, 1000)) / math.log(20)] if visibility is not None else []
    if pm25 is not None:
        haze.append((pm25 - 30) / 220)
    if haze: out["haze"] = clamp(max(haze))
    if cloud is not None: out["cloud"] = clamp(cloud / 100)
    if wind is not None: out["wind"] = clamp(wind / 60)
    return out


def level(day: dict, now: dict) -> int:
    """1 to 3 by our own thresholds from the forecast; an official warning is only in the feed `alerts`."""
    rain, gust, hot = day.get("rain") or 0, max(day.get("gust") or 0, now.get("gust") or 0), day.get("max") or 0
    if rain >= 115.6 or gust >= 90 or hot >= 47: return 3
    if rain >= 64.5 or gust >= 62 or hot >= 45: return 2
    return 1


def run(old: dict) -> dict:
    lat = ",".join(str(p[4]) for p in PLACES); lon = ",".join(str(p[3]) for p in PLACES)
    data = fetch_json(f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current={CURRENT}&hourly={HOURLY}&daily={DAILY}"
                      "&past_hours=3&forecast_hours=48&forecast_days=5&timezone=Asia%2FKolkata")
    if not isinstance(data, list) or len(data) != len(PLACES):
        raise FeedError("weather: wrong number of places in the answer")
    air = {i["id"].removeprefix("a:"): i for i in (old.get("air") or {}).get("items", []) if i.get("model")}
    items = []
    for (pid, en, te, x, y, district, hq), d in zip(PLACES, data):
        c, h, day = d["current"], d["hourly"], d["daily"]
        time = dt.datetime.fromisoformat(c["time"]).replace(tzinfo=IST)
        now = {"t": c["temperature_2m"], "feels": c["apparent_temperature"], "humidity": c["relative_humidity_2m"], "rain": c["precipitation"],
               "code": c["weather_code"], "cloud": c["cloud_cover"], "wind": c["wind_speed_10m"], "gust": c["wind_gusts_10m"],
               "from": c["wind_direction_10m"], "sight": c.get("visibility"), "day": bool(c["is_day"])}
        if now["t"] is None:
            continue
        before = [r or 0 for r in h["precipitation"][:3]][::-1]
        days = [{"date": day["time"][n], "code": day["weather_code"][n], "max": day["temperature_2m_max"][n], "min": day["temperature_2m_min"][n],
                 "rain": day["precipitation_sum"][n], "chance": day["precipitation_probability_max"][n], "gust": day["wind_gusts_10m_max"][n]} for n in range(len(day["time"]))]
        unit = unit_named(district)
        items.append({"id": f"w:{pid}", "title": {"en": en, "te": te}, "time": iso(time), "level": level(days[0], now), "at": [x, y],
                      "units": [unit] if unit else [], "hq": hq, "now": now,
                      "hours": {"start": iso(dt.datetime.fromisoformat(h["time"][3]).replace(tzinfo=IST)), "t": h["temperature_2m"][3:],
                                "rain": h["precipitation"][3:], "chance": h["precipitation_probability"][3:], "code": h["weather_code"][3:]},
                      "days": days, "fx": effects(now["rain"] or 0, before, now["cloud"], now["sight"], (air.get(pid) or {}).get("pm2_5"), now["wind"]),
                      "url": "https://open-meteo.com/en/docs"})
    if len(items) < len(PLACES) // 2:
        raise FeedError("weather: too few places with values")
    return feed(NAME, "src:open-meteo", "Weather data by Open-Meteo.com (CC BY 4.0), forecast model", items, 3,
                units={"t": "°C", "rain": "mm", "wind": "km/h", "sight": "m", "humidity": "%", "cloud": "%", "chance": "%"})

"""Times of high and low water for the ten sea points, today and the two days after. Computed from the sea level of a model; no heights are published.

Rule for the turns: a parabola through three hourly values around every highest and lowest one gives the time. Then the pair of neighbours with the smallest
range is taken out as long as the two lie less than 3 hours apart or differ by less than 10 cm: hourly model values with wind and currents in them cannot
tell the time of such a small turn. High and low water always alternate afterwards."""
from __future__ import annotations
import datetime as dt
from ..common import FeedError, IST, feed, fetch_json, iso, now, unit_named
from .sea import POINTS

NAME = "tides"
EVERY = 350
NEAREST = dt.timedelta(hours=3)
SMALLEST = 0.10  # metres between a high and the next low water


def stretches(times: list[dt.datetime], level: list) -> list[list[tuple[dt.datetime, float]]]:
    """Unbroken runs of values: over a missing hour nothing is joined."""
    out: list[list] = [[]]
    for t, h in zip(times, level):
        if h is None: out.append([])
        else: out[-1].append((t, h))
    return [s for s in out if len(s) >= 3]


def turns(rows: list[tuple[dt.datetime, float]]) -> list[tuple[dt.datetime, str, float]]:
    found = []
    for (_, a), (t, b), (_, c) in zip(rows, rows[1:], rows[2:]):
        high, low = b >= a and b > c, b <= a and b < c
        if not (high or low):
            continue
        shift = (a - c) / (2 * (a - 2 * b + c))  # top of the parabola, in hours from the middle value
        found.append((t + dt.timedelta(hours=shift), "high" if high else "low", b - (a - c) * shift / 4))
    while True:
        bad = [(abs(p[2] - q[2]), n) for n, (p, q) in enumerate(zip(found, found[1:])) if q[0] - p[0] < NEAREST or abs(p[2] - q[2]) < SMALLEST]
        if not bad:
            return found if len(found) > 1 else []  # a single turn has no neighbour that shows its range
        n = min(bad)[1]; del found[n:n + 2]


def ten_minutes(t: dt.datetime) -> dt.datetime:
    return dt.datetime.fromtimestamp(round(t.timestamp() / 600) * 600, dt.timezone.utc)


def run(old: dict) -> dict:
    lat = ",".join(str(p[4]) for p in POINTS); lon = ",".join(str(p[3]) for p in POINTS)
    # One day more on both sides, so that turns near midnight are found as well.
    data = fetch_json(f"https://marine-api.open-meteo.com/v1/marine?latitude={lat}&longitude={lon}&hourly=sea_level_height_msl&past_days=1&forecast_days=4&timezone=GMT")
    if not isinstance(data, list) or len(data) != len(POINTS):
        raise FeedError("tides: wrong number of places in the answer")
    start = now().astimezone(IST).replace(hour=0, minute=0, second=0); end = start + dt.timedelta(days=3); items, missing = [], []
    for (pid, en, te, x, y, district), d in zip(POINTS, data):
        hourly = d.get("hourly") or {}
        times = [dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc) for t in hourly.get("time", [])]
        found = [t for s in stretches(times, hourly.get("sea_level_height_msl", [])) for t in turns(s)]
        row = [{"time": iso(t), "kind": kind} for t, kind in ((ten_minutes(t), kind) for t, kind, _ in found) if start <= t < end]
        if not row:
            missing.append(f"tides: no usable values {en}"); continue
        unit = unit_named(district)
        items.append({"id": f"tide:{pid}", "title": {"en": f"High and low water {en}", "te": f"{te}: ఆటుపోట్ల సమయాలు"}, "at": [x, y], "time": iso(now()), "level": 1,
                      "units": [unit] if unit else [], "turns": row, "url": "https://open-meteo.com/en/docs/marine-weather-api"})
    if not items:
        raise FeedError("tides: no values")
    return feed(NAME, "src:open-meteo", "Sea level model of Meteo-France: generated using E.U. Copernicus Marine Service Information (doi.org/10.48670/moi-00017), through Open-Meteo.com (CC BY 4.0)", items, 30,
                note="Times from a computer model with a grid of about 8 km, about. Its accuracy is limited near the coast. Not for navigation. Not right at river mouths, in creeks and in harbours.", **({"missing": missing} if missing else {}))

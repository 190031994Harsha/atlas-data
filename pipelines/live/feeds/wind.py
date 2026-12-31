"""Wind 10 m above ground on a coarse grid over the state and the sea beside it, 24 hours ahead. Forecast model, for the moving picture only."""
from __future__ import annotations
import datetime as dt, math
from ..common import FeedError, feed, fetch_json, iso

NAME = "wind"
EVERY = 170
GRID = {"west": 76, "south": 12, "step": 1, "nx": 12, "ny": 9}
HOURS, EACH = 25, 3  # hours asked for; every third one is kept
MAX_EMPTY = 0.05


def points() -> list[tuple[float, float]]:
    """(longitude, latitude), from the south-west corner eastwards, then row by row to the north."""
    g = GRID
    return [(g["west"] + c * g["step"], g["south"] + r * g["step"]) for r in range(g["ny"]) for c in range(g["nx"])]


def parts(speed: float, comes_from: float) -> tuple[float, float]:
    """Speed and the direction the wind comes from -> towards the east (u) and towards the north (v)."""
    a = math.radians(comes_from)
    return round(-speed * math.sin(a), 1) + 0.0, round(-speed * math.cos(a), 1) + 0.0  # + 0.0 turns -0.0 into 0.0


def run(old: dict) -> dict:
    want = points(); lat = ",".join(str(y) for _, y in want); lon = ",".join(str(x) for x, _ in want)
    data = fetch_json(f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=wind_speed_10m,wind_direction_10m"
                      f"&forecast_hours={HOURS}&wind_speed_unit=kmh&timezone=GMT&cell_selection=nearest")
    if not isinstance(data, list) or len(data) != len(want):
        raise FeedError("wind: wrong number of points in the answer")
    try:
        hours = data[0]["hourly"]["time"]; keep = range(0, HOURS, EACH)
        if len(hours) != HOURS or any(d["hourly"]["time"] != hours for d in data):
            raise FeedError("wind: the points have different or too few hours")
        for (x, y), d in zip(want, data):  # the answer names the model cell: it must be the one next to our point
            if abs(d["longitude"] - x) > 0.6 or abs(d["latitude"] - y) > 0.6:
                raise FeedError("wind: the points came back in another order")
        u, v, empty = [], [], 0
        for h in keep:
            row = []
            for d in data:
                speed, turn = d["hourly"]["wind_speed_10m"][h], d["hourly"]["wind_direction_10m"][h]
                if speed is None or turn is None:
                    empty += 1; row.append((None, None))
                else:
                    row.append(parts(speed, turn))
            u.append([p[0] for p in row]); v.append([p[1] for p in row])
        times = [dt.datetime.fromisoformat(hours[h]).replace(tzinfo=dt.timezone.utc) for h in keep]
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise FeedError("wind: unexpected answer") from e
    if empty > MAX_EMPTY * len(want) * len(times):
        raise FeedError(f"wind: {empty} of {len(want) * len(times)} values are missing")
    f = feed(NAME, "src:open-meteo", "Wind model: Open-Meteo.com (CC BY 4.0)", [], 7, grid=GRID, times=[iso(t) for t in times], u=u, v=v, unit="km/h",
             model="Open-Meteo, best forecast model for each point; wind 10 m above ground, grid of 1 degree. Not a measurement.")
    f["valid_until"] = min(f["valid_until"], iso(times[-1]))
    return f

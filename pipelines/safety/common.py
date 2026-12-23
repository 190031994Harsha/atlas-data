"""Small pure helpers of the safety part: flat kilometres near Andhra Pradesh, the regular expressions for shelters, the join of a cyclone track."""
from __future__ import annotations
import math, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KM_LAT = 110.65                                  # one degree of latitude at 16 degrees north
KM_LON = 111.32 * math.cos(math.radians(16.0))   # one degree of longitude there; at most 2 percent wrong inside the state
KNOT = 1.852

# "Cyclone Warning Centre" or "Cyclone Building" is not said to be a shelter, so it is not in the list.
SHELTER = re.compile(r"\b(?:cyclone|flood|tsunami|tufan|toofan|thufan)\b.{0,25}\bshelter\b|\bshelter\b.{0,15}\bcyclone\b|\bmpcs\b|(?:తుఫాన|తుపాన|తూఫాన|వరద).{0,20}(?:షెల్టర్|ఆశ్రయ|రక్షిత)", re.I)


def km(lon: float, lat: float) -> tuple[float, float]:
    return lon * KM_LON, lat * KM_LAT


def is_shelter(tags: dict) -> bool:
    """A cyclone or flood shelter only by a clear name or a clear tag; never a road, shop, stop or settlement beside one."""
    if any(k in tags for k in ("highway", "shop", "place", "railway", "public_transport", "waterway")) or tags.get("amenity") in ("bus_station", "place_of_worship"):
        return False
    if tags.get("shelter_type") in ("cyclone", "cyclone_shelter", "flood") or tags.get("emergency") in ("cyclone_shelter",):
        return True
    return any(SHELTER.search(v) for k, v in tags.items() if re.match(r"^(?:name|alt_name|official_name|description|building)(?::(?:en|te))?$", k))


def cut_track(points: list, dist: list[float], limit: float) -> list:
    """From the first to the last point nearer than `limit` km, with everything between, so that the line has no gap."""
    near = [i for i, d in enumerate(dist) if d <= limit]
    return points[near[0]:near[-1] + 1] if near else []


def storm_name(raw: str) -> str | None:
    n = raw.strip().split(":")[0]                 # a storm with two names in two seas keeps the one it had here
    return None if not n or n.upper() in ("NOT_NAMED", "UNNAMED", "NONAME") or re.search(r"\d", n) else n.replace("_", " ").title()


def kmh(knots: str) -> int | None:
    """Knots to km/h, rounded to 5: the bulletins give steps of 5 knots, more digits would pretend too much."""
    k = knots.strip()
    return int(5 * round(float(k) * KNOT / 5)) if k and float(k) > 0 else None


def strength(imd_knots: list[str], usa_knots: list[str]) -> tuple[str, str | None]:
    """"cyclone" from 34 knots (the limit of the India Meteorological Department), else "depression"; who measured it. Without any wind: "unknown"."""
    for who, column in (("imd", imd_knots), ("usa", usa_knots)):
        k = [float(x) for x in column if x.strip() and float(x) > 0]
        if k: return ("cyclone" if max(k) >= 34 else "depression"), who
    return "unknown", None

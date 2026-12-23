"""Shared parts of the live job: polite fetching, time, places, feed envelope."""
from __future__ import annotations
import datetime as dt, json, threading, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AGENT = "bharat-atlas-live/0.1"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
AP_BOX = (76.7, 12.5, 84.9, 19.3)  # west, south, east, north: rough box of the state, for first sorting only

_locks: dict[str, threading.Lock] = {}
_last: dict[str, float] = {}
_guard = threading.Lock()


class FeedError(Exception):
    """The feed cannot be trusted right now; the old file stays."""


def fetch(url: str, *, limit: int = 5_000_000, timeout: int = 25, tries: int = 2, pause: float = 1.0) -> bytes:
    """One request at a time per host, a pause between them, a time limit, a size limit, one retry."""
    host = urllib.parse.urlsplit(url).netloc
    with _guard:
        lock = _locks.setdefault(host, threading.Lock())
    error = "no try"
    with lock:
        for n in range(tries):
            wait = _last.get(host, 0) + pause * (1 + 3 * n) - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            try:
                request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "*/*"})
                with urllib.request.urlopen(request, timeout=timeout) as r:
                    body = r.read(limit + 1)
                if len(body) > limit:
                    raise FeedError(f"{host}: answer larger than {limit} bytes")
                return body
            except urllib.error.HTTPError as e:
                error = f"http {e.code}"
                if e.code in (400, 401, 403, 404, 410):
                    break
            except (OSError, TimeoutError) as e:
                error = f"{type(e).__name__}: {str(e)[:100]}"
            finally:
                _last[host] = time.monotonic()
    raise FeedError(f"{host}: {error}")


def fetch_json(url: str, **kw):
    try:
        return json.loads(fetch(url, **kw))
    except json.JSONDecodeError as e:
        raise FeedError(f"{urllib.parse.urlsplit(url).netloc}: answer is not JSON") from e


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def iso(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def feed(name: str, source: str, attribution: str, items: list, hours: float, **more) -> dict:
    t = now()
    return {"feed": name, "fetched_at": iso(t), "valid_until": iso(t + dt.timedelta(hours=hours)),
            "source": source, "attribution": attribution, "items": items, **more}


# ---------- where is a point ----------
def _in_ring(x: float, y: float, ring: list) -> bool:
    inside = False
    for (x1, y1, *_), (x2, y2, *_) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def in_geometry(x: float, y: float, g: dict) -> bool:
    polygons = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return any(_in_ring(x, y, p[0]) and not any(_in_ring(x, y, hole) for hole in p[1:]) for p in polygons)


class Units:
    """District outlines of the base builder (out/units/districts.geojson)."""

    def __init__(self) -> None:
        self.rows: list[tuple[str, dict, dict, tuple]] = []
        path = ROOT / "out/units/districts.geojson"
        if not path.exists():
            return
        for f in json.loads(path.read_text("utf-8"))["features"]:
            p = f["properties"]; g = f["geometry"]
            unit = str(p.get("id") or f.get("id") or "")
            polygons = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            xs = [c[0] for q in polygons for c in q[0]]; ys = [c[1] for q in polygons for c in q[0]]
            name = p.get("name") if isinstance(p.get("name"), dict) else {k: p[k] for k in ("en", "te") if p.get(k)}
            self.rows.append((unit, name, g, (min(xs), min(ys), max(xs), max(ys))))

    def at(self, x: float, y: float) -> str | None:
        for unit, _, g, (w, s, e, n) in self.rows:
            if w <= x <= e and s <= y <= n and in_geometry(x, y, g):
                return unit
        return None


_units: Units | None = None


def units() -> Units:
    global _units
    if _units is None:
        _units = Units()
    return _units

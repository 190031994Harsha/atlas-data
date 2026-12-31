"""Settlements that stand on the map and that the search did not know: python -m pipelines.base.map_names BASE.pmtiles UNITS.pmtiles   (needs pmtiles, mapbox-vector-tile, shapely)

The search index has the villages of the government directory and the places of interest. The map also names villages and hamlets of OpenStreetMap that
belong to such a village or are written differently. They go into files of their own, out/search/map/<two letters of the sound key>.json:

    {"v": [row, ...], "h": [row, ...]}      v = village or town on the map, h = hamlet
    row = [name, longitude * 1000, latitude * 1000, code of the mandal, number of the OpenStreetMap node in base 36, Telugu name if there is one]

A thousandth of a degree is 110 m. The id in the app is `om:<two letters><node in base 36>`, so that a link finds its file.
Run it after search_index.py, names/apply.py and towns/cities/build.py --join; the result depends on nothing else.
"""
import gzip, json, math, re, sys
from collections import defaultdict
from pathlib import Path
import mapbox_vector_tile as mvt, shapely
from pmtiles.reader import MmapSource, Reader
from pipelines.base.fold import fold
from pipelines.common.no_label import BORDER_NAME, CONTACT, HOME_NAME, NoLabel

SEARCH, ZOOM, LIMIT = Path(__file__).resolve().parents[2] / "out/search", 12, 970_000      # bytes: the whole site may grow by 1 MB for it
KINDS = {"city": "v", "town": "v", "suburb": "v", "village": "v", "hamlet": "h"}
SAME_KM = 3      # a name of the index that sounds the same within this distance is the same place
TELUGU, LATIN = re.compile("[\u0c00-\u0c7f]"), re.compile("[A-Za-z]{3}")
stem = lambda s: re.sub("[aeiou]+$", "", fold(s).replace(" ", ""))
rules = NoLabel()


def varint(d, i):
    v = s = 0
    while True:
        b = d[i]; i += 1; v |= (b & 127) << s; s += 7
        if b < 128: return v, i


def layer(reader, x, y, name):
    """Only this layer is decoded: the others are ten times as large."""
    d, i = reader.get(ZOOM, x, y), 0
    if not d: return None
    d = gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d
    while i < len(d):
        a = i; _, i = varint(d, i); n, i = varint(d, i); i += n
        if name.encode() in d[i - n:i - n + len(name) + 6]:
            got = mvt.decode(d[a:i])
            if name in got: return got[name]
    return None


def spots(base, units):
    """Every settlement of the map with the mandal in whose outline it lies; outside the outlines (another state, the sea) none."""
    n, seen = 2 ** ZOOM, set()
    h = units.header()
    column = lambda lon: int((lon / 1e7 + 180) / 360 * n)
    line = lambda lat: int((1 - math.asinh(math.tan(math.radians(lat / 1e7))) / math.pi) / 2 * n)
    for x in range(column(h["min_lon_e7"]), column(h["max_lon_e7"]) + 1):
        for y in range(line(h["max_lat_e7"]), line(h["min_lat_e7"]) + 1):
            area = layer(units, x, y, "mandal")
            places = area and layer(base, x, y, "places")
            if not places: continue
            shapes = [(shapely.make_valid(shapely.affinity.scale(shapely.geometry.shape(f["geometry"]), 1 / area["extent"], 1 / area["extent"], origin=(0, 0))), f["properties"]["id"]) for f in area["features"]]
            for f in places["features"]:
                p, node = f["properties"], (f.get("id") or 0) - (1 << 44)      # the tile maker writes node 5 as 2^44 + 5
                kind = KINDS.get(p.get("kind_detail"))
                if not kind or not 0 < node < 1 << 44 or node in seen or f["geometry"]["type"] != "Point": continue
                a, b = (c / places["extent"] for c in f["geometry"]["coordinates"])
                if not (0 <= a < 1 and 0 <= b < 1): continue
                mandal = next((i for s, i in shapes if s.covers(shapely.Point(a, b))), None)
                if not mandal: continue
                seen.add(node)
                yield kind, node, p, (x + a) / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1 - b) / n)))), mandal


def base36(n):
    s = ""
    while n: n, r = divmod(n, 36); s = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + s
    return s


def one_letter(a, b):
    """At most one letter changed, added or left out."""
    if abs(len(a) - len(b)) > 1: return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]: i += 1
    return a[i + 1:] == b[i + 1:] or a[i:] == b[i + 1:] or a[i + 1:] == b[i:]


def main():
    base, units = (Reader(MmapSource(open(f, "rb"))) for f in sys.argv[1:3])
    known = defaultdict(list)
    for f in [*(SEARCH / "id").glob("*.json"), SEARCH / "top.json"]:
        for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
            for name in [r[1], r[2], *(r[7].split("|") if len(r) > 7 else [])]:
                if len(x := stem(name)) > 1: known[round(r[3] * 20), round(r[4] * 20), x[:2]].append((x, r[3], r[4]))      # cells of 5 km
    files, count = defaultdict(lambda: {"v": [], "h": []}), {"v": 0, "h": 0, "known": 0, "not allowed": 0, "no Latin name": 0}
    for kind, node, p, lon, lat, mandal in spots(base, units):
        en = next((" ".join(p[k].split()) for k in ("name:en", "name") if LATIN.search(p.get(k) or "") and not TELUGU.search(p[k])), "")
        te = next((" ".join(p[k].split()) for k in ("name:te", "name") if TELUGU.search(p.get(k) or "")), "")
        if not en: count["no Latin name"] += 1; continue
        # No kind is passed on: a word that is forgiven for a settlement on the map is not forgiven here.
        if any(not rules.name_ok(x) or CONTACT.search(x) or BORDER_NAME.search(x) or HOME_NAME.search(x) for x in {en, te, *(p[k] for k in ("name", "name2", "name:en", "name:te") if p.get(k))} - {""}): count["not allowed"] += 1; continue
        near = lambda a, b: math.hypot((a - lon) * 111.3 * math.cos(math.radians(lat)), (b - lat) * 110.6) < SAME_KM
        cells = [(round(lon * 20) + i, round(lat * 20) + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        # One letter more or less in a longer name: the search finds the other spelling by itself.
        if any((x == n or len(x) > 5 and one_letter(x, n)) and near(a, b) for x in map(stem, filter(None, (en, te))) for c in cells for n, a, b in known.get((*c, x[:2]), ())): count["known"] += 1; continue
        row = [en, round(lon * 1000), round(lat * 1000), int(mandal[2:]), base36(node)] + ([te] if te else [])
        # Only under the first word of each name: a visitor types a name from its beginning, and every further word would cost 100 KB.
        keys = {next((w[:2] for w in fold(x).split() if len(w) >= 2), "") for x in (en, te) if x}
        count[kind] += 1
        for k in keys:
            if re.fullmatch("[a-z0-9]{2}", k): files[k][kind].append(row)
    out = SEARCH / "map"; out.mkdir(exist_ok=True)
    for old in out.glob("*.json"): old.unlink()
    size = 0
    for k, d in sorted(files.items()):
        text = json.dumps({x: sorted(rows) for x, rows in d.items() if rows}, ensure_ascii=False, separators=(",", ":")); size += len(text.encode())
        (out / f"{k}.json").write_text(text, encoding="utf-8")
    print(count, "| files", len(files), "| bytes", size, "| largest", sorted(((f.stat().st_size, f.stem) for f in out.glob("*.json")), reverse=True)[:4])
    if size > LIMIT: sys.exit(f"more than {LIMIT} bytes")


if __name__ == "__main__": main()

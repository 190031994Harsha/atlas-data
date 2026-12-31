"""Light at night from orbit, by district and mandal, one value a year.

python -m pipelines.space.lights fetch WORK          reads small windows of the monthly pictures (about 100 files, 5 minutes)
python -m pipelines.space.lights build WORK UNITS    writes out/stats/extra/night_lights.json; UNITS = units.pmtiles of the release `tiles`
Needs: numpy scipy rasterio shapely pmtiles mapbox-vector-tile

ONE INSTRUMENT ONLY: VIIRS day/night band on the satellite Suomi NPP. The same open bucket also holds DMSP (folders F10 to F18: other sensor, other
scale, it saturates in towns) and VIIRS on NOAA-20 (`j01`, reads 4 to 10 % lower over Andhra Pradesh). Neither is mixed in.
The monthly means of the Earth Observation Group already leave out clouds, moonlight, lightning and stray light; `n_cf` counts the clear looks.

Rule, the same for every year:
 1. December of the year before, January, February, April (dry season). March is left out because March 2014 does not exist in the bucket.
 2. A cell counts in a month only with 3 clear looks or more, and in a year only with 3 good months of the 4.
 3. The glow of the air itself is taken off: the median of always-dark ground nearby (the darkest tenth of the land in each 1-degree block, the same
    cells in every year).
 4. Median of the months, so that one fire or one hazy month does not count. Below 0.5 the cell is dark (0).
 5. Mean over all cells of the district or mandal, dark ones included. Less than 95 % of the cells good: no value.
2012 is left out: no December 2011, and February 2012 is too bright everywhere, also over forest without lights.
"""
import json, os, re, sys, time, urllib.request
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out/stats/extra/night_lights.json"
BUCKET = "https://globalnightlight.s3.amazonaws.com"
BOX = (76.6, 12.4, 85.0, 19.3)
YEARS = list(range(2013, 2026))
MONTHS = ((-1, 12), (0, 1), (0, 2), (0, 4))   # (year offset, month)
LOOKS, GOOD_MONTHS, LIT, COVER, BLOCK = 3, 3, 0.5, 0.95, 240
SOURCE = "src:viirs-npp-monthly"


def wanted(years=YEARS, months=MONTHS):
    return sorted({f"{y + o}{m:02d}" for y in years for o, m in months})


def pick(keys, month):
    """The two files (light, clear looks) of one month: Suomi NPP, without months corrected for stray light."""
    hit = [k for k in keys if re.search(rf"/npp_{month}_[a-z0-9]+/DNB_npp_.*-slexcl_", k)]
    return {n: next((k for k in hit if k.endswith(e)), None) for n, e in (("rad", ".avg_rade9.tif"), ("cf", ".n_cf.tif"))}


def fetch(work):
    import rasterio
    from rasterio.windows import from_bounds
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="60", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="2")
    xml = urllib.request.urlopen(f"{BUCKET}/?list-type=2&prefix=composites/", timeout=60).read().decode()
    keys = re.findall(r"<Key>([^<]*)</Key>", xml)
    (work / "win").mkdir(parents=True, exist_ok=True)
    for month in wanted():
        for name, key in pick(keys, month).items():
            to = work / f"win/npp_{month}_{name}.npy"
            if to.exists():
                continue
            if not key:
                print("not in the bucket:", month, name)
                continue
            with rasterio.open(f"/vsicurl/{BUCKET}/{key}") as d:
                w = from_bounds(*BOX, d.transform).round_offsets().round_lengths()
                np.save(to, d.read(1, window=w))
                (work / "win/grid.json").write_text(json.dumps(list(d.window_transform(w))[:6]))
            time.sleep(0.5)


def outlines(pmtiles):
    """Mandal outlines from units.pmtiles, zoom 10 (about 10 m), and the ids that share one outline."""
    import gzip, math
    import mapbox_vector_tile as mvt
    import shapely
    from pmtiles.reader import MmapSource, Reader
    from shapely.geometry import shape
    z, n = 10, 1 << 10
    tx = lambda lon: int((lon + 180) / 360 * n)  # noqa: E731
    ty = lambda lat: int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)  # noqa: E731
    parts, shared = {}, set()
    with open(pmtiles, "rb") as f:
        r = Reader(MmapSource(f))
        for x in range(tx(BOX[0]), tx(BOX[2]) + 1):
            for y in range(ty(BOX[3]), ty(BOX[1]) + 1):
                b = r.get(z, x, y)
                if not b:
                    continue
                layer = mvt.decode(gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b, default_options={"y_coord_down": True}).get("mandal")
                if not layer:
                    continue
                e = layer["extent"]

                def ll(c, x=x, y=y, e=e):
                    return np.c_[(x + c[:, 0] / e) / n * 360 - 180, np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (y + c[:, 1] / e) / n))))]
                for q in layer["features"]:
                    p = q["properties"]
                    g = shapely.make_valid(shape(q["geometry"])).intersection(shapely.box(0, 0, e, e))
                    parts.setdefault(p["id"], []).append(shapely.transform(g, ll))
                    if p.get("with"):
                        shared |= {p["id"], *p["with"].split(",")}
    return {k: shapely.union_all(v) for k, v in parts.items()}, shared


def index_of(shapes, grid, size):
    from affine import Affine
    from rasterio.features import rasterize
    ids = list(shapes)
    return ids, rasterize([(shapes[k], i + 1) for i, k in enumerate(ids)], size, transform=Affine(*grid), dtype="int32")


def dark_cells(mean, land, block=BLOCK, least=3000):
    """The darkest tenth of the land in each block (240 cells = 1 degree), as (row, column of the block, mask)."""
    out = []
    for r in range(0, mean.shape[0], block):
        for c in range(0, mean.shape[1], block):
            m = np.zeros_like(land)
            m[r:r + block, c:c + block] = land[r:r + block, c:c + block]
            if m.sum() > least:
                out.append((r + block / 2, c + block / 2, m & (mean <= np.quantile(mean[m], 0.1))))
    return out


def glow(a, dark, step=8, soft=120):
    """Glow of air and ground without lamps: medians of the dark cells, blended by distance."""
    v = np.array([np.median(a[m]) for _, _, m in dark])
    r, c = (np.arange(0, s + step, step) for s in a.shape)
    w = np.stack([1 / ((r[:, None] - y) ** 2 + (c[None] - x) ** 2 + soft ** 2) for y, x, _ in dark])
    g = np.tensordot(v, w, 1) / w.sum(0)
    return np.repeat(np.repeat(g, step, 0), step, 1)[:a.shape[0], :a.shape[1]]


def year_picture(months, dark, lit=LIT):
    """months: list of (light, clear looks). NaN where there are too few good months."""
    s = np.stack([np.where(c >= LOOKS, a - glow(a, dark), np.nan) for a, c in months])
    good = np.isfinite(s).sum(0)
    s[:, good == 0] = 0
    v = np.nanmedian(s, 0)
    return np.where(good < GOOD_MONTHS, np.nan, np.where(v < lit, 0, v))


def mean_by(v, ix, k):
    on = ix > 0
    n = np.bincount(ix[on], minlength=k + 1)[1:]
    ok = on & np.isfinite(v)
    m = np.bincount(ix[ok], minlength=k + 1)[1:]
    s = np.bincount(ix[ok], v[ok], k + 1)[1:]
    return [round(float(a / b), 3 if a / b < 0.1 else 2) if t and b / t >= COVER else None for a, b, t in zip(s, m, n)]


def load(work, month):
    p = [work / f"win/npp_{month}_{n}.npy" for n in ("rad", "cf")]
    return tuple(np.load(q) for q in p) if all(q.exists() for q in p) else None


TEXT = {
    "label": {"en": "Light at night, seen from orbit", "te": "ఉపగ్రహం నుంచి కనిపించే రాత్రి వెలుతురు"},
    "period": {"en": "Dry season December 2024 to April 2025", "te": "వానలు లేని కాలం, డిసెంబర్ 2024 నుంచి ఏప్రిల్ 2025 వరకు"},
    "note": {"en": "Average brightness of the whole area, dark fields and forest included. Lamps of streets, homes, factories and ports count, and so do gas flames. "
                   "More light does not mean more income. The sensor hardly sees the blue part of white LED light. Differences under about 15 % between two years mean little.",
             # the 15 % is measured: two halves of one season differ by 5 to 17 % in the middle district
             "te": "చీకటిగా ఉండే పొలాలు, అడవులతో సహా మొత్తం ప్రాంతపు సగటు వెలుతురు. వీధి దీపాలు, ఇళ్లు, ఫ్యాక్టరీలు, పోర్టులు, గ్యాస్ మంటలు అన్నీ ఇందులో ఉంటాయి. ఎక్కువ వెలుతురు అంటే ఎక్కువ ఆదాయం అని కాదు. తెల్లని ఎల్‌ఈడీ దీపాల వెలుగులోని నీలి భాగం ఉపగ్రహానికి దాదాపు కనిపించదు. రెండు సంవత్సరాల మధ్య తేడా సుమారు 15% లోపు ఉంటే దానికి పెద్దగా అర్థం లేదు."},
}
METHOD = ("A satellite measures on clear, moonless nights how bright the ground is; we take the middle value of four dry-season months, take off the faint glow of the sky, and average over the whole area. "
          "One instrument for all years: VIIRS on Suomi NPP.")


def build(work, pmtiles):
    from shapely.geometry import shape
    grid = json.loads((work / "win/grid.json").read_text())
    data = {m: load(work, m) for m in wanted()}
    size = next(v for v in data.values() if v)[0].shape
    dshape = {f["properties"]["id"]: shape(f["geometry"]) for f in json.loads((ROOT / "out/units/districts.geojson").read_text())["features"]}
    mshape, shared = outlines(pmtiles)
    did, di = index_of(dshape, grid, size)
    mid, mi = index_of(mshape, grid, size)
    dark = dark_cells(np.mean([v[0] for v in data.values() if v], 0), di > 0)
    rows = {"district": {}, "mandal": {}}
    for y in YEARS:
        have = [data[f"{y + o}{m:02d}"] for o, m in MONTHS]
        if any(h is None for h in have):
            print(y, "left out: a month is missing")
            continue
        v = year_picture(have, dark)
        rows["district"][y] = dict(zip(did, mean_by(v, di, len(did))))
        rows["mandal"][y] = {k: x for k, x in zip(mid, mean_by(v, mi, len(mid))) if k not in shared}
        print(y, "whole state", mean_by(v, (di > 0).astype("int32"), 1)[0], "| cells without value %.4f" % np.isnan(v[di > 0]).mean(), flush=True)
    last = max(rows["district"])
    out = {"metrics": [{"key": "night_lights", "label": TEXT["label"], "unit": "nW/cm2/sr", "group": "services", "levels": ["district", "mandal"],
                        "as_of": f"{last}-04", "source": SOURCE, "better": "none", "format": "0.00", "kind": "estimated", "period": TEXT["period"], "note": TEXT["note"], "method": METHOD}],
           "matrix": {}, "note": TEXT["note"], "years": {}}
    for level in rows:
        units = json.loads((ROOT / f"out/stats/matrix/{level}.json").read_text())["units"]
        out["matrix"][level] = {"units": units, "values": [[rows[level][last].get(u)] for u in units]}
        if level == "mandal":   # two halves of the same season disagree on the direction since 2013 for 8 to 15 % of the mandals: no yearly series
            continue
        ys = sorted(rows[level])
        have = [u for u in units if u in rows[level][last]]
        out["years"][level] = {"years": ys, "units": have, "values": [[rows[level][y][u] for y in ys] for u in have], "source": SOURCE, "kind": "estimated", "method": METHOD}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    fetch(Path(sys.argv[2])) if sys.argv[1] == "fetch" else build(Path(sys.argv[2]), sys.argv[3])

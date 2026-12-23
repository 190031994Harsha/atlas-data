"""Tree points from canopy height v2 (Meta/WRI, about 1.2 m pixels): one point per crown with its height.

python pipelines/towns/trees.py AREAS.geojson OUT.geojsonl [--parts FOLDER] [--pbf RAW.osm.pbf] [--only id,id] [--first N]
Crown tops = highest pixel of its surroundings (radius grows with the height) in a slightly smoothed picture, at least 3 m high,
not on a building. Trees in areas of the no-label filter are left out; those areas exist only in memory.
"""
from __future__ import annotations
import argparse, json, math, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, rasterio, shapely
from rasterio.features import rasterize
from rasterio.windows import from_bounds
from scipy import ndimage as nd
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
WEB = "https://dataforgood-fb-data.s3.amazonaws.com/forests/v2/global/dinov3_global_chm_v2_ml3/chm/"
R = 6378137.0
ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY=4, GDAL_HTTP_RETRY_DELAY=2, GDAL_HTTP_TIMEOUT=60,
           CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif")


def merc(lon, lat): return R * np.radians(lon), R * np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))
def lonlat(x, y): return np.degrees(x / R), np.degrees(2 * np.arctan(np.exp(y / R)) - np.pi / 2)


def quadkeys(w, s, e, n, z=10):
    f = lambda lon, lat: (int((lon + 180) / 360 * 2**z), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2**z))
    (x0, y1), (x1, y0) = f(w, s), f(e, n)
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            yield "".join(str(((x >> i) & 1) + 2 * ((y >> i) & 1)) for i in range(z - 1, -1, -1))


def tops(a: np.ndarray, px: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """rows, cols, heights of crown tops. px = pixel size on the ground in metres."""
    a = np.where((a > 0) & (a < 60), a, 0).astype("f4"); s = nd.gaussian_filter(a, 0.9 / px)
    s += np.random.default_rng(1).random(s.shape, dtype="f4") * 1e-3      # flat tops: exactly one winner
    out = np.zeros(a.shape, bool)
    for lo, hi, rad in ((3, 6, 2.0), (6, 10, 2.8), (10, 16, 3.8), (16, 60, 5.0)):
        k = max(1, round(rad / px)); yy, xx = np.ogrid[-k:k + 1, -k:k + 1]; disc = xx * xx + yy * yy <= k * k + .5
        band = (s >= lo) & (s < hi)
        if band.any(): out |= band & (nd.maximum_filter(s, footprint=disc) == s)
    r, c = np.nonzero(out); return r, c, nd.maximum_filter(a, 3)[r, c]


def town(job):
    tid, wkb, blds, cuts = job; area = shapely.from_wkb(wkb); w, s, e, n = area.bounds; got = []; t0 = time.time()
    with rasterio.Env(**ENV):
        for q in quadkeys(w, s, e, n):
            for k in range(4):
                try: src = rasterio.open(WEB + q + ".tif"); break
                except rasterio.errors.RasterioIOError as err:
                    if "404" in str(err) or "does not exist" in str(err): src = None; break
                    if k == 3: raise
                    time.sleep(3 * (k + 1))
            if src is None: continue
            with src:
                x0, y0 = merc(w, s); x1, y1 = merc(e, n); b = src.bounds
                win = [max(x0, b.left), max(y0, b.bottom), min(x1, b.right), min(y1, b.top)]
                if win[0] >= win[2] or win[1] >= win[3]: continue
                win = from_bounds(*win, src.transform).round_offsets().round_lengths(); tr = src.window_transform(win)
                a = src.read(1, window=win); px = src.res[0] * math.cos(math.radians((s + n) / 2))
                r, c, h = tops(a, px)
                lon, lat = lonlat(tr.c + (c + .5) * tr.a, tr.f + (r + .5) * tr.e)
                got.append((lon, lat, h))
    if not got: return tid, np.zeros((0, 3)), 0
    lon, lat, h = (np.concatenate(v) for v in zip(*got)); pts = shapely.points(lon, lat); ok = shapely.contains_xy(area, lon, lat)
    for block in (blds, cuts):
        if block is not None and len(block): ok[np.unique(shapely.STRtree(pts).query(shapely.from_wkb(block), predicate="intersects")[1])] = False
    return tid, np.c_[lon, lat, h][ok], round(time.time() - t0)


def main():
    p = argparse.ArgumentParser(); p.add_argument("areas"); p.add_argument("out"); p.add_argument("--parts"); p.add_argument("--pbf")
    p.add_argument("--only"); p.add_argument("--first", type=int); o = p.parse_args()
    F = json.loads(Path(o.areas).read_text("utf-8"))["features"]
    if o.only: F = [f for f in F if f["properties"]["id"] in o.only.split(",")]
    if o.first: F = F[:o.first]
    areas = [shapely.make_valid(shapely.geometry.shape(f["geometry"])) for f in F]; B = [None] * len(F); C = [None] * len(F)
    if o.parts:
        import pyarrow.parquet as pq
        tree = shapely.STRtree(areas); hold = [[] for _ in F]
        for f in sorted(Path(o.parts).glob("*.parquet")):
            if ".years." in f.name: continue
            t = pq.read_table(f, columns=["x", "y", "wkb"]); i, j = tree.query(shapely.points(t["x"].to_numpy(), t["y"].to_numpy()), predicate="intersects")
            for k in np.unique(j): hold[k].append(np.array(t["wkb"].take(i[j == k]).to_pylist(), object))
        B = [np.concatenate(h) if h else None for h in hold]
    if o.pbf:
        from pipelines.common.osm_filter import cut_areas
        cut = cut_areas(o.pbf); C = [shapely.to_wkb(np.array([g for g in cut.polygons if g.intersects(a)], object)) for a in areas]
    jobs = [(f["properties"]["id"], shapely.to_wkb(a), b, c) for f, a, b, c in zip(F, areas, B, C)]; total = 0; per = {}
    with ProcessPoolExecutor(4) as ex, open(o.out, "w") as f:
        for tid, v, sec in ex.map(town, jobs):
            total += len(v); per[tid] = len(v); print(tid, len(v), "trees", sec, "s", flush=True)
            f.writelines(f'{{"type":"Feature","properties":{{"h":{round(h) * 10}}},"geometry":{{"type":"Point","coordinates":[{x:.6f},{y:.6f}]}}}}\n' for x, y, h in v)
    print("total", total); Path(o.out).with_suffix(".counts.json").write_text(json.dumps(per))


if __name__ == "__main__":
    main()

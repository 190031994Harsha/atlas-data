"""Step 2: own look at Sentinel-2 -> greenness, water and brightness per 120 m cell.

    python -m pipelines.space.change_index scenes SCENES.pickle        which clear pictures to use (own list per square and season)
    python -m pipelines.space.change_index block SCENES.pickle OUT     one small .npz per block, starts where it stopped

Seasons: January to March of 2018, 2019, 2025 and 2026, and the weeks after the monsoon (October, November) of 2025.
`top` = greenest state seen in any clear picture of the season (NDVI), `mid` = middle NDVI, `wet` = middle water index (MNDWI),
`red`, `swir` = middle brightness. Cell values are means of 60 m points; `wetp` is the share of points that are water."""
from __future__ import annotations
import json, pickle, re, sys, warnings
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
import numpy as np
import shapely
from pipelines.base import imagery
from pipelines.base.imagery import BUCKET, get, scenes, squares
from .change_grid import CRS, N, blocks, box, lonlat, state

YEARS = (2018, 2019, 2025, 2026)
AFTER = "a2025"
K = 2          # points of 60 m
PICTURES = 2   # clearest per square and season


def offset(blue, shift):
    """Some scenes are corrected already but do not say so. With the offset of 1000 still in, hardly any point is below 1000."""
    v = blue[blue > 0]
    return 0 if shift and len(v) and np.percentile(v, 10) < 1000 else shift


def true_shift(scene):
    import rasterio
    if scene["shift"]:
        with rasterio.open(scene["path"] + "SCL.tif") as d: c = d.read(1, out_shape=(343, 343))
        with rasterio.open(scene["path"] + "B02.tif") as d: blue = d.read(1, out_shape=(343, 343))
        scene["shift"] = offset(np.where(np.isin(c, (4, 5, 6, 7)), blue, 0), scene["shift"])


_level = imagery.level


def level(scene):
    """`scenes` calls this before it chooses: put the offset right first, or good scenes are thrown away as too dark."""
    try: true_shift(scene)
    except Exception: scene["level"], scene["lost"] = np.zeros(3, int), 1.0; return
    _level(scene)


imagery.level = level


def after_rain(square, year=2025):
    """The three clearest pictures of October and November."""
    found = []
    for month in (10, 11):
        body = get(f"{BUCKET}/?list-type=2&delimiter=/&prefix=sentinel-s2-l2a-cogs/{square}/{year}/{month}/").decode()
        for p in re.findall(r"<Prefix>([^<]+L2A/)</Prefix>", body):
            try: j = json.loads(get(f"{BUCKET}/{p}{p.split('/')[-2]}.json"))
            except Exception: continue
            q = j["properties"]
            if q.get("s2:nodata_pixel_percentage", 0) > 60: continue
            old = float(q.get("s2:processing_baseline", "0") or 0) >= 4 and not q.get("earthsearch:boa_offset_applied", False)
            found.append({"path": f"{BUCKET}/{p}", "cloud": q["eo:cloud_cover"], "shift": 1000 if old else 0, "shape": shapely.from_geojson(json.dumps(j["geometry"])), "day": q["datetime"][:10]})
    found = sorted(found, key=lambda s: s["cloud"])[:3]
    for s in found: true_shift(s)
    return found


def one(job):
    q, y = job
    try: return job, after_rain(q) if y == AFTER else scenes(q, y)
    except Exception: return job, None


def plan(target):          # squares and seasons that are already in the file stay
    todo = sorted({(q, y) for b in blocks() for q in squares(lonlat(box(*b)).intersection(state())) for y in YEARS + (AFTER,)}, key=str)
    old = pickle.loads(Path(target).read_bytes()) if Path(target).exists() else {}
    todo = [t for t in todo if t not in old]
    with ThreadPoolExecutor(24) as pool: got = dict(pool.map(one, todo))
    failed = [k for k, v in got.items() if v is None]
    Path(target).write_bytes(pickle.dumps(old | {k: v for k, v in got.items() if v is not None}))
    print("squares and seasons", len(todo), "scenes", sum(len(v or []) for v in got.values()), "failed", len(failed))


def read(scene, b, n):
    """red, green, near infrared, short wave infrared as reflectance; not a number where cloud, shadow or nothing."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.vrt import WarpedVRT
    from scipy.ndimage import binary_dilation
    out = []
    for name in ("SCL", "B04", "B03", "B08", "B11"):
        for go in range(3):
            try:
                with rasterio.open(scene["path"] + name + ".tif", overview_level=0 if name in ("SCL", "B11") else 1) as src, WarpedVRT(src, crs=CRS, transform=from_bounds(*b.bounds, n, n), width=n, height=n, resampling=Resampling.nearest if name == "SCL" else Resampling.bilinear) as v:
                    out.append(v.read(1)); break
            except Exception:
                if go == 2: return None
        if name == "SCL":
            ok = ~np.isin(out[0], (0, 1, 3, 8, 9, 10))
            if not ok.any(): return None
            ok &= ~binary_dilation(np.isin(out[0], (3, 8, 9)), iterations=2)
    a = np.stack(out[1:]).astype(np.float32); ok &= (a > 0).all(0)
    a = np.clip(a - scene["shift"], 1, None) / 10000
    a[:, ~ok] = np.nan
    return a


def middle(a):
    """Median without the missing ones (these sort to the end); much faster than numpy's nanmedian."""
    a = np.sort(a, 0); n = (~np.isnan(a)).sum(0)[None]
    return ((np.take_along_axis(a, np.maximum(n - 1, 0) // 2, 0) + np.take_along_axis(a, np.minimum(n // 2, len(a) - 1), 0)) / 2)[0]


def season(layers):
    """layers: (pictures, 4 bands, rows, columns) -> the values per point."""
    r, g, n, s = (layers[:, i] for i in range(4))
    ndvi, wet = (n - r) / (n + r), (g - s) / (g + s)
    mid = middle(wet)
    return {"top": np.fmax.reduce(ndvi, 0), "mid": middle(ndvi), "wet": mid, "red": middle(r), "swir": middle(s), "wetp": np.where(np.isnan(mid), np.nan, mid > 0.0)}


def mean(a, k=K): return np.nanmean(a.reshape(a.shape[0] // k, k, a.shape[1] // k, k), axis=(1, 3)).astype(np.float32)


def block(job):
    warnings.simplefilter("ignore", RuntimeWarning)
    xy, use, out = job; f = Path(out) / f"{xy[0]}_{xy[1]}.npz"
    if f.exists(): return
    b, res = box(*xy), {}; here = lonlat(b)
    jobs = [(y, s) for (q, y), l in use.items() for s in sorted(l, key=lambda s: s["cloud"])[:PICTURES] if s["shape"].intersects(here)]
    with ThreadPoolExecutor(40) as pool: got = list(zip([y for y, _ in jobs], pool.map(lambda j: read(j[1], b, N * K), jobs)))
    for y in YEARS + (AFTER,):
        layers = [a for t, a in got if t == y and a is not None]
        if not layers: layers = [np.full((4, N * K, N * K), np.nan, np.float32)]
        res |= {f"{k}{y}": mean(v) for k, v in season(np.stack(layers)).items()}
        res[f"n{y}"] = np.array(len(layers))
    np.savez_compressed(f, **res)


if __name__ == "__main__":
    if sys.argv[1] == "scenes": plan(sys.argv[2])
    else:
        use = pickle.loads(Path(sys.argv[2]).read_bytes()); out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True); todo = blocks()
        with ProcessPoolExecutor(2) as pool:
            for i, _ in enumerate(pool.map(block, [(b, use, out) for b in todo])): print(i + 1, "of", len(todo), flush=True)

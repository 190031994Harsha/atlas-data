"""Step 1: yearly 10 m land cover (Impact Observatory, CC BY 4.0) -> how much of each 120 m cell changed for good.

    python -m pipelines.space.change_cover OUT_FOLDER          one small .npz per block, starts where it stopped

A 10 m point counts only if the state holds in every year on both sides: 2017, 2018, 2019 against 2023, 2024, 2025."""
from __future__ import annotations
import os, sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
import numpy as np
from .change_grid import BACK, CRS, N, blocks, box

BUCKET = "https://io-10m-annual-lulc.s3.us-west-2.amazonaws.com/"
EARLY, LATE = (2017, 2018, 2019), (2023, 2024, 2025)
WATER, TREES, WETLAND, CROPS, BUILT, BARE, CLOUD, GRASS = 1, 2, 4, 5, 7, 8, 10, 11
K = 12
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="3", GDAL_CACHEMAX="256")


def lasting(early: np.ndarray, late: np.ndarray) -> dict[str, np.ndarray]:
    """early, late: (years, rows, columns) of class numbers. Returns the points that changed and held in all years."""
    seen = ~np.isin(early, (0, CLOUD)).any(0) & ~np.isin(late, (0, CLOUD)).any(0)
    was = lambda c: np.isin(early, c)
    now = lambda c: np.isin(late, c)
    return {"built": seen & ~was(BUILT).any(0) & now(BUILT).all(0),
            "bare": seen & ~was((BUILT, BARE)).any(0) & now((BUILT, BARE)).all(0),
            "water": seen & ~was(WATER).any(0) & now(WATER).all(0),
            "trees": seen & was(TREES).all(0) & ~now(TREES).any(0),
            "trees_before": was(TREES).all(0), "trees_now": now(TREES).any(0), "built_before": was((BUILT, BARE)).any(0),
            "water_before": was(WATER).any(0), "wet_before": was(WETLAND).any(0), "seen": seen}


def cells(points: np.ndarray, k=K) -> np.ndarray:
    """Share of points per cell, 0 to 100."""
    h, w = points.shape
    return np.round(points.reshape(h // k, k, w // k, k).mean((1, 3)) * 100).astype(np.uint8)


def sheets(b):
    """Files of the land cover (zone number and latitude band) that touch a block."""
    w, s, e, n = b.bounds
    lon, lat = BACK.transform([w, w, e, e, (w + e) / 2], [s, n, s, n, (s + n) / 2])
    return sorted({f"{int((x + 180) // 6) + 1}{'CDEFGHJKLMNPQRSTUVWX'[int((y + 80) // 8)]}" for x in (min(lon), max(lon)) for y in (min(lat), max(lat))})


def year(b, y):
    import rasterio
    from rasterio.transform import from_bounds
    from rasterio.vrt import WarpedVRT
    n = N * K; out = np.zeros((n, n), np.uint8)
    for s in sheets(b):
        with rasterio.open(f"{BUCKET}{s}_{y}.tif") as src, WarpedVRT(src, crs=CRS, transform=from_bounds(*b.bounds, n, n), width=n, height=n) as v:
            a = v.read(1); out = np.where(out == 0, a, out)
    return out


def block(job):
    (x, y), out = job; f = Path(out) / f"{x}_{y}.npz"
    if f.exists(): return
    b = box(x, y)
    with ThreadPoolExecutor(6) as pool: a = list(pool.map(lambda t: year(b, t), EARLY + LATE))
    got = lasting(np.stack(a[:3]), np.stack(a[3:]))
    np.savez_compressed(f, **{k: cells(v) for k, v in got.items()})


if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); todo = blocks()
    with ProcessPoolExecutor(2) as pool:
        for i, _ in enumerate(pool.map(block, [(b, out) for b in todo])): print(i + 1, "of", len(todo), flush=True)

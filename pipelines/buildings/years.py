"""Building presence of one year at the place of every building, from Google's yearly 2.5D rasters (4 m overview, read over HTTP).

python pipelines/buildings/years.py sample YEAR OUTDIR PART.parquet [...]   -> OUTDIR/<part>.<year>.npz (p presence 0..200, h decimetres; 255 / 65535 = none)
python pipelines/buildings/years.py join INDIR OUTDIR PART.parquet [...]    -> OUTDIR/<part>.parquet with y (0 = not clear) and h (metres in the raster of 2023, else 2022; 0 = none)
"""
from __future__ import annotations
import json, sys, time, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pyarrow as pa, pyarrow.parquet as pq

YEARS = range(2016, 2024)
CENTRE = 1.055      # the pixel in the middle is that much higher than the average over the footprint (median of 222,000 buildings, Vijayawada)
WEB = "https://storage.googleapis.com/"


def tiles(year: int, epsg: int):
    for cell in ("39", "3b"):
        url = f"{WEB}open-buildings-temporal-data/v1/manifests/{cell}_EPSG_{epsg}_{year}_06_30.json"
        for k in range(4):
            try: m = json.load(urllib.request.urlopen(url, timeout=60)); break
            except Exception:
                if k == 3: raise
                time.sleep(5 * (k + 1))
        for s in m["tilesets"][0]["sources"]:
            a, d = s["affineTransform"], s["dimensions"]
            yield (m["uriPrefix"].replace("gs://", WEB) + s["uris"][0], a["translateX"], a["translateY"], d["width"] * a["scaleX"], d["height"] * -a["scaleY"])


def read(url, xs, ys, x0, y0, w, h):
    """Presence and height at 4 m; presence is the best of the pixel and its four neighbours (small shifts between years)."""
    import rasterio
    for k in range(4):
        try:
            with rasterio.open(url) as r:
                n, m = round(w / 4), round(h / 4)
                p = r.read(3, out_shape=(m, n)); z = r.read(2, out_shape=(m, n)); break
        except Exception:
            if k == 3: raise
            time.sleep(3 * (k + 1))
    c = np.clip(((xs - x0) / 4).astype(int), 0, n - 1); r_ = np.clip(((y0 - ys) / 4).astype(int), 0, m - 1)
    best = p[r_, c].copy(); hh = z[r_, c]
    for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        best = np.maximum(best, p[np.clip(r_ + dr, 0, m - 1), np.clip(c + dc, 0, n - 1)])
    return np.where(best < 0, np.nan, best), np.where(hh < 0, np.nan, hh)


def sample(year: int, out: Path, parts: list[str]):
    import rasterio
    from pyproj import Transformer
    out.mkdir(parents=True, exist_ok=True)
    cols = [pq.read_table(p, columns=["x", "y"]) for p in parts]; sizes = [len(c) for c in cols]
    lon = np.concatenate([c["x"].to_numpy() for c in cols]); lat = np.concatenate([c["y"].to_numpy() for c in cols])
    P, H = np.full(len(lon), np.nan, "f4"), np.full(len(lon), np.nan, "f4"); t0 = time.time(); used = 0
    zone = np.where(lon < 78, 32643, np.where(lon < 84, 32644, 32645))
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY=4, GDAL_HTTP_RETRY_DELAY=2, GDAL_HTTP_TIMEOUT=60, GDAL_CACHEMAX=512):
        for epsg in np.unique(zone):
            idx = np.flatnonzero(zone == epsg)
            X, Y = Transformer.from_crs(4326, int(epsg), always_xy=True).transform(lon[idx], lat[idx])
            o = np.argsort(X); idx, X, Y = idx[o], X[o], Y[o]
            def work(t):
                url, x0, y0, w, h = t
                a, b = np.searchsorted(X, [x0, x0 + w]); k = a + np.flatnonzero((Y[a:b] > y0 - h) & (Y[a:b] <= y0))
                if not len(k): return 0
                p, z = read(url, X[k], Y[k], x0, y0, w, h); q = np.isfinite(p)
                P[idx[k[q]]] = p[q]; H[idx[k[q]]] = z[q]
                return 1
            with ThreadPoolExecutor(8) as ex: used += sum(ex.map(work, list(tiles(year, int(epsg)))))
    print(year, "raster tiles:", used, "| buildings without a value:", int(np.isnan(P).sum()), "of", len(P), "|", round(time.time() - t0), "s")
    p8 = np.where(np.isnan(P), 255, np.clip(np.round(P * 200), 0, 200)).astype("u1")
    h16 = np.where(np.isnan(H), 65535, np.clip(np.round(H * 10), 0, 60000)).astype("u2"); s = 0
    for part, n in zip(parts, sizes):
        np.savez_compressed(out / f"{Path(part).stem}.{year}.npz", p=p8[s:s + n], h=h16[s:s + n]); s += n


def first_seen(P: np.ndarray) -> np.ndarray:
    """P: years x buildings, presence 0..1, nan = none. First year from which the building stays visible.

    Its own level = median of the last three years, or 2023 if that is higher (new buildings). A year counts as 'visible' at half of that level (at least 0.1).
    One missed year in between is allowed. A level under 0.2 is too weak to say anything (0)."""
    level = np.fmax(np.nanmedian(P[-3:], axis=0), P[-1]); seen = P >= np.maximum(level / 2, 0.1)
    year = np.zeros(P.shape[1], int); alive = np.ones(P.shape[1], bool); misses = np.zeros(P.shape[1], int)
    for i in range(len(P) - 1, -1, -1):
        misses = np.where(seen[i], 0, misses + 1); alive &= misses < 2
        year = np.where(alive & seen[i], YEARS[0] + i, year)
    return np.where(np.isfinite(level) & (level >= 0.2), year, 0)


def join(src: Path, out: Path, parts: list[str]):
    out.mkdir(parents=True, exist_ok=True); tot = Counter()
    for part in parts:
        P = np.stack([np.load(src / f"{Path(part).stem}.{y}.npz")["p"] for y in YEARS]).astype("f4"); P[P == 255] = np.nan
        H = [np.load(src / f"{Path(part).stem}.{y}.npz")["h"].astype("f4") / 10 for y in (2023, 2022)]
        H = [np.where((v > 1.5) & (v < 150), v / CENTRE, 0) for v in H]; h = np.where(H[0] > 0, H[0], H[1])
        y = first_seen(P / 200); pq.write_table(pa.table({"y": y.astype("u2"), "h": h.astype("f4")}), out / Path(part).name)
        tot.update(dict(zip(*map(lambda v: v.tolist(), np.unique(y, return_counts=True)))))
    n = sum(tot.values()); print({k: f"{v} ({100 * v / n:.1f}%)" for k, v in sorted(tot.items())})


if __name__ == "__main__":
    if sys.argv[1] == "sample": sample(int(sys.argv[2]), Path(sys.argv[3]), sys.argv[4:])
    else: join(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4:])

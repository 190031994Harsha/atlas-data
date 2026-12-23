"""Part files to one stream of GeoJSON lines for tippecanoe.

python pipelines/buildings/lines.py OUT.geojsonl PART.parquet [PART ...] [--years YEARS.parquet folder]
h decimetres, a square metres (rounded in steps, saves space), t type, y first year seen, n name, e=1 height estimated from neighbours.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import numpy as np, pyarrow.parquet as pq, shapely


sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipelines.buildings.names import Names  # noqa: E402
AREA13 = 150      # square metres: smaller buildings only from zoom 14


def fill_heights(x, y, h, area=None):
    """0 means no usable measurement (mostly small buildings that the height raster did not see): median of the neighbours
    of the same size class in growing squares (about 200 m, 1 km, 5 km, all)."""
    h = h.copy(); est = h <= 0; todo = est.copy()
    size = np.zeros(len(x), "i8") if area is None else np.digitize(area, [25, 50, 100, 250])
    for step in (0.002, 0.01, 0.05, 90.0):
        if not todo.any(): break
        key = np.floor(x / step).astype("i8") * 1_000_000 + np.floor(y / step).astype("i8"); key = key * 8 + size
        want = np.unique(key[todo]); src = np.flatnonzero(~est & np.isin(key, want))
        order = src[np.argsort(key[src], kind="stable")]
        ks, start, cnt = np.unique(key[order], return_index=True, return_counts=True)
        med = {k: float(np.median(h[order[s:s + c]])) for k, s, c in zip(ks, start, cnt) if c >= 5}
        for i in np.flatnonzero(todo):
            m = med.get(key[i])
            if m: h[i] = m; todo[i] = False
    return h, est


def round_area(a):
    a = np.maximum(a, 1)
    step = np.select([a < 100, a < 300, a < 1000, a < 5000], [5, 10, 50, 100], 500)
    return np.maximum(np.round(a / step) * step, 5).astype(int)


def main():
    p = argparse.ArgumentParser(); p.add_argument("out"); p.add_argument("parts", nargs="+"); p.add_argument("--years")
    o = p.parse_args(); total = est_n = tag_n = gap_n = 0; names = Names()
    with open(o.out, "w", encoding="utf-8") as f:
        for part in o.parts:
            c = pq.read_table(part); x, y = c["x"].to_numpy(), c["y"].to_numpy()
            yt = pq.read_table(Path(o.years) / Path(part).name) if o.years else None
            ho, h0 = c["ho"].to_numpy(), c["h"].to_numpy()
            if yt is not None:                       # holes of the joined source: Google's yearly raster itself often has a value
                gap = (h0 <= 0) & (yt["h"].to_numpy() > 0); h0 = np.where(gap, yt["h"].to_numpy(), h0); gap_n += int(gap.sum())
            h, est = fill_heights(x, y, h0, c["area"].to_numpy())
            # averages make tall buildings too low: a mapped height or floor count wins (order 03, point 9)
            use = np.isfinite(ho); h = np.where(use, ho, h); est &= ~use; tag_n += int(use.sum()); dm = np.clip(np.round(h * 10), 15, 3000).astype(int)
            area, t, n = c["area"].to_numpy(), c["t"].to_numpy(), [v if v and names.ok(v) else None for v in c["n"].to_pylist()]; a5 = round_area(area)
            yr = yt["y"].to_numpy() if yt is not None else np.zeros(len(x), int)
            w = c["wkb"]; rows = len(x); total += rows; est_n += int(est.sum())
            for s in range(0, rows, 200_000):
                js = shapely.to_geojson(shapely.from_wkb(w.slice(s, 200_000).to_pylist())); buf = []
                for j, g in enumerate(js, s):
                    if '"GeometryCollection"' in g: continue
                    pr = f'"h":{dm[j]},"a":{a5[j]}'
                    if t[j]: pr += f',"t":{t[j]}'
                    if yr[j]: pr += f',"y":{yr[j]}'
                    if est[j]: pr += ',"e":1'
                    if n[j]: pr += ',"n":' + json.dumps(n[j], ensure_ascii=False)
                    z = ',"tippecanoe":{"minzoom":14}' if area[j] < AREA13 and not n[j] else ""
                    buf.append(f'{{"type":"Feature"{z},"properties":{{{pr}}},"geometry":{g}}}\n')
                f.writelines(buf)
    print("buildings:", total, "| gaps filled from the yearly raster:", gap_n, "| height from neighbours:", est_n, "| height from OpenStreetMap tags:", tag_n)


if __name__ == "__main__":
    main()

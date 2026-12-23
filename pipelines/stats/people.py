"""People as dots, and population of units from two rasters (runs on a GitHub machine, see build-people.yml).

python people.py WORK_FOLDER     expects in it: LGD_Villages.parquet, LGD_Subdistricts.parquet, villages.csv, worldpop.tif
1. every 100 m cell gets today's mandal: by the village outline (code looked up in the directory of December 2026), where no village
   outline exists by the mandal outline of 2023, otherwise by the nearest cell that has one (at most 3 km away)
2. WorldPop 2026 is scaled so that every district equals the state's projection
3. dots: cells are walked along a space-filling curve, one dot every N people, placed at random inside its cell
4. GHS-POP 1975 to 2020 is summed by the same mandals
"""
import csv, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np, pyarrow.dataset as ds, rasterio, shapely
from rasterio.features import rasterize
from rasterio.windows import from_bounds
from scipy import ndimage

W = Path(sys.argv[1])
HERE = Path(__file__).parent
BOX = (76.6, 12.5, 84.9, 19.3)
PROJ = {k: v * 1000 for k, v in json.load(open(HERE / "data/districts.json"))["thousand"].items()}
UNITS = (100000, 10000, 1000, 100)
ZOOMS = {100000: (3, 5), 10000: (6, 7), 1000: (8, 10), 100: (11, 12)}


def shapes(path, code):
    f = ds.field("state_lgd")
    t = ds.dataset(path).to_table(filter=f == 28).to_pandas()
    return [(shapely.make_valid(shapely.from_wkb(g)), int(c)) for g, c in zip(t["geometry"], t[code]) if g is not None and str(c) not in ("None", "nan")]


def main():
    vill = [v for v in csv.DictReader(open(W / "villages.csv", encoding="utf-8")) if v["State Code"] == "28"]
    v2m = {int(v["Village Code"]): int(v["Sub-District Code"]) for v in vill}
    m2d = {int(v["Sub-District Code"]): int(v["District Code"]) for v in vill}
    vs, ss = shapes(W / "LGD_Villages.parquet", "vil_lgd"), shapes(W / "LGD_Subdistricts.parquet", "subdt_lgd")
    print("village outlines", len(vs), "with a code of today", sum(c in v2m for _, c in vs), "| mandal outlines", len(ss), "of today", sum(c in m2d for _, c in ss))

    def grid(transform, shape):
        a = rasterize([(g, c) for g, c in ss if c in m2d], out_shape=shape, transform=transform, fill=0, dtype="int32")
        b = rasterize([(g, v2m[c]) for g, c in vs if c in v2m], out_shape=shape, transform=transform, fill=0, dtype="int32")
        # cells of the state whose mandal is unknown take the nearest known one
        state = rasterize([(g, 1) for g, _ in ss + vs], out_shape=shape, transform=transform, fill=0, dtype="uint8")
        m = np.where(b > 0, b, a)
        dist, (iy, ix) = ndimage.distance_transform_edt(m == 0, return_indices=True)
        # a rim of 3 cells keeps the coast and gaps between outlines
        return np.where((dist <= 30) & ((state > 0) | (dist <= 3)), m[iy, ix], 0), b > 0

    with rasterio.open(W / "worldpop.tif") as src:
        win = from_bounds(*BOX, src.transform).round_offsets().round_lengths()
        pop = src.read(1, window=win).astype("float64")
        tr = src.window_transform(win)
        nod = src.nodata
    pop[(pop < 0) | ~np.isfinite(pop) | (pop == (nod if nod is not None else -1))] = 0
    m, exact = grid(tr, pop.shape)
    codes = np.array(sorted(m2d)); idx = np.searchsorted(codes, m); idx[m == 0] = len(codes)
    bym = np.bincount(idx.ravel(), pop.ravel(), len(codes) + 1)
    dist_of = np.array([m2d[c] for c in codes])
    raw = {d: bym[:-1][dist_of == d].sum() for d in set(dist_of.tolist())}
    factor = {d: PROJ[str(d)] / raw[d] for d in raw}
    print("raw WorldPop in the state", round(bym[:-1].sum()), "projection", sum(PROJ.values()))
    for d in sorted(raw):
        print("district", d, "raw", round(raw[d]), "projection", round(PROJ[str(d)]), "factor", round(factor[d], 3))
    scaled = pop * np.append([factor[d] for d in dist_of], 0)[idx]
    est = np.bincount(idx.ravel(), scaled.ravel(), len(codes) + 1)[:-1]
    out = {"worldpop_2026_scaled": {str(c): round(e) for c, e in zip(codes, est)}, "factor": {str(d): f for d, f in factor.items()},
           "share_village_outline": {str(c): round(float(exact[m == c].mean()), 3) if (m == c).any() else 0 for c in codes}}

    # dots, district by district so that every district keeps its own total
    rng = np.random.default_rng(2026)
    ys, xs = np.nonzero(scaled > 0); val = scaled[ys, xs]; dd = np.append(dist_of, 0)[idx[ys, xs]]

    def morton(a, b):
        z = np.zeros(len(a), dtype="uint64")
        for i in range(16):
            z |= ((a.astype("uint64") >> np.uint64(i)) & np.uint64(1)) << np.uint64(2 * i)
            z |= ((b.astype("uint64") >> np.uint64(i)) & np.uint64(1)) << np.uint64(2 * i + 1)
        return z
    order = np.lexsort((morton(xs, ys), dd)); ys, xs, val, dd = ys[order], xs[order], val[order], dd[order]
    counts = {}
    with open(W / "dots.geojsonl", "w") as f:
        for n in UNITS:
            total = 0
            for d in sorted(raw):
                s = dd == d; c = np.cumsum(val[s]); k = int(round(PROJ[str(d)] / n))
                step = c[-1] / k; at = np.searchsorted(c, (np.arange(k) + rng.random(k)) * step).clip(0, len(c) - 1)
                lon = tr.c + (xs[s][at] + rng.random(k)) * tr.a; lat = tr.f + (ys[s][at] + rng.random(k)) * tr.e
                lo, hi = ZOOMS[n]
                for x, y in zip(lon, lat):
                    f.write('{"type":"Feature","tippecanoe":{"minzoom":%d,"maxzoom":%d},"properties":{"n":%d},"geometry":{"type":"Point","coordinates":[%.5f,%.5f]}}\n' % (lo, hi, n, x, y))
                total += k
            counts[n] = total
    print("dots", counts)
    out["dots"] = counts

    # GHS-POP
    out["ghsl"] = {}
    g = None
    for y in range(1975, 2025, 5):
        u = f"/vsicurl/https://jrc-ghsl.s3.amazonaws.com/ghs-pop/r2023a/4326/3asec/{y}/GHS_POP_E{y}_GLOBE_R2023A_4326_3ss_V1_0.tif"
        with rasterio.open(u) as src:
            win = from_bounds(*BOX, src.transform).round_offsets().round_lengths()
            p = src.read(1, window=win).astype("float64"); t2 = src.window_transform(win)
        p[(p < 0) | ~np.isfinite(p)] = 0
        if g is None:
            gm, _ = grid(t2, p.shape); g = np.searchsorted(codes, gm); g[gm == 0] = len(codes)
        s = np.bincount(g.ravel(), p.ravel(), len(codes) + 1)[:-1]
        out["ghsl"][y] = {str(c): round(e) for c, e in zip(codes, s)}
        print("GHS-POP", y, round(s.sum()))
    # how even is the split: mandal totals of the dots must follow the scaled raster
    json.dump(out, open(W / "people.json", "w"))
    assert abs(sum(est) - sum(PROJ.values())) < 1000
    assert all(v < 1.6 and v > 0.6 for v in factor.values()), "a district differs too much from the raster: look at the outlines"


main()

"""Buildings of 2016, 2019 and 2023 per village, mandal, town and district, and as cells for the overview map (built.pmtiles).

python pipelines/buildings/houses.py PARTS_FOLDER UNITS_FOLDER OUT_FOLDER
UNITS_FOLDER holds units-mandal.ndjson, units-village.ndjson and units-town.ndjson (made by pipelines/base/units.py; outlines are not published by this step).
Writes OUT/mandals.tsv (check table), OUT/houses/<level or district>.json, OUT/built.geojsonl.

A building belongs to the mandal whose outline holds it; village and town only help at the edge. Mandals that share one outline get no
number of their own (no source has the line between them), but count for their district.
A building without a clear first year counts in all three years. In mandals where the first year is not trustworthy (see UNCLEAR) every
building counts in all three years and no change is given.
"""
from __future__ import annotations
import json, math, sys
from pathlib import Path
import numpy as np, pyarrow.parquet as pq, shapely
ROOT = Path(__file__).resolve().parents[2]; UNCLEAR = ROOT / "pipelines/buildings/unclear_mandals.json"


def units(p: Path):
    ids, par, geo = [], [], []
    for line in p.open(encoding="utf-8"):
        f = json.loads(line); ids.append(f["properties"]["id"]); par.append(f["properties"].get("p")); geo.append(shapely.make_valid(shapely.geometry.shape(f["geometry"])))
    return ids, par, np.array(geo, object)


def inside(geo, x, y):
    out = np.full(len(x), -1, "i4"); order = np.argsort(x)
    for g_i, g in enumerate(geo):
        w, s, e, n = g.bounds; a, b = np.searchsorted(x, [w, e], sorter=order); i = order[a:b]; i = i[(y[i] >= s) & (y[i] <= n)]
        if len(i): out[i[shapely.contains_xy(g, x[i], y[i])]] = g_i
    return out


def main(parts: Path, U: Path, out: Path):
    (out / "houses").mkdir(parents=True, exist_ok=True); F = [p for p in sorted(parts.glob("*.parquet")) if ".years." not in p.name]
    T = [pq.read_table(p, columns=["x", "y", "area"]) for p in F]; x, y, area = (np.concatenate([t[c].to_numpy() for t in T]) for c in ("x", "y", "area"))
    yr = np.concatenate([pq.read_table(parts / f"{p.stem}.years.parquet", columns=["y"])["y"].to_numpy() for p in F]).astype("i4")
    vid, vpar, vgeo = units(U / "units-village.ndjson"); tid, _, tgeo = units(U / "units-town.ndjson")
    v = inside(vgeo, x, y); t = inside(tgeo, x, y); print("in a village outline:", int((v >= 0).sum()), "in a town outline:", int((t >= 0).sum()), "neither:", int(((v < 0) & (t < 0)).sum()), "of", len(x))
    J = lambda f: json.loads((ROOT / f"out/units/{f}.json").read_text("utf-8"))["units"]
    M = {m["id"]: m for m in J("mandals")}; towns = {q["id"]: q for q in J("towns")}; mids = list(M); mi = {k: i for i, k in enumerate(mids)}
    vm = np.array([mi.get(p, -1) for p in vpar] + [-1], "i4"); tm = np.array([mi.get(towns.get(k, {}).get("mandal"), -1) for k in tid] + [-1], "i4")
    oid, _, ogeo = units(U / "units-mandal.ndjson"); o = inside(ogeo, x, y); om = np.array([mi.get(k, -1) for k in oid] + [-1], "i4"); m = om[o]
    m = np.where(m < 0, vm[v], m); m = np.where(m < 0, tm[t], m); print("in a mandal outline:", int((o >= 0).sum()))
    shared = np.array(["outline" in M[k] for k in mids]); shared |= np.isin(mids, [M[k]["outline"] for k in mids if "outline" in M[k]])
    left = np.flatnonzero(m < 0)          # a few lie in no outline: nearest village within about 5 km
    if len(left):
        q = shapely.STRtree(vgeo).query_nearest(shapely.points(x[left], y[left]), max_distance=.05, all_matches=False); m[left[q[0]]] = vm[q[1]]
    n = len(mids); ok = m >= 0; tot = np.bincount(m[ok], minlength=n); none = np.bincount(m[ok & (yr == 0)], minlength=n); later = np.bincount(m[ok & (yr > 2016)], minlength=n)
    ls, ns = later / np.maximum(tot - none, 1), none / np.maximum(tot, 1); C = np.array([M[k]["centre"] for k in mids]) * [107, 110.6]; near = []
    for i in range(n):
        d = np.hypot(*(C - C[i]).T); q = (d < 40) & (np.arange(n) != i) & (tot > 500); near.append(float(np.median(ls[q])) if q.any() else 0)
    with (out / "mandals.tsv").open("w", encoding="utf-8") as f:
        for i in np.argsort(-ls): f.write(f"{mids[i]}\t{M[mids[i]]['name']['en']}\t{M[mids[i]]['parent']}\t{tot[i]}\t{ls[i]:.3f}\t{ns[i]:.3f}\t{near[i]:.3f}\t{C[i][0]/107:.3f}\t{C[i][1]/110.6:.3f}\n")
    unclear = set(json.loads(UNCLEAR.read_text())["mandals"]) if UNCLEAR.exists() else set(); bad = np.array([k in unclear for k in mids] + [True])[m]
    y2 = np.where(bad | (yr == 0), 2016, yr)
    def table(idx, ids, level, name):
        k = idx >= 0; c = [np.bincount(idx[k & (y2 <= q)], minlength=len(ids)) for q in (2016, 2019, 2023)]; z = np.bincount(idx[k & (yr == 0)], minlength=len(ids))
        r = np.bincount(idx[k], weights=area[k], minlength=len(ids)); u = np.bincount(idx[k & bad], minlength=len(ids))
        rows = [[ids[i], *(int(a[i]) for a in c), round(float(z[i] / c[2][i]), 2), round(float(r[i] / 10000), 1), int(u[i] > c[2][i] / 2)] for i in range(len(ids)) if c[2][i]]
        (out / "houses" / f"{name}.json").write_text(json.dumps({"as_of": "2023", "source": "src:google-buildings-2023", "kind": "estimated", "level": level, "columns": ["id", "b2016", "b2019", "b2023", "share_no_year", "roof_ha", "no_change"],
            "method": {"en": "Buildings of 2023 seen in satellite pictures, by the year they were first seen (2016, 2019 or earlier). Buildings without a clear year count in all three years. "
                       "Demolished buildings are missing. no_change = 1: the first year is not trustworthy there, give no change."}, "rows": rows}, separators=(",", ":")), "utf-8")
        return rows
    dist = [M[k]["parent"] for k in mids]
    for d in sorted(set(dist)):
        keep = [i for i, p in enumerate(vpar) if p in mi and M[p]["parent"] == d]; mp = np.full(len(vid) + 1, -1, "i4"); mp[keep] = range(len(keep)); table(mp[v], [vid[i] for i in keep], "village", "villages-" + d[2:])
    rm = table(np.where(np.append(shared, True)[m], -1, m), mids, "mandal", "mandals"); table(t, tid, "town", "towns"); ds = sorted(set(dist)); dm = np.array([ds.index(d) for d in dist] + [-1]); rd = table(dm[m], ds, "district", "districts")
    print("mandals:", len(rm), "sum", sum(r[3] for r in rm), "| districts:", len(rd), "sum", sum(r[3] for r in rd), "| without mandal:", int((m < 0).sum()))
    X = (x + 180) / 360; Y = (1 - np.arcsinh(np.tan(np.radians(y))) / math.pi) / 2; cells = {}; G = 48
    with (out / "built.geojsonl").open("w") as f:
        for z in range(6, 13):
            s = 2**z * G; key = np.floor(X * s).astype("i8") * (1 << 32) + np.floor(Y * s).astype("i8"); u, inv = np.unique(key, return_inverse=True)
            c = [np.bincount(inv[y2 <= q], minlength=len(u)) for q in (2016, 2019, 2023)]; r = np.bincount(inv, weights=area); b = np.bincount(inv[bad], minlength=len(u)) * 2 > c[2]
            cx, cy = (u >> 32) + .5, (u & 0xFFFFFFFF) + .5; lon = cx / s * 360 - 180; lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * cy / s)))); side = 40_075_017 / s * np.cos(np.radians(lat)); share = np.clip(np.round(100 * r / side**2), 0, 100).astype(int)
            rd2 = lambda a: np.where(a < 20, a, np.where(a < 200, np.round(a / 5) * 5, np.round(a / 50) * 50)).astype(int)
            c = [rd2(a) for a in c]; cells[z] = len(u)
            for i in range(len(u)):
                f.write(f'{{"type":"Feature","tippecanoe":{{"minzoom":{z},"maxzoom":{z}}},"properties":{{"a":{c[0][i]},"b":{c[1][i]},"c":{c[2][i]},"r":{share[i]}{",\"q\":1" if b[i] else ""}}},"geometry":{{"type":"Point","coordinates":[{lon[i]:.5f},{lat[i]:.5f}]}}}}\n')
    print("cells per zoom:", cells)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:4]))

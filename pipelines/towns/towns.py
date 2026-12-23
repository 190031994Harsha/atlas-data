"""Town areas, numbers and colours for the deep-town view.

python pipelines/towns/towns.py PARTS_FOLDER OUT_FOLDER --worldpop FILE.tif --states states.geojson [--no-pictures]
Writes OUT/index.json, OUT/<code>.json, OUT/areas.geojson.

Town area = the connected built-up area around the centre, drawn by us from building density. NOT the municipal limit.
"""
from __future__ import annotations
import argparse, json, math, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pyarrow.parquet as pq, shapely
from scipy import ndimage as nd

HERE = Path(__file__).parent
_c = HERE.parent / "buildings/unclear_mandals.json"
UNCLEAR = set(json.loads(_c.read_text())["mandals"]) if _c.exists() else set()     # first year seen is not trustworthy there
SEEDS = json.loads((HERE / "seeds.json").read_text("utf-8"))
_u = HERE.parents[1] / "out/units/towns.json"
if _u.exists():     # one spelling in the whole atlas: the units list decides
    _n = {u["id"]: u["name"] | {"mandal": u.get("mandal")} for u in json.loads(_u.read_text("utf-8"))["units"]}
    for _t in SEEDS: _t.update(_n.get(_t["id"], {}))
EXTRA = [  # not in the directory of urban bodies, but wanted by the plan
    {"id": "t:x-amaravati", "en": "Amaravati (capital city)", "te": "అమరావతి (రాజధాని నగరం)", "type": "capital city", "district": "d:506", "mandal": "m:5053", "at": [80.515, 16.511], "pop2011": None, "circle_km": 8},
    {"id": "t:x-tirumala", "en": "Tirumala", "te": "తిరుమల", "type": "temple town", "district": "d:752", "mandal": "m:5383", "at": [79.352, 13.687], "pop2011": 7741, "census2011": "596010", "basis2011": "census-town", "cap_km": 3},
]
CELL = 100.0  # metres
TYPES = ["unknown", "house", "apartments", "shop", "office", "industry", "school", "health", "worship", "government", "farm", "transport"]
STATE_2026 = 53_709_000  # National Commission on Population, 2026-03-01


def load(folder: Path):
    P = [p for p in sorted(folder.glob("*.parquet")) if ".years." not in p.name]
    T = [pq.read_table(p, columns=["x", "y", "area", "h", "t", "ho"]) for p in P]
    c = {k: np.concatenate([t[k].to_numpy() for t in T]) for k in ("x", "y", "area", "h", "t")}
    ho = np.concatenate([t["ho"].to_numpy() for t in T]); c["h"] = np.where(np.isfinite(ho), ho, c["h"])
    Y = [pq.read_table(folder / f"{p.stem}.years.parquet") for p in P]; c["yr"] = np.concatenate([t["y"].to_numpy() for t in Y]).astype(int)
    if "h" in Y[0].schema.names: c["h"] = np.where(c["h"] > 0, c["h"], np.concatenate([t["h"].to_numpy() for t in Y]))
    return P, c


def cap(t):
    return t.get("cap_km") or min(14.5, max(2.5, 1.5 * math.sqrt((t["pop2011"] or 25000) / (math.pi * 6000))))


def area_of(t, all_, c, order):
    lon, lat = t["at"]; kx, ky = 111_320 * math.cos(math.radians(lat)), 110_640.0; R = (t.get("circle_km") or cap(t)) * 1000
    a, b = np.searchsorted(c["x"], [lon - (R + 500) / kx, lon + (R + 500) / kx], sorter=order); idx = order[a:b]
    idx = idx[np.abs(c["y"][idx] - lat) < (R + 500) / ky]
    X, Y = (c["x"][idx] - lon) * kx, (c["y"][idx] - lat) * ky
    if "circle_km" in t:
        g = shapely.Point(0, 0).buffer(R, 24)
    else:
        n = int(2 * (R + 500) / CELL) + 1; o = -(n * CELL) / 2
        g, _, _ = np.histogram2d(Y, X, bins=n, range=[[o, -o], [o, -o]], weights=c["area"][idx])
        dens = nd.uniform_filter(g, 3, mode="constant") / CELL**2; built = dens >= 0.08
        q = o + (np.arange(n) + .5) * CELL; cx, cy = np.meshgrid(q, q); d = np.hypot(cx, cy); built &= d <= R
        for u in all_:                                     # a cell belongs to the town it is nearest to, in units of the town's size
            if u is t or "circle_km" in u: continue
            ux, uy = (u["at"][0] - lon) * kx, (u["at"][1] - lat) * ky
            if math.hypot(ux, uy) < 2 * R + 15000: built &= np.hypot(cx - ux, cy - uy) / cap(u) > d / (R / 1000)
        lab, k = nd.label(built, np.ones((3, 3)))
        if not k: raise SystemExit(f"no built-up area at {t['en']}")
        size = nd.sum(built, lab, range(1, k + 1)); near = nd.minimum(d, lab, range(1, k + 1))
        best = 1 + int(np.argmax(np.where(near < max(1500, R * .35), size, 0)))
        parts = [best]
        if (t["pop2011"] or 0) >= 1_000_000:                # hills and water cut the two largest cities into pieces: all pieces of 0.5 km2 and more
            parts += [i + 1 for i in range(k) if size[i] >= 50 and i + 1 != best]
        rr, cc = np.nonzero(np.isin(lab, parts)); h = CELL / 2
        g = shapely.union_all(shapely.box(q[cc] - h, q[rr] - h, q[cc] + h, q[rr] + h)).buffer(150).buffer(-100).simplify(40)
        G = [shapely.Polygon(q.exterior, [r for r in q.interiors if shapely.Polygon(r).area > 250_000]) for q in shapely.get_parts(g)]
        g = max(G, key=lambda q: q.area) if len(parts) == 1 else shapely.MultiPolygon([q for q in G if q.area > 300_000])
    inside = shapely.contains_xy(g, X, Y); idx = idx[inside]
    geo = shapely.transform(g, lambda p: np.c_[np.round(p[:, 0] / kx + lon, 5), np.round(p[:, 1] / ky + lat, 5)])
    return geo, g.area / 1e6, idx, X[inside], Y[inside]


def view(t, X, Y, h, area):
    """Look at the densest square of 400 m near the centre."""
    lon, lat = t["at"]; near = np.hypot(X, Y) < 1800
    if near.sum() < 50: return [lon, lat]
    g, _, _ = np.histogram2d(Y[near], X[near], bins=36, range=[[-1800, 1800]] * 2, weights=(np.minimum(area, 400) * np.clip(h, 3, 25))[near])     # capped, so that a few huge sheds do not win
    i, j = np.unravel_index(np.argmax(nd.uniform_filter(g, 5, mode="constant")), g.shape)
    return [round(lon + (-1750 + 100 * j) / (111_320 * math.cos(math.radians(lat))), 5), round(lat + (-1750 + 100 * i) / 110_640, 5)]


def kmeans(P, k, seed=1):
    r = np.random.default_rng(seed); P = P.astype("f4"); C = P[r.choice(len(P), k, replace=False)]
    for _ in range(25):
        L = np.argmin(((P[:, None] - C[None]) ** 2).sum(-1), 1); C = np.stack([P[L == i].mean(0) if (L == i).any() else C[i] for i in range(k)])
    n = np.bincount(L, minlength=k); o = np.argsort(-n)
    return [{"hex": "#%02x%02x%02x" % tuple(int(round(v)) for v in np.clip(C[i], 0, 255)), "share": round(float(n[i] / len(P)), 2)} for i in o if n[i]]


def stac(box):
    body = {"collections": ["sentinel-2-l2a"], "bbox": box, "datetime": "2026-01-01T00:00:00Z/2026-04-15T00:00:00Z", "limit": 30,
            "query": {"eo:cloud_cover": {"lt": 5}, "s2:nodata_pixel_percentage": {"lt": 60}}, "sortby": [{"field": "properties.eo:cloud_cover", "direction": "asc"}]}
    for k in range(4):
        try:
            q = urllib.request.Request("https://earth-search.aws.element84.com/v1/search", json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "bharat-atlas-build/0.1"})
            return json.load(urllib.request.urlopen(q, timeout=60))["features"]
        except Exception:
            if k == 3: raise
            time.sleep(4 * (k + 1))


def palette(box, blds, pts, area):
    """Roof and ground tones of the dry season from Sentinel-2 (10 m): roofs = pixels lying fully on large roofs, ground = no building, no green, no water."""
    import rasterio
    from rasterio.features import rasterize
    from rasterio.warp import transform_bounds, transform_geom
    from rasterio.windows import from_bounds
    for f in stac(box):
        A = f["assets"]; fb = f["bbox"]
        if not (fb[0] <= box[0] and fb[1] <= box[1] and fb[2] >= box[2] and fb[3] >= box[3]): continue
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY=4, GDAL_HTTP_RETRY_DELAY=2):
            B = []
            for k in ("blue", "green", "red", "nir"):
                with rasterio.open(A[k]["href"]) as r:
                    w = from_bounds(*transform_bounds(4326, r.crs, *box), r.transform).round_offsets().round_lengths()
                    B.append(r.read(1, window=w, boundless=True, fill_value=0).astype("f4")); tr, crs = r.window_transform(w), r.crs
        # the bucket has already taken the offset off most scenes; doing it twice makes everything black
        off = 0 if f["properties"].get("earthsearch:boa_offset_applied") else A["red"].get("raster:bands", [{}])[0].get("offset", 0) or 0
        b, g, r_, n = ((v * 1e-4 + off) for v in B); good = B[2] > 0
        if good.mean() < .98: continue
        from pyproj import Transformer
        T = Transformer.from_crs(4326, crs, always_xy=True).transform
        G = [shapely.transform(q, lambda p: np.c_[T(p[:, 0], p[:, 1])]) for q in blds]
        sub = 5; fine = tr * tr.scale(1 / sub); H, W = r_.shape
        m = rasterize(((q, 1) for q in G), (H * sub, W * sub), transform=fine, dtype="u1").reshape(H, sub, W, sub).mean((1, 3)) if G else np.zeros((H, W))
        ndvi = (n - r_) / np.maximum(n + r_, 1e-3); ndwi = (g - n) / np.maximum(g + n, 1e-3)
        lin = np.stack([r_, g, b], -1); top = np.percentile(lin[good], 99); rgb = 255 * np.clip(lin / max(top, .25), 0, 1) ** (1 / 1.8)
        roof = good & (m > .95); ground = good & (m < .02) & (ndvi < .22) & (ndwi < 0)
        out = {"date": f["properties"]["datetime"][:10], "method": "Sentinel-2, 10 m, dry season. large_roof: pixels wholly inside roofs of 400 m2 and more, so sheds and halls, not houses. "
               "ground: pixels without building, green or water."}
        for name, k in (("large_roof", roof), ("ground", ground)):
            v = rgb[k]
            out.setdefault("pixels", {})[name] = int(len(v))
            if len(v) >= 40: out[name] = kmeans(v[np.random.default_rng(1).choice(len(v), min(len(v), 20000), replace=False)], 4)
        # 30 random buildings (60 m2 and more) against the picture: not green, not water. Control: 300 random points of the town area away from buildings.
        def ok(P):
            x, y = T(P[:, 0], P[:, 1]); c, r = ~tr * (np.asarray(x), np.asarray(y)); c, r = c.astype(int), r.astype(int); q = (c >= 0) & (r >= 0) & (c < W) & (r < H)
            return (ndvi[r[q], c[q]] < .3) & (ndwi[r[q], c[q]] < .0)
        rng = np.random.default_rng(11); inb = pts[(pts[:, 0] > box[0]) & (pts[:, 0] < box[2]) & (pts[:, 1] > box[1]) & (pts[:, 1] < box[3])]
        a = ok(inb[rng.permutation(len(inb))[:30]]); C = np.c_[rng.uniform(box[0], box[2], 4000), rng.uniform(box[1], box[3], 4000)]
        C = C[shapely.contains_xy(area, C[:, 0], C[:, 1])]; far = shapely.STRtree(shapely.points(inb)).query_nearest(shapely.points(C), return_distance=True, all_matches=False)[1] > .00025
        b = ok(C[far][:300]); out["_check"] = [int(a.sum()), len(a), int(b.sum()), len(b)]
        return out
    return None


def main():
    p = argparse.ArgumentParser(); p.add_argument("parts"); p.add_argument("out"); p.add_argument("--worldpop"); p.add_argument("--states"); p.add_argument("--no-pictures", action="store_true")
    o = p.parse_args(); out = Path(o.out); out.mkdir(parents=True, exist_ok=True); files, c = load(Path(o.parts)); order = np.argsort(c["x"]); towns = SEEDS + EXTRA
    R = [area_of(t, towns, c, order) for t in towns]; print("areas done", flush=True)
    # big roofs for the colours
    big = [[] for _ in towns]; tree = shapely.STRtree([r[0] for r in R])
    for f in files:
        t = pq.read_table(f, columns=["x", "y", "area", "wkb"], filters=[("area", ">=", 400)])
        i, j = tree.query(shapely.points(t["x"].to_numpy(), t["y"].to_numpy()), predicate="intersects")
        for k in np.unique(j): big[k] += t["wkb"].take(i[j == k]).to_pylist()
    pop = scale = None
    if o.worldpop:
        import rasterio
        from rasterio.features import geometry_mask
        from rasterio.windows import from_bounds
        pop = rasterio.open(o.worldpop)
        def people(g):
            w = from_bounds(*g.bounds, pop.transform).round_offsets().round_lengths(); a = pop.read(1, window=w).astype("f8")
            a[(a < 0) | ~np.isfinite(a)] = 0; return float(a[geometry_mask([g], a.shape, pop.window_transform(w), invert=True)].sum())
        S = json.loads(Path(o.states).read_text("utf-8"))["features"]
        ap = next(shapely.make_valid(shapely.geometry.shape(f["geometry"])) for f in S if f["properties"].get("id") == "s:28")
        raw = people(ap); scale = STATE_2026 / raw; print("WorldPop state sum", round(raw), "factor", round(scale, 4), flush=True)
    def big_pts(k): i = R[k][2]; i = i[c["area"][i] >= 60]; return np.c_[c["x"][i], c["y"][i]]
    def colours(k):
        if o.no_pictures: return None
        w, s, e, n = R[k][0].bounds; x, y = (w + e) / 2, (s + n) / 2; d = .06; box = [max(w, x - d), max(s, y - d), min(e, x + d), min(n, y + d)]
        try: return palette(box, list(shapely.from_wkb(big[k])) if big[k] else [], big_pts(k), R[k][0])
        except Exception as err: print("no picture:", towns[k]["en"], type(err).__name__, str(err)[:100]); return None
    with ThreadPoolExecutor(3) as ex: pal = list(ex.map(colours, range(len(towns))))
    chk = {t["en"]: q.pop("_check") for t, q in zip(towns, pal) if q}; tot = np.sum(list(chk.values()), 0) if chk else [0] * 4
    print("picture check: buildings on built or bare ground", tot[0], "of", tot[1], "| control points", tot[2], "of", tot[3]); (out.parent / "picture_check.json").write_text(json.dumps(chk, ensure_ascii=False), "utf-8")
    index, feats = [], []
    for t, (geo, km2, idx, X, Y), pl in zip(towns, R, pal):
        a, h, ty, yr = c["area"][idx], c["h"][idx], c["t"][idx], c["yr"][idx]; ok = h > 0; n = len(idx); code = t["id"][2:]
        v = view(t, X, Y, h, a); fl = np.clip(np.round(h[ok & (a >= 25)] / 3.0), 1, 40).astype(int)
        old, new = int((yr == 2016).sum()), int((yr > 2016).sum()); src = ["src:google-buildings-2023", "src:google-buildings-temporal"]
        where = f"within {t['circle_km']} km of the centre" if "circle_km" in t else "in the connected built-up area, not in the municipal limit"
        facts = [{"key": "buildings", "value": n, "unit": "buildings", "as_of": "2023", "kind": "measured", "source": src[0], "note": {"en": f"Buildings seen by satellite {where}"}, "method": None}]
        if old + new > 200 and t.get('mandal') not in UNCLEAR:
            facts.append({"key": "buildings_growth_since_2016", "value": round(100 * new / old, 1), "unit": "percent", "as_of": "2023", "kind": "estimated", "source": src[1],
                          "note": {"en": "Demolished buildings are not counted, so this is a little too high"},
                          "method": "Of the buildings of 2023: those first seen after 2016, divided by those already seen in 2016. Yearly satellite estimates, buildings without a clear first year left out."})
        if len(fl):
            facts.append({"key": "floors_typical", "value": int(np.median(fl)), "unit": "floors", "as_of": "2023", "kind": "estimated", "source": src[0], "note": None, "method": "Median of building height divided by 3.0 m, buildings of 25 m2 and more"})
        if t.get("pop2011"):
            facts.append({"key": "population_2011", "value": t["pop2011"], "unit": "people", "as_of": "2011-03-01", "kind": "official", "source": "src:census-2011", "note": {"en": {
                "municipal": "Municipal body of 2011, without outgrowths", "merged": "Sum of the two municipalities of 2011 that were merged", "census-town": "Census town of 2011 with this name; the municipal body came later",
                "village": "Village of 2011 with this name; the municipal body came later"}[t["basis2011"]]}, "method": None})
        if pop:
            facts.append({"key": "population_builtup_2026", "value": int(round(people(geo) * scale, -2 if n < 60000 else -3)), "unit": "people", "as_of": "2026", "kind": "estimated", "source": "src:worldpop-r2025a",
                          "note": {"en": f"People {where}"},
                          "method": f"WorldPop 2026 grid (100 m) summed over the area, times {scale:.3f} so that the state adds up to the official projection of 53.709 million (src:projection-2036)"})
        known = np.bincount(ty, minlength=12)
        d = {"id": t["id"], "name": {"en": t["en"], "te": t["te"]}, "type": t["type"], "district": t["district"], "at": t["at"], "area_km2": round(km2, 1), "area_kind": "circle" if "circle_km" in t else "built-up",
             "bbox": [round(z, 4) for z in geo.bounds], "view": {"center": v, "zoom": 15.6, "pitch": 62, "bearing": -25}, "facts": facts,
             "floors": {str(k): round(float((fl == k).mean()), 3) for k in range(1, 6)} | {"6+": round(float((fl >= 6).mean()), 3)} if len(fl) else {},
             "tall": int((h >= 18).sum()), "types_known": {TYPES[k]: int(known[k]) for k in range(1, 12) if known[k]}, "types_known_share": round(float(1 - known[0] / max(n, 1)), 3),
             "first_seen": {str(y): int((yr == y).sum()) for y in range(2016, 2024)}, "palette": pl, "sources": src + ["src:osm", "src:sentinel-2"]}
        (out / f"{code}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), "utf-8")
        index.append({k: d[k] for k in ("id", "name", "type", "district", "at", "view", "area_km2", "bbox")} | {"outline": t["id"], "file": f"towns/{code}.json", "buildings": n, "facts": [f for f in facts if f["key"].startswith("population")]})
        feats.append({"type": "Feature", "properties": {"id": t["id"], "buildings": n}, "geometry": shapely.geometry.mapping(geo)})
    rank = lambda d: -max([f["value"] for f in d["facts"]] or [0]); o_ = sorted(range(len(index)), key=lambda i: rank(index[i]))
    (out / "index.json").write_text(json.dumps([index[i] for i in o_], ensure_ascii=False, separators=(",", ":")), "utf-8")
    (out / "areas.geojson").write_text(json.dumps({"type": "FeatureCollection", "note": "Connected built-up areas drawn from building density, not municipal limits", "features": [feats[i] for i in o_]}, separators=(",", ":")), "utf-8")
    for i in o_: d = index[i]; print(f"{d['name']['en']:<28}{d['area_km2']:>7} km2 {d['buildings']:>8} buildings  {[f['value'] for f in d['facts']]}  colours: {bool(pal[i])}")


if __name__ == "__main__":
    main()

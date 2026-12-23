"""Step 5: the list "The biggest changes".

    python -m pipelines.space.change_list candidates MAP.npz SCENES.pickle OUT      largest patches with then and now, 5 km wide
    python -m pipelines.space.change_list write OUT/candidates.json REVIEW.json CHECKED.json DRAFT_ITEMS.json

REVIEW.json is written by a person or helper who looked at every pair: {"12": {"en": "New water, ...", "project": "p:..."}}. What is not in it is
left out. All these files are drafts before the filter: they stay out of the public repository (see change_filter.py)."""
from __future__ import annotations
import json, pickle, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import shapely
from scipy import ndimage
from .change_eye import middle, pair, sheet
from .change_grid import BACK, CELL, ROOT, utm

KINDS = {1: "bare", 2: "water"}         # lost trees failed the check by eye (26 of 40) and are left out
A_DISTRICT, WIDTH, APART = 4, 5000, 4000
METHOD = ("A cell of 120 m counts when at least half of it (water) or three fifths of it (bare or built ground) changed in the yearly 10 m land cover and stayed so, with the old state in 2017, 2018 and 2019 "
          "and the new one in 2023, 2024 and 2025, and when Sentinel-2 pictures from January to March of 2018, 2019, 2025 and 2026 show the same; km2 is the sum of the cells of one connected patch, so it is an estimate.")


def load(path): return json.loads((ROOT / path).read_text(encoding="utf-8"))


def candidates(k, at, each):
    """Largest connected patches per kind; the point is a cell of the patch near its centre of gravity."""
    districts = [(f["properties"]["id"], shapely.make_valid(shapely.from_geojson(json.dumps(f["geometry"])))) for f in load("out/units/districts.geojson")["features"]]
    places = [u for f in sorted((ROOT / "out/units/villages").glob("*.json")) for u in json.loads(f.read_text(encoding="utf-8"))["units"]]
    tree = shapely.STRtree([utm(shapely.Point(u["centre"])) for u in places]); projects = [p for p in load("out/projects/index.json") if p.get("at") and p.get("position") != "district"]
    ptree = shapely.STRtree([utm(shapely.Point(p["at"])) for p in projects]); out = []
    for kind in KINDS:
        m = k == kind; lab, n = ndimage.label(ndimage.binary_dilation(m, np.ones((3, 3))), np.ones((3, 3))); lab[~m] = 0; size = np.bincount(lab.ravel(), minlength=n + 1); size[0] = 0
        count, taken = {}, []
        for i in np.argsort(-size):
            if len(taken) >= each or size[i] < 3: break
            rc = np.argwhere(lab == i); mid = rc[((rc - rc.mean(0)) ** 2).sum(1).argmin()]; p = shapely.Point(middle(mid, at)); lon, lat = BACK.transform(p.x, p.y)
            d = next((d for d, g in districts if g.contains(shapely.Point(lon, lat))), None)
            if d is None or count.get(d, 0) >= A_DISTRICT or any(p.distance(q) < APART for q in taken): continue
            count[d] = count.get(d, 0) + 1; taken.append(p); v = places[tree.nearest(p)]; ext = (np.ptp(rc, 0) + 1) * CELL / 1000
            near = [projects[j] for j in ptree.query(p, "dwithin", 3000)]
            out.append({"n": len(out) + 1, "kind": KINDS[kind], "at": [round(lon, 4), round(lat, 4)], "km2": round(float(size[i]) * CELL ** 2 / 1e6, 1), "km_ns_ew": [round(float(e), 1) for e in ext], "near": v["name"], "district": d, "projects": [(q["id"], q["name"]["en"]) for q in near]})
    return out


if __name__ == "__main__":
    if sys.argv[1] == "candidates":
        z = np.load(sys.argv[2]); at = tuple(int(v) for v in z["at"]); use = pickle.loads(Path(sys.argv[3]).read_bytes()); out = Path(sys.argv[4]); out.mkdir(parents=True, exist_ok=True)
        c = candidates(z["k"], at, 24); (out / "candidates.json").write_text(json.dumps(c, ensure_ascii=False, indent=0), encoding="utf-8")
        with ThreadPoolExecutor(8) as pool: pairs = list(pool.map(lambda i: pair(use, *i["at"], WIDTH, 250, 330, 0), c))
        for s in range(0, len(c), 9): sheet(pairs[s:s + 9], [f'{i["n"]} {i["kind"]} {i["km2"]} km2' for i in c[s:s + 9]], out / f"list{s // 9 + 1}.jpg", 3)
        print(len(c), "candidates")
    else:
        c, review, checked = (json.loads(Path(p).read_text(encoding="utf-8")) for p in sys.argv[2:5]); items = []
        for i in c:
            r = review.get(str(i["n"]))
            if not r: continue
            item = {"id": "", "at": i["at"], "kind": i["kind"], "km2": i["km2"], "text": {"en": r["en"]}, "near": i["near"], "district": i["district"]}
            if r.get("project"): assert r["project"] in [q[0] for q in i["projects"]]; item["project"] = r["project"]
            items.append(item)
        items.sort(key=lambda i: -i["km2"])
        for n, i in enumerate(items, 1): i["id"] = f"c{n}"
        assert len(items) <= 40
        Path(sys.argv[5]).write_text(json.dumps({"as_of": "2026-03", "from": "2018-01", "km2_kind": "estimated", "method": {"en": METHOD}, "sources": ["src:io-lulc", "src:sentinel-2"], "checked": checked, "items": items}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(len(items), "entries")

"""Compare random buildings of every town with outlines from other hands (Overture: OpenStreetMap people, Microsoft).

python pipelines/towns/check.py PARTS_FOLDER AREAS.geojson OUT.json [--n 30]
A square of about 1 km at the town's view point (index.json beside AREAS). 'fits' = an independent outline overlaps at least 30 % of either one.
'open' = no independent outline there: that is NOT an error, only unconfirmed. Outlines that Overture itself took from Google do not count.
"""
import argparse, collections, json, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs, pyarrow.parquet as pq, shapely
p = argparse.ArgumentParser(); p.add_argument("parts"); p.add_argument("areas"); p.add_argument("out"); p.add_argument("--n", type=int, default=30); o = p.parse_args()
idx = json.loads((Path(o.areas).parent / "index.json").read_text("utf-8")); D = .005
box = [(t["view"]["center"][0] - D, t["view"]["center"][1] - D, t["view"]["center"][0] + D, t["view"]["center"][1] + D) for t in idx]
tree = shapely.STRtree([shapely.box(*b) for b in box]); mine = [[] for _ in idx]
for f in sorted(Path(o.parts).glob("*.parquet")):
    if ".years." in f.name: continue
    t = pq.read_table(f, columns=["x", "y", "area", "wkb"], filters=[("area", ">=", 20)])
    i, j = tree.query(shapely.points(t["x"].to_numpy(), t["y"].to_numpy()), predicate="intersects")
    for k in np.unique(j): mine[k] += t["wkb"].take(i[j == k]).to_pylist()
s3 = fs.S3FileSystem(anonymous=True, region="us-west-2")
O = ds.dataset("overturemaps-us-west-2/release/2026-12-16.0/theme=buildings/type=building/", filesystem=s3, format="parquet"); F = pc.field
def look(k):
    w, s, e, n = box[k]
    for a in range(4):
        try: T = O.to_table(columns=["geometry", "sources"], filter=(F("bbox", "xmin") < e) & (F("bbox", "xmax") > w) & (F("bbox", "ymin") < n) & (F("bbox", "ymax") > s)); break
        except OSError:
            if a == 3: raise
            time.sleep(5)
    src = np.array([x[0]["dataset"] for x in T["sources"].to_pylist()], object); ind = np.char.find(src.astype(str), "Google") < 0
    G = shapely.make_valid(shapely.from_wkb(np.array(T["geometry"].to_pylist(), object)))[ind] if len(T) else np.array([], object); S = src[ind] if len(T) else src
    M = shapely.from_wkb(np.array(mine[k], object)); pick = np.random.default_rng(int(idx[k]["id"].split(":")[1]) if idx[k]["id"][2:].isdigit() else 1).permutation(len(M))[:o.n]; fit = 0; by = collections.Counter()
    tr = shapely.STRtree(G)
    for m in M[pick]:
        best = 0; who = None
        for q in tr.query(m, predicate="intersects"):
            v = shapely.area(shapely.intersection(m, G[q])) / min(m.area, G[q].area)
            if v > best: best, who = v, S[q]
        if best >= .3: fit += 1; by[who] += 1
    return {"id": idx[k]["id"], "en": idx[k]["name"]["en"], "checked": len(pick), "fits": fit, "open": len(pick) - fit, "by": dict(by), "independent_outlines": int(len(G)), "ours": len(M)}
with ThreadPoolExecutor(6) as ex: R = list(ex.map(look, range(len(idx))))
Path(o.out).write_text(json.dumps(R, ensure_ascii=False), "utf-8")
for r in R: print(f"{r['en']:<28} fits {r['fits']:>2} of {r['checked']}   ours {r['ours']:>5}  others {r['independent_outlines']:>5} {r['by']}")
print("all:", sum(r["fits"] for r in R), "of", sum(r["checked"] for r in R))

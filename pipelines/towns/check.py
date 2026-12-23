"""Compare random buildings of every town with Microsoft's own outlines (November 2026; other pictures, other program, other company).

python pipelines/towns/check.py PARTS_FOLDER AREAS.geojson OUT.json [--n 30]
Square of about 1 km at the town's view point. 'fits': an outline of Microsoft overlaps at least 30 % of the smaller one of the two.
Both directions: 30 random ones of ours looked up at Microsoft, and 30 random ones of Microsoft looked up in ours. Buildings from 20 m2.
"""
import argparse, csv, gzip, io, json, math, re, time, urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pyarrow.parquet as pq, shapely

LINKS = "https://minedbuildings.z5.web.core.windows.net/global-buildings/dataset-links.csv"
D = .005


def get(url):
    for k in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bharat-atlas-build/0.1"}), timeout=120).read()
        except Exception:
            if k == 3: raise
            time.sleep(5 * (k + 1))


def qk(lon, lat, z=9):
    x = int((lon + 180) / 360 * 2**z); y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2**z)
    return "".join(str(((x >> i) & 1) + 2 * ((y >> i) & 1)) for i in range(z - 1, -1, -1))


def one(job):
    url, boxes = job; out = [[] for _ in boxes]; first = re.compile(rb'"coordinates"\s*:\s*\[+\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)')
    for line in io.BufferedReader(gzip.GzipFile(fileobj=io.BytesIO(get(url)))):
        m = first.search(line)
        if not m: continue
        x, y = float(m[1]), float(m[2])
        for i, (w, s, e, n) in enumerate(boxes):
            if w <= x <= e and s <= y <= n:
                g = json.loads(line); g = g.get("geometry", g); out[i].append(shapely.to_wkb(shapely.geometry.shape(g)))
    return out


def share(A, B, n, rng):
    """How many of n random A have a partner in B."""
    if not len(A) or not len(B): return 0, min(n, len(A))
    t = shapely.STRtree(B); pick = rng.permutation(len(A))[:n]; fit = 0
    for a in A[pick]:
        fit += any(shapely.area(shapely.intersection(a, B[q])) >= .3 * min(a.area, B[q].area) for q in t.query(a, predicate="intersects"))
    return fit, len(pick)


def main():
    p = argparse.ArgumentParser(); p.add_argument("parts"); p.add_argument("areas"); p.add_argument("out"); p.add_argument("--n", type=int, default=30); o = p.parse_args()
    idx = json.loads((Path(o.areas).parent / "index.json").read_text("utf-8")); c = [t["view"]["center"] for t in idx]
    box = [(x - D, y - D, x + D, y + D) for x, y in c]; tree = shapely.STRtree([shapely.box(*b) for b in box]); mine = [[] for _ in idx]
    for f in sorted(Path(o.parts).glob("*.parquet")):
        if ".years." in f.name: continue
        t = pq.read_table(f, columns=["x", "y", "wkb"], filters=[("area", ">=", 20)])
        i, j = tree.query(shapely.points(t["x"].to_numpy(), t["y"].to_numpy()), predicate="intersects")
        for k in np.unique(j): mine[k] += t["wkb"].take(i[j == k]).to_pylist()
    links = {}
    for r in csv.DictReader(io.StringIO(get(LINKS).decode())):
        if r["Location"] == "India": links.setdefault(r["QuadKey"].zfill(9), []).append(r["Url"])
    need = {}
    for k, b in enumerate(box):
        for q in {qk(b[a], b[d]) for a in (0, 2) for d in (1, 3)}: need.setdefault(q, []).append(k)
    jobs = [(u, [box[k] for k in ks], ks) for q, ks in need.items() for u in links.get(q, [])]; ms = [[] for _ in idx]
    print("files of Microsoft:", len(jobs), "for", len(need), "squares", flush=True)
    with ProcessPoolExecutor(4) as ex:
        for (_, _, ks), got in zip(jobs, ex.map(one, [j[:2] for j in jobs])):
            for k, g in zip(ks, got): ms[k] += g
    R = []
    for t, a, b in zip(idx, mine, ms):
        a, b = (shapely.make_valid(shapely.from_wkb(np.array(v, object))) if v else np.array([], object) for v in (a, b))
        b = b[shapely.area(b) * 111_320 * 110_640 * .96 >= 20] if len(b) else b; rng = np.random.default_rng(7)
        f1, n1 = share(a, b, o.n, rng); f2, n2 = share(b, a, o.n, rng)
        R.append({"id": t["id"], "en": t["name"]["en"], "ours_checked": n1, "ours_fit": f1, "theirs_checked": n2, "theirs_fit": f2, "ours": len(a), "theirs": len(b)})
        print(f"{t['name']['en']:<28} ours {f1:>2}/{n1}   theirs {f2:>2}/{n2}   counts {len(a):>5} {len(b):>5}")
    Path(o.out).write_text(json.dumps(R, ensure_ascii=False), "utf-8")
    for w in ("ours", "theirs"): print("all", w, sum(r[w + "_fit"] for r in R), "of", sum(r[w + "_checked"] for r in R))


if __name__ == "__main__":
    main()

"""Counts per district: python pipelines/buildings/counts.py OUT.json PART.parquet [...] --years FOLDER"""
import argparse, json
from collections import defaultdict
from pathlib import Path
import numpy as np, pyarrow.parquet as pq
p = argparse.ArgumentParser(); p.add_argument("out"); p.add_argument("parts", nargs="+"); p.add_argument("--years")
o = p.parse_args(); D = defaultdict(lambda: {"n": 0, "area_m2": 0.0, "est": 0, "types": [0] * 12, "years": defaultdict(int)}); total = 0
for part in o.parts:
    t = pq.read_table(part, columns=["d", "area", "h", "t"]); total += len(t)
    d = np.array([v or "-" for v in t["d"].to_pylist()], object); y = pq.read_table(Path(o.years) / Path(part).name)["y"].to_numpy()
    area, h, ty = (t[c].to_numpy() for c in ("area", "h", "t"))
    for k in np.unique(d.astype(str)):
        i = d == k; r = D[k]; r["n"] += int(i.sum()); r["area_m2"] += float(area[i].sum()); r["est"] += int((h[i] <= 0).sum())
        r["types"] = (np.array(r["types"]) + np.bincount(ty[i], minlength=12)).tolist()
        for a, b in zip(*np.unique(y[i], return_counts=True)): r["years"][int(a)] += int(b)
for r in D.values(): r["area_m2"] = round(r["area_m2"])
assert sum(r["n"] for r in D.values()) == total
Path(o.out).write_text(json.dumps({"total": total, "districts": D}, ensure_ascii=False, separators=(",", ":")), "utf-8")
print("total", total, "| no district:", D["-"]["n"] if "-" in D else 0)
for k in sorted(D): print(f"{D[k]['n']:>9}  {k}")

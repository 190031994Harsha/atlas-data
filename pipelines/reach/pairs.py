"""Pairs for the check against other routers and bus times: pipelines/reach/check_pairs.json.

    PYTHONPATH=.:pipelines/travel python pipelines/reach/pairs.py
40 villages drawn by chance (seed 23122026): to their government hospital (20), their station (10), their mandal seat (10); then five town pairs with a bus time in out/travel/bus.json.
"""
import json, random
from pathlib import Path
import numpy as np
from pipelines.reach.minutes import ROOT, Roads

raw = json.loads((ROOT / "work/reach/raw.json").read_text("utf-8")); z = np.load(ROOT / "work/reach/raw.npz")
rng = random.Random(23122026); rows = raw["rows"]; out = []
pool = [i for i, r in enumerate(rows) if r["id"][0] == "v" and r["known"]]
for kind, n in (("care", 20), ("station", 10), ("seat", 10)):
    ok = [i for i in pool if np.isfinite(z[f"{kind}.sec"][i]) and z[f"{kind}.len"][i] > 2000]
    for i in rng.sample(ok, n):
        goal = raw["seat"][rows[i]["m"]] if kind == "seat" else raw["kinds"][kind][z[f"{kind}.goal"][i]][:2]
        out.append({"what": kind, "id": rows[i]["id"], "from": rows[i]["at"], "to": goal, "km": round(float(z[f"{kind}.len"][i]) / 1000, 1), "min": round(float(z[f"{kind}.sec"][i]) / 60, 1)})
bus = json.loads((ROOT / "out/travel/bus.json").read_text("utf-8"))
R = Roads(ROOT / "work/reach/graph.npz")
for t in [t for t in bus["items"] if set(t["names"]) in ({"Srikakulam", "Visakhapatnam"}, {"Nellore", "Tirupati"}, {"Vijayawada", "Machilipatnam"}, {"Kakinada", "Eluru"}, {"Kurnool", "Anantapur"})][:5]:
    s, l, *_ = R.ask(R.snap([t["from"]]), R.spread(np.array([t["to"]])), None)
    out.append({"what": "bus", "id": " to ".join(t["names"]), "from": t["from"], "to": t["to"], "km": round(float(l[0]) / 1000, 1), "min": round(float(s[0]) / 60, 1), "bus_quickest": round(t["quick"] / 60), "bus_middle": round(t["median"] / 60)})
(Path(__file__).parent / "check_pairs.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), "utf-8"); print(len(out), "pairs")
for r in out[-6:]: print(r)

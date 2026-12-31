"""How much the towns hold.   python pipelines/towns/cities/count.py"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = []
for slug in json.loads((HERE / "towns.json").read_text()):
    if not (HERE / f"{slug}.json").exists(): continue
    d = json.loads((HERE / f"{slug}.json").read_text("utf-8"))
    rows.append((slug, *(len(d.get(k, [])) for k in ("places", "quarters", "tall", "facts", "projects", "tour", "pages")), sum("te" in p for p in d["places"]), sum(bool(p.get("checked_by")) for p in d["places"]), int(bool(d.get("ride")))))
print("town, places, quarters, tall, facts, projects, tour, pages, places with a Telugu name, places checked (second wave), ride")
for r in (*rows, ("together", *(sum(c) for c in list(zip(*rows))[1:]))): print(*r, sep=", ")

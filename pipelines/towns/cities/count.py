"""How much the 27 towns hold.   python pipelines/towns/cities/count.py"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = []
for slug in json.loads((HERE / "towns.json").read_text()):
    d = json.loads((HERE / f"{slug}.json").read_text("utf-8"))
    rows.append((slug, *(len(d.get(k, [])) for k in ("places", "quarters", "tall", "facts", "projects", "tour", "pages")), sum("te" in p for p in d["places"])))
print("town, places, quarters, tall, facts, projects, tour, pages, places with a Telugu name")
for r in (*rows, ("together", *(sum(c) for c in list(zip(*rows))[1:]))): print(*r, sep=", ")

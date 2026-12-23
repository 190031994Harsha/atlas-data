"""Puts a new reading of the reports (output of mospi.py) into data/mospi_ap.json and data/mospi_india.json; the rows and their hand-made choice stay.

python pipelines/projects/mospi_join.py LATE.json
series: [month, percent, spent, date promised in that report (revised, else original), cost (revised, else original)]
"""
import json, sys
from pathlib import Path

D = Path(__file__).parent / "data"
late = {m: {r["code"]: r for r in rows} for m, rows in json.loads(Path(sys.argv[1]).read_text("utf-8")).items()}
last = max(late)
FIELDS = ("approved", "doc", "start", "doc_revised", "cost", "cost_revised", "spent", "percent", "page")
for name in ("mospi_ap.json", "mospi_india.json"):
    rows, changed = json.loads((D / name).read_text("utf-8")), []
    for r in rows:
        n = late[last][r["code"]]
        for k in FIELDS:
            if k in r and r[k] != n[k] and not (k == "cost_revised" and n[k] is None):
                changed.append((r["code"], k, r[k], n[k]))
                r[k] = n[k]
        if "series" in r:
            s = [[m, x["percent"], x["spent"], x["doc_revised"] or x["doc"], x["cost_revised"] or x["cost"]] for m in sorted(late) if (x := late[m].get(r["code"]))]
            changed += [(r["code"], "series", a, b) for a, b in zip(r["series"], s) if a != b] if len(s) == len(r["series"]) else [(r["code"], "length", len(r["series"]), len(s))]
            r["series"] = s
    (D / name).write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(name, len(rows), "rows,", len(changed), "values changed; other than the date of July 2025:", [c for c in changed if not (c[1] == "series" and c[2][0] == "2025-07" and c[2][:3] + c[2][4:] == c[3][:3] + c[3][4:])])

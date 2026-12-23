"""First promised dates that the MoSPI reports give, oldest report of each date.   python pipelines/projects/mospi_first.py EARLY.json LEGACY.json [LATE.json]

EARLY: output of mospi_early.py. LATE: output of mospi.py. LEGACY: {code: [old code]} from the reports of February to May 2026, which print both codes.
Writes data/first_costs.json: {code: {crore, report, page}} and data/first_dates.json: {code: [{first, report, page, odd?}]}. `odd`: less than a year after the approval in the same report; shown as another view, not used as the first date.
"""
import json, sys
from pathlib import Path

D = Path(__file__).parent / "data"
# The reports print a wrong old code for these; name, kilometres and cost point to another row (read by hand, 23 December 2026).
RIGHT = {"617984": "N24001955", "617985": "N24001939", "617986": "N24002146", "617991": "N24000931", "618718": "N24002215", "618920": "N24002217", "619160": "N24002103"}
early, legacy = (json.loads(Path(p).read_text("utf-8")) for p in sys.argv[1:3])
later = json.loads(Path(sys.argv[3]).read_text("utf-8")) if len(sys.argv) > 3 else {}
old = {c: k for k, v in legacy.items() for c in v} | {c: k for k, c in RIGHT.items()}
old = {c: k for c, k in old.items() if k not in RIGHT or RIGHT[k] == c}
mine = {r["code"] for r in json.loads((D / "mospi_ap.json").read_text("utf-8"))}
number = lambda d: int(d[:4]) * 12 + int(d[5:])  # noqa: E731
out = {}
for month, rows in sorted((early | later).items()):
    for r in rows:
        code = old.get(r["code"]) if month in early else r["code"]
        if code not in mine or not r["doc"] or r["doc"] in {x["first"] for x in out.get(code, [])}:
            continue
        odd = r["approved"] and number(r["doc"]) - number(r["approved"]) < 12
        out.setdefault(code, []).append({"first": r["doc"], "report": month, "page": r["page"], **({"odd": True} if odd else {})})
(D / "first_dates.json").write_text(json.dumps(dict(sorted(out.items())), separators=(",", ":")) + "\n", "utf-8")
print(len(out), "projects,", sum(len(v) > 1 for v in out.values()), "with more than one first date, odd:", [k for k, v in out.items() if any("odd" in x for x in v)])
costs = {}  # original cost in the oldest report that has the project
for month, rows in sorted(early.items()):
    for r in rows:
        code = old.get(r["code"])
        if code in mine and r["cost"]:
            costs.setdefault(code, {"crore": r["cost"], "report": month, "page": r["page"]})
(D / "first_costs.json").write_text(json.dumps(dict(sorted(costs.items())), separators=(",", ":")) + "\n", "utf-8")
from collections import Counter  # noqa: E402
print("reports", Counter(x["report"] for v in out.values() for x in v))

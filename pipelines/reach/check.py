"""Reads the answers of ask_routers.py (branch try/reach-check) and writes check.json: middle differences and the worst five.

    python pipelines/reach/check.py answers.json
Pairs are asked with the positions of that day; our own minutes come from the same file.
"""
import json, statistics as st, sys
from pathlib import Path
rows = json.load(open(sys.argv[1], encoding="utf-8")); pairs = [r for r in rows if r["what"] != "bus"]; bus = [r for r in rows if r["what"] == "bus"]
out = {"asked": "2026-12-23", "pairs": len(pairs)}
for name in ("valhalla", "osrm"):
    ok = [r for r in pairs if name in r]
    km = [abs(r["km"] / r[name][0] - 1) * 100 for r in ok if r[name][0] > 0]; t = [r["min"] / r[name][1] for r in ok if r[name][1] > 0]
    out[name] = {"answers": len(ok), "km_middle_difference_percent": round(st.median(km), 1), "km_within_10_percent": sum(k <= 10 for k in km), "our_time_share_of_theirs": round(st.median(t), 2)}
worst = sorted((r for r in pairs if "valhalla" in r), key=lambda r: -abs(r["km"] / max(r["valhalla"][0], .1) - 1))[:5]
out["worst"] = [{k: r.get(k) for k in ("what", "id", "km", "min", "valhalla", "osrm")} for r in worst]
out["bus"] = [{k: r[k] for k in ("id", "km", "min", "bus_quickest", "bus_middle")} for r in bus]
out["our_time_share_of_quickest_bus"] = round(st.median(r["min"] / r["bus_quickest"] for r in bus), 2)
(Path(__file__).parent / "check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), "utf-8"); print(json.dumps(out, ensure_ascii=False, indent=1))

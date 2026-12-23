"""out/travel/bus.json: scheduled bus times between the towns of the test routes, single figures from the community timetable of the state bus company.
    python pipelines/travel/bus.py work/gtfs/gtfs.json out/travel"""
import json, sys
from pathlib import Path
R = {(a, b): ([x1, y1], [x2, y2]) for a, b, x1, y1, x2, y2 in json.loads((Path(__file__).parent / "routes20.json").read_text())}
rows = [{"from": R[r["from"], r["to"]][0], "to": R[r["from"], r["to"]][1], "names": [r["from"], r["to"]], "trips": r["trips"], "quick": r["quick"], "median": round(r["median"])}
        for r in json.loads(Path(sys.argv[1]).read_text())["rows"] if r["trips"] >= 10 and r["median"] < 86400]       # fewer trips say too little; the slowest value of the feed can be 33 hours and is not used
(Path(sys.argv[2]) / "bus.json").write_text(json.dumps({"source": "src:apsrtc-gtfs", "as_of": "2026-08-30", "until": "2026-09-30", "kind": "reported", "url": "https://mobilitydatabase.org/feeds/gtfs/mdb-3050", "items": rows}, ensure_ascii=False, separators=(",", ":")), "utf-8")
print(len(rows), "pairs")

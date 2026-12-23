"""Published bus times for the check of our speeds: the community timetable of the state bus company (Mobility Database feed mdb-3050).
The feed names no licence, so nothing of it is kept or published: only the median time of the test routes, as single figures with a link."""
import csv, io, json, re, statistics as st, urllib.request, zipfile
from collections import defaultdict
from pathlib import Path
OUT = Path("work/out")
z = None
for url in ("https://files.mobilitydatabase.org/mdb-3050/latest.zip", "https://storage.googleapis.com/storage/v1/b/mdb-latest/o/in-andhra-pradesh-gtfs-3050.zip?alt=media"):
    try:
        z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bharat-atlas-travel/0.1"}), timeout=120).read())); print("got", url); break
    except Exception as e:  # noqa: BLE001
        print(url, e)
rd = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8-sig"))
print(z.namelist()); info = {}
for n in ("agency.txt", "feed_info.txt", "calendar.txt"):
    if n in z.namelist(): info[n] = [dict(r) for _, r in zip(range(3), rd(n))]
stops = {s["stop_id"]: (s["stop_name"], float(s["stop_lon"]), float(s["stop_lat"])) for s in rd("stops.txt")}
print(len(stops), "stops", list(stops.values())[:5])
R = json.load(open("pipelines/travel/routes20.json")); near = defaultdict(set)
for i, (a, b, x1, y1, x2, y2) in enumerate(R):
    for end, (x, y) in enumerate(((x1, y1), (x2, y2))):
        for s, (_, lo, la) in stops.items():
            if abs(lo - x) < 0.045 and abs(la - y) < 0.045: near[s].add((i, end))
sec = lambda t: sum(int(v) * m for v, m in zip(t.split(":"), (3600, 60, 1))) if t else None
trips = defaultdict(list)
for r in rd("stop_times.txt"):
    if r["stop_id"] in near: trips[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"], sec(r["arrival_time"]), sec(r["departure_time"])))
dur = defaultdict(list)
for t in trips.values():
    t.sort(); seen = {}
    ends = defaultdict(dict)
    for _, s, a, d in t:
        for i, e in near[s]:
            ends[i].setdefault(e, []).append((a, d))
    for i, e in ends.items():
        if 0 in e and 1 in e:
            if e[0][0][1] is not None and e[1][0][0] is not None and e[1][0][0] > e[0][0][1]: dur[i].append(e[1][0][0] - e[0][-1][1])
            elif e[1][-1][1] is not None and e[0][0][0] is not None: dur[i].append(e[0][0][0] - e[1][-1][1])
rows = [{"from": R[i][0], "to": R[i][1], "trips": len([x for x in v if x > 0]), "quick": min((x for x in v if x > 0), default=None), "median": st.median([x for x in v if x > 0] or [0]), "slow": max(v)} for i, v in sorted(dur.items())]
for r in rows: print(r)
(OUT / "gtfs.json").write_text(json.dumps({"info": info, "rows": rows}, indent=1))

"""Run once by hand: find the model cell of each river and its usual yearly peak. Writes river_points.json.
python -m pipelines.live.river_setup OUT.json [site ...]

1. In a square of 9 x 9 model cells (0.05 degrees) around each place the cell with the largest flow is the river.
2. Peak of July to November for each year 2003 to 2022; `peak2` = median of the 20 peaks (reached about every second year),
   `peak5` = the value reached about every fifth year (80th percentile). Our own estimate from the model, not an official flood level."""
import json, statistics, sys, time
from pathlib import Path
from .common import fetch_json

SITES = [  # id, river en, te, place en, te, lon, lat
    ("krishna-srisailam", "Krishna", "కృష్ణా", "Srisailam", "శ్రీశైలం", 78.90, 16.09),
    ("krishna-nagarjunasagar", "Krishna", "కృష్ణా", "Nagarjuna Sagar", "నాగార్జున సాగర్", 79.31, 16.58),
    ("krishna-vijayawada", "Krishna", "కృష్ణా", "Vijayawada", "విజయవాడ", 80.61, 16.51),
    ("godavari-polavaram", "Godavari", "గోదావరి", "Polavaram", "పోలవరం", 81.65, 17.26),
    ("godavari-rajamahendravaram", "Godavari", "గోదావరి", "Rajamahendravaram", "రాజమహేంద్రవరం", 81.77, 16.98),
    ("penna-kadapa", "Penna", "పెన్నా", "Chennur near Kadapa", "కడప దగ్గర చెన్నూరు", 78.80, 14.57),
    ("penna-somasila", "Penna", "పెన్నా", "Somasila", "సోమశిల", 79.30, 14.49),
    ("penna-nellore", "Penna", "పెన్నా", "Nellore", "నెల్లూరు", 79.98, 14.47),
    ("vamsadhara-gotta", "Vamsadhara", "వంశధార", "Gotta", "గొట్టా", 83.97, 18.69),
    ("vamsadhara-kalingapatnam", "Vamsadhara", "వంశధార", "Kalingapatnam", "కళింగపట్నం", 84.10, 18.35),
    ("nagavali-thotapalli", "Nagavali", "నాగావళి", "Thotapalli", "తోటపల్లి", 83.50, 18.79),
    ("nagavali-srikakulam", "Nagavali", "నాగావళి", "Srikakulam", "శ్రీకాకుళం", 83.90, 18.30),
]
# Chosen by hand from the printed list, because the largest cell in the square belongs to the neighbouring river or lies below a confluence.
FIXED = {"vamsadhara-kalingapatnam": (84.075, 18.325), "nagavali-thotapalli": (83.475, 18.725)}
API = "https://flood-api.open-meteo.com/v1/flood?daily=river_discharge&latitude={}&longitude={}"


def ask(points, more):
    url = API.format(",".join(f"{y:.3f}" for _, y in points), ",".join(f"{x:.3f}" for x, _ in points)) + more
    d = fetch_json(url, timeout=30, limit=20_000_000, tries=4, pause=2)
    return d if isinstance(d, list) else [d]


def main(out: str, only: list[str]) -> None:
    global SITES
    SITES = [s for s in SITES if not only or s[0] in only]; cells = {}
    for sid, *_, x, y in SITES:
        if sid in FIXED:
            cells[sid] = (None, *FIXED[sid]); continue
        x0, y0 = int(x / 0.05) * 0.05 + 0.025, int(y / 0.05) * 0.05 + 0.025
        grid = [(x0 + i * 0.05, y0 + j * 0.05) for i in range(-4, 5) for j in range(-4, 5)]
        got = ask(grid, "&start_date=2022-08-01&end_date=2022-08-14")
        rows = sorted(((statistics.fmean(v for v in d["daily"]["river_discharge"] if v is not None), round(gx, 3), round(gy, 3))
                       for (gx, gy), d in zip(grid, got) if any(v is not None for v in d["daily"]["river_discharge"])), reverse=True)
        # Along a river many cells carry nearly the same water: take the closest of those with at least 90 percent of the largest.
        near = min((r for r in rows if r[0] >= 0.9 * rows[0][0]), key=lambda r: (r[1] - x) ** 2 + (r[2] - y) ** 2)
        cells[sid] = near
        print(sid, "chosen", near, "| five largest", rows[:5], flush=True)
        time.sleep(4)
    peaks = {s[0]: [] for s in SITES}
    for year in range(2003, 2023):
        got = ask([cells[s[0]][1:] for s in SITES], f"&start_date={year}-07-01&end_date={year}-11-30")
        for s, d in zip(SITES, got):
            peaks[s[0]].append(max(v for v in d["daily"]["river_discharge"] if v is not None))
        print(year, flush=True); time.sleep(3)
    result = []
    for sid, ren, rte, pen, pte, x, y in SITES:
        p = sorted(peaks[sid])
        result.append({"id": sid, "river": {"en": ren, "te": rte}, "place": {"en": pen, "te": pte}, "at": [x, y], "cell": list(cells[sid][1:]),
                       "peak2": round(statistics.median(p)), "peak5": round((p[15] + p[16]) / 2)})
        print(sid, result[-1]["peak2"], result[-1]["peak5"], [round(v) for v in peaks[sid]], flush=True)
    Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])

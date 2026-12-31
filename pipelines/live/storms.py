"""Look back: past cyclones with the track as it was recorded and the forecasts as they were published then.

python -I is not possible for a package, so run it from the root of the repository, with the folder of the raw files outside of it:
    python -m pipelines.live.storms FOLDER_IBTRACS FOLDER_EPISODES      -> out/live/storms/*.json

FOLDER_IBTRACS/ibtracs.csv: rows of IBTrACS v04r01 for the storms below.  FOLDER_EPISODES/<slug>-NN.json: geometry of GDACS, one file per episode:
    https://www.gdacs.org/gdacsapi/api/polygons/getgeometry?eventtype=TC&eventid=EVENT&episodeid=NN
No deaths, no damage, no own forecast, no filling of gaps: an episode that GDACS does not give any more is listed in `missing`."""
from __future__ import annotations
import csv, json, sys
from pathlib import Path
from .common import ROOT, iso
from .feeds.cyclones import _time, closest, parse_geometry, towns

OUT = ROOT / "out/live/storms"
# file, id, name (Telugu only where the spelling is sure), IBTrACS id, GDACS event, number of episodes
STORMS = [("arnab", "arnab-2026", {"en": "Arnab"}, "2026299N16089", 1001345, 10), ("murasu", "murasu-2026", {"en": "Murasu"}, "2026305N12087", 1001346, 10),
          ("montha", "montha-2025", {"en": "Montha", "te": "మొంథా"}, "2025298N11089", 1001232, 11)]
MOST = 60_000  # bytes
# Cones and wind areas are drawings of GDACS. Its pages (read on 31 December 2026) name no licence for copying them, so the stored files hold only positions and
# times, which are facts. Set this to True when the permission is there, and run the program again.
SHAPES = False


def real_track(rows: list[dict]) -> tuple[list, bool]:
    """Positions and one-minute wind of the US agencies. Only what was reported (first letter O), not what IBTrACS interpolated between (P)."""
    out = []
    for r in rows:
        if not r["IFLAG"].startswith("O") or not r["USA_LAT"].strip():
            continue
        p = {"time": iso(_time(r["ISO_TIME"].replace(" ", "T"))), "at": [round(float(r["USA_LON"]), 2), round(float(r["USA_LAT"]), 2)]}
        if r["USA_WIND"].strip():
            p["kmh"] = round(int(r["USA_WIND"]) * 1.852)
        if r["NEWDELHI_WIND"].strip():
            p["imd_kmh"] = round(int(r["NEWDELHI_WIND"]) * 1.852)
        out.append(p)
    return out, any(r["TRACK_TYPE"] == "PROVISIONAL" for r in rows)


def forecast(number: int, data: dict) -> dict:
    g = parse_geometry(data); ahead = [p for p in g["points"] if p["time"] >= g["known_until"]]
    return {"episode": number, "known_until": g["known_until"], "points": g["points"], "cone": g["cone"] if SHAPES else None, "areas": g["areas"] if SHAPES else [], "nearest": closest(ahead), "towns": towns(ahead)}


def build(slug: str, storm: str, name: dict, sid: str, event: int, episodes: int, rows: list[dict], folder: Path) -> dict:
    track, provisional = real_track([r for r in rows if r["SID"] == sid]); forecasts, missing = [], []
    for n in range(1, episodes + 1):
        path = folder / f"{slug}-{n:02}.json"
        if path.exists():
            forecasts.append(forecast(n, json.loads(path.read_text("utf-8"))))
        else:
            missing.append(n)
    return {"id": storm, "name": name, "from": track[0]["time"], "to": track[-1]["time"], "provisional": provisional, "track": track, "nearest": closest(track), "towns": towns(track),
            "forecasts": forecasts, "missing": missing, "issued": "unknown", "shapes": SHAPES,  # the files tell until when positions were known, not when they were published
            "track_source": "src:ibtracs", "forecast_source": "src:gdacs", "sources": ["src:ibtracs", "src:gdacs", "src:jtwc"],
            "url": f"https://www.gdacs.org/report.aspx?eventtype=TC&eventid={event}"}


def main(tracks: str, episodes: str) -> None:
    with (Path(tracks) / "ibtracs.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    OUT.mkdir(parents=True, exist_ok=True); index = []
    for s in STORMS:
        d = build(*s, rows, Path(episodes)); text = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
        if len(text.encode()) > MOST:
            raise SystemExit(f"{d['id']}: {len(text.encode())} bytes, limit {MOST}")
        (OUT / f"{d['id']}.json").write_text(text + "\n", "utf-8"); index.append({k: d[k] for k in ("id", "name", "from", "to", "provisional")})
        print(d["id"], len(text.encode()), "bytes;", len(d["track"]), "positions;", len(d["forecasts"]), "forecasts; missing", d["missing"])
    (OUT / "index.json").write_text(json.dumps({"storms": index, "sources": ["src:ibtracs", "src:gdacs", "src:jtwc"]}, ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:3])

"""One small file for each district: help places inside it and 25 km around it.

    PYTHONPATH=. python pipelines/safety/districts.py points.json       (points.json from job_osm.py)
"""
import json, re, sys
from pathlib import Path
import shapely
from shapely.geometry import shape
from shapely.ops import transform
from pipelines.common.no_label import NoLabel
from pipelines.safety.common import KM_LAT, KM_LON, ROOT

RIM_KM = 25
LISTS = ("hospital_emergency", "hospital", "police", "fire", "shelter")
PLANT = re.compile(r"\b(?:NCTPS|NTPC|thermal|refinery|steel plant|airport|port trust)\b", re.I)            # fire stations of a works, not of the public
NO_STATION = re.compile(r"\b(?:superintendent|commissioner|commissionerate|quarters?|academy|training|club|ground|canteen|welfare|office|dsp|sp|dig|railway|rpf|traffic|parade|crime|cid|acb|excise|mess|"
                        r"petrol|hostel|kalyana\w*|control room)\b|చెక్ ?పోస్ట్|\bcheck ?post\b", re.I)      # offices and barracks: nobody takes an emergency there


def main(points: str) -> None:
    rules, raw = NoLabel(), json.loads(Path(points).read_text("utf-8"))
    along = {k: json.loads((ROOT / f"out/travel/along/{k}.json").read_text("utf-8")) for k in ("hospital", "police")}
    all_ = {k: [] for k in LISTS}
    for lon, lat, en, te, detail in along["hospital"]["items"]:
        all_["hospital_emergency" if "emergency" in detail.split(";") else "hospital"].append([lon, lat, en, te])
    left = [r for r in along["police"]["items"] if NO_STATION.search(r[2]) and not re.search(r"police station|\bPS\b", r[2], re.I)]
    all_["police"] = [r[:4] for r in along["police"]["items"] if r not in left]
    all_["fire"] = [r for r in raw["fire"] if not PLANT.search(r[2])]
    all_["shelter"] = raw["shelter"]
    print("police rows left out (offices, quarters, traffic, railway):", len(left)); print(sorted({r[2] for r in left}))
    for k in LISTS:
        all_[k] = [r for r in all_[k] if rules.name_ok(r[2]) and rules.name_ok(r[3])]
    as_of = min(raw["as_of"], *(a["as_of"] for a in along.values()))
    folder = ROOT / "out/safety/district"; folder.mkdir(parents=True, exist_ok=True)
    flat = lambda g: transform(lambda x, y, z=None: (x * KM_LON, y * KM_LAT), g)
    n, table = 0, []
    for f in json.loads((ROOT / "out/units/districts.geojson").read_text("utf-8"))["features"]:
        uid = f["properties"].get("id") or f["id"]
        inside = flat(shapely.make_valid(shape(f["geometry"]))); area = inside.buffer(RIM_KM); shapely.prepare(area); shapely.prepare(inside)
        doc = {"id": uid, "as_of": as_of, "source": "src:osm", "rim_km": RIM_KM, "fields": ["lon", "lat", "en", "te"]}
        for k in LISTS:
            doc[k] = sorted(r for r in all_[k] if shapely.contains_xy(area, r[0] * KM_LON, r[1] * KM_LAT))
        own = [sum(shapely.contains_xy(inside, r[0] * KM_LON, r[1] * KM_LAT) for r in doc[k]) for k in LISTS]
        file = folder / f"{uid[2:]}.json"; file.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), "utf-8")
        table.append(f'{uid} {f["properties"].get("en")}: ' + ", ".join(f"{k} {len(doc[k])} ({o} inside)" for k, o in zip(LISTS, own)) + f", {file.stat().st_size} bytes"); n += 1
    print("\n".join(table)); print(n, "districts;", {k: len(v) for k, v in all_.items()})


if __name__ == "__main__":
    main(sys.argv[1])

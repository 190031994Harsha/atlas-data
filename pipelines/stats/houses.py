"""Houses by year for Numbers: out/towns/houses/*.json -> out/stats/extra/houses.json and houses/<district code>.json

python pipelines/stats/houses.py          needs nothing but the published files
Counts of buildings by the year in which they were first seen in satellite pictures (builder `buildings`). No change is given where the first year is not
trustworthy (`no_change`), where more than 40 % of the buildings have no clear year, or where fewer than 50 buildings stood in 2016.
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "out"
SRC, DST = OUT / "towns/houses", OUT / "stats/extra"


# In `towns/houses/mandals.json` all buildings of a town count in ONE mandal. Where the town spreads over several mandals (it has more people than that
# mandal, or the neighbours have no row) the figures of these mandals are wrong, so they are left out; the town and the villages have their own rows.
SPLIT = {"Anantapur Rural", "Anantapur Urban", "Badvel", "Gopavaram", "Kadapa", "Chinthakommadinne", "Guntur East", "Guntur West", "Mangalagiri", "Tadepalle", "Tadepalli", "Kakinada Rural", "Kakinada Urban",
         "Kallur", "Kurnool Rural", "Kurnool Urban", "Nellore Rural", "Nellore Urban", "Rajamahendravaram Rural", "Rajamahendravaram Urban", "Srikakulam", "Etcherla", "Tirupati Rural", "Tirupati Urban",
         "Vijayawada Central", "Vijayawada East", "Vijayawada North", "Vijayawada West", "Vijayawada Rural", "Bheemunipatnam", "Pendurthi", "Visakhapatnam Rural", "Gajuwaka", "Pedagantyada", "Gopalapatnam", "Mulagada",
         "Seethammadhara", "Maharanipeta", "Anakapalle", "Anakapalli", "Parawada", "Vizianagaram Rural", "Vizianagaram Urban", "Atmakur", "Rampachodavaram"}


def table(name):
    d = json.loads((SRC / name).read_text("utf-8"))
    out = {u["id"] for u in json.loads((OUT / "units/mandals.json").read_text("utf-8"))["units"] if u["name"]["en"] in SPLIT}
    units, values = [], []
    for row in d["rows"]:
        r = dict(zip(d["columns"], row))
        if r["id"] in out:
            continue
        ok = not r["no_change"] and r["share_no_year"] <= .4 and r["b2016"] >= 50
        units.append(r["id"])
        values.append([r["b2023"], round(100 * (r["b2023"] - r["b2016"]) / r["b2016"], 1) if ok else None])
    return {"metrics": ["buildings_2023", "buildings_change"], "units": units, "values": values}


LEVELS = ["district", "mandal", "town", "village"]
BASE = {"unit": "%", "group": "people", "levels": LEVELS, "source": "src:google-buildings-2023", "better": "none", "kind": "estimated", "as_of": "2023"}
METRICS = [
    BASE | {"key": "buildings_2023", "unit": "buildings", "format": "0", "label": {"en": "Buildings seen from space", "te": "ఉపగ్రహ చిత్రాల్లో కనిపించిన భవనాలు"},
            "period": {"en": "2023", "te": "2023"}, "method": "All roofs found in satellite pictures of 2023 were counted, sheds and shops too.",
            "note": {"en": "Counted by a program in pictures of 2023. Not only homes: sheds, shops and schools count too.", "te": "2023 నాటి చిత్రాల్లో కంప్యూటర్ ప్రోగ్రామ్ లెక్కించినవి. ఇళ్లే కాదు; షెడ్లు, దుకాణాలు, బడులు కూడా ఉన్నాయి."}},
    BASE | {"key": "buildings_change", "format": "0.0", "label": {"en": "More buildings than in 2016", "te": "2016 తర్వాత కొత్తగా వచ్చిన భవనాలు"},
            "period": {"en": "2016 to 2023", "te": "2016 నుంచి 2023 వరకు"},
            "method": "Buildings first seen in pictures after 2016, for every 100 buildings already seen in 2016. Buildings without a clear year are counted as old, so the true growth may be a little larger. Demolished buildings are missing.",
            "note": {"en": "First seen in satellite pictures after 2016; the year is not the year of building. Demolished houses are not counted.", "te": "2016 తర్వాత ఉపగ్రహ చిత్రాల్లో మొదటిసారి కనిపించినవి; కట్టిన సంవత్సరం కాదు. కూల్చిన ఇళ్లు లెక్కలో లేవు."}},
]

if __name__ == "__main__":
    (DST / "houses").mkdir(parents=True, exist_ok=True)
    dump = lambda p, x: p.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), "utf-8")  # noqa: E731
    matrix = {"district": table("districts.json"), "mandal": table("mandals.json"), "town": table("towns.json")}
    for f in sorted(SRC.glob("villages-*.json")):
        code = f.stem.split("-")[1]
        dump(DST / f"houses/{code}.json", table(f.name)); matrix[f"village:{code}"] = f"houses/{code}.json"
    dump(DST / "houses.json", {"metrics": METRICS, "matrix": matrix})
    names = sorted({*json.loads((DST / "index.json").read_text("utf-8")), "houses.json"}); dump(DST / "index.json", names)
    for k, t in matrix.items():
        if isinstance(t, dict):
            v = [r[1] for r in t["values"]]; good = [x for x in v if x is not None]
            print(k, len(v), "with change", len(good), min(good), max(good))

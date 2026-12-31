"""Names that the search files do not hold: sights and big projects of India, land given to institutions and the theme cities in the capital, quarters of the towns
(`qu:<town>-<number>`, taken from out/cities), sights of the state that the search does not know -> out/ask/more.json. Run it again after a change of any of these.

`rows` are places as in out/search (id, English, Telugu, longitude, latitude, rank, parent, other names), `projects` as in projects/index.json.
Other names stand in more.psv; what stands in brackets and what stands before a comma in the published name is added by itself. Every name goes through the no-label filter.
"""
from __future__ import annotations
import json, re
from pathlib import Path
from pipelines.base.fold import fold
from pipelines.common.no_label import NoLabel

ROOT = Path(__file__).resolve().parents[2]
read = lambda name: json.loads((ROOT / "out" / name).read_text(encoding="utf-8"))
GENERAL = {"project office", "shops and entertainment centre"}   # no names


def parts(name: str) -> list[str]:
    """"Atal Setu (Mumbai Trans Harbour Link)" -> both names; "Hawa Mahal, Jaipur" -> "Hawa Mahal"."""
    inner = re.findall(r"\(([^)]{3,})\)", name); bare = re.sub(r"\s*\([^)]*\)", "", name).strip()
    return [x for x in dict.fromkeys([bare, bare.split(",")[0].strip(), *inner]) if x and x != name]


def build() -> dict:
    extra: dict[str, list[str]] = {}
    for n, line in enumerate((Path(__file__).parent / "more.psv").read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"): continue
        oid, names = line.split("|")
        if oid in extra: raise SystemExit(f"more.psv line {n}: {oid} stands there twice")
        extra[oid] = [x.strip() for x in names.split(";") if x.strip()]
    rules, rows, projects, refused = NoLabel(), [], [], 0

    def also(oid: str, name: dict) -> str | None:
        own = [x for x in name.values() if x]
        return "|".join(x for x in dict.fromkeys([*(p for x in own for p in parts(x)), *extra.pop(oid, [])]) if x not in own and rules.name_ok(x))

    for x in read("india/landmarks.json")["items"]:
        if not all(rules.name_ok(v) for v in x["name"].values()): refused += 1; continue
        oid = f"il:{x['id']}"; rows.append([oid, x["name"]["en"], x["name"].get("te", ""), *x["at"], 1, x["state"], also(oid, x["name"])])
    for file, pre in (("allotments", "a:"), ("theme_cities", "tc:")):
        for f in read(f"projects/capital/{file}.geojson")["features"]:
            p = f["properties"]; name = {"en": p["en"], "te": p.get("te", "")}
            if p["en"].lower() in GENERAL: continue
            if not all(rules.name_ok(v) for v in name.values() if v): refused += 1; continue
            rows.append([pre + p["id"], name["en"], name["te"], *p["at"], 2, "t:x-amaravati", also(pre + p["id"], name)])
    for x in read("india/projects.json")["items"]:
        if not all(rules.name_ok(v) for v in x["name"].values()): refused += 1; continue
        projects.append({"id": x["id"], "name": x["name"], "kind": x["kind"], "status": x["status"], "at": x["at"], "also": [a for a in (also(x["id"], x["name"]) or "").split("|") if a]})
    known = {k for f in [*(ROOT / "out/search").glob("*.json")] for r in json.loads(f.read_text(encoding="utf-8")).get("rows", []) for x in r[1:3] if x for k in [fold(x)]}
    known |= {fold(n) for n, _ in read("ask/alias.json")["rows"]}
    for x in read("travel/sights.json")["items"]:
        names = [v for v in x["name"].values() if v]
        if x["id"] == "o:r9282307": continue   # the national park: "Papikondalu" is the gorge, which the search has
        if any(fold(p) in known for v in names for p in [v, *parts(v)]) or not all(rules.name_ok(v) for v in names): continue
        rows.append([x["id"], x["name"].get("en", ""), x["name"].get("te", ""), *x["at"], 1, None, also(x["id"], x["name"])])
    for f in sorted((ROOT / "out/cities").glob("*.json")):
        if f.stem == "index": continue
        c = json.loads(f.read_text(encoding="utf-8"))
        town, te = c["name"]["en"], c["name"].get("te", "")
        for kind, en_words, te_words in (("rail", ("railway station", "station", "junction"), ("రైల్వే స్టేషన్", "స్టేషన్")), ("bus", ("bus stand", "bus station", "RTC bus stand", "RTC bus station", "APSRTC bus stand", "bus complex", "RTC complex"), ("బస్టాండ్", "బస్ స్టేషన్", "బస్ స్టాండ్", "ఆర్టీసీ బస్టాండ్", "ఆర్టీసీ కాంప్లెక్స్"))):
            # The first one in the list of the town is its main station; "Kakinada Town" is what people there say as well.
            first = next((x for x in c["places"] if x["k"] == kind and x["id"].split(":")[0] in ("o", "ov", "wd")), None)
            if not first or not all(rules.name_ok(v) for v in (first["en"], first.get("te")) if v): continue
            towns = {town, *({"Rajahmundry"} if "Rajamah" in town else set()), *({"Vizag"} if town == "Visakhapatnam" else set())}
            names = [f"{t} {w}" for t in sorted(towns) for w in en_words] + [f"{te} {w}" for w in te_words if te]
            for x in c["places"]:   # "Kakinada Town station"
                if kind == "rail" and x["id"].startswith("o:") and x is not first and "railway station" in x["en"] and rules.name_ok(x["en"]):
                    rows.append([x["id"], x["en"], x.get("te", ""), *x["at"], 1, c["id"], "|".join(v for v in (x["en"].replace(" railway", ""), x.get("te", "").replace(" రైల్వే", "")) if v)])
            names += [v for v in (first["en"].replace(" railway", ""), first.get("te", "").replace(" రైల్వే", "")) if v and v not in names and kind == "rail"]
            rows.append([first["id"], f"{town}: {first['en']}" if town.split()[0] not in first["en"] else first["en"], first.get("te", ""), *first["at"], 0, c["id"], "|".join(n for n in names if n != first["en"])])
        for i, q in enumerate(c.get("quarters", [])):
            if not all(rules.name_ok(v) for v in (q["en"], q.get("te")) if v): refused += 1; continue
            rows.append([f"qu:{f.stem}-{i}", q["en"], q.get("te", ""), *q["at"], 3, c["id"], None])
    if extra: raise SystemExit(f"more.psv: unknown ids {sorted(extra)}")
    print("more:", len(rows), "places,", len(projects), "projects; refused by the no-label filter:", refused)
    return {"rows": rows, "projects": projects}


if __name__ == "__main__":
    (ROOT / "out/ask/more.json").write_text(json.dumps(build(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

"""Writes out/roof/sun.json, out/stats/extra/roof.json (villages: roof/<district>.json beside it) and out/catalog.d/roof.json.

python pipelines/roof/build.py       reads pipelines/roof/data/pvout.json (made by sun.py), out/towns/houses, out/units
out/roof/rules.json is written by hand from opened pages; this script only checks it.
"""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out"
GSA, HOUSES = "src:global-solar-atlas", "src:google-buildings-2023"
USABLE = 0.5       # our assumption for all roofs together
M2_PER_KW = 12     # the careful end of 10 to 12 m2 (src:mnre-rooftop-faq-2022)

read = lambda p: json.loads((OUT / p).read_text("utf-8"))


def write(path: str, data, indent=None) -> None:
    p = OUT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=indent, separators=None if indent else (",", ":")) + "\n", "utf-8")
    print(path, p.stat().st_size)


def main() -> None:
    raw = json.loads((ROOT / "pipelines/roof/data/pvout.json").read_text("utf-8"))
    units = read("units/mandals.json")["units"]
    area = {u["id"]: u.get("area_km2") or 0 for u in units}
    parent = {u["id"]: u["parent"] for u in units}
    mandal = {k: round(v[0]) for k, v in raw.items()}

    def mean(ids) -> int:
        ids = [i for i in ids if i in raw]
        weight = sum(area[i] for i in ids)
        return round(sum(raw[i][0] * area[i] for i in ids) / weight if weight else sum(raw[i][0] for i in ids) / len(ids))

    by_district = defaultdict(list)
    for m, d in parent.items():
        by_district[d].append(m)
    district = {d: mean(ms) for d, ms in sorted(by_district.items()) if any(m in raw for m in ms)}
    state = mean(raw)
    write("roof/sun.json", {
        "as_of": "2019-10", "source": GSA, "kind": "estimated", "unit": "kWh/kWp",
        "period": {"en": "average of the years 1999 to 2018", "te": "1999 నుంచి 2018 వరకు సగటు"},
        "method": {
            "en": "Electricity that 1 kW of panels gives in an average year, from a model fed with satellite pictures and air temperature (Global Solar Atlas 2.0). For panels that stand free, at the best tilt, without shade from "
                  "trees or houses. Value of a mandal: mean of all cells of about 1 km in the box around it, so neighbours are mixed in; districts and state: mean by area.",
            "te": "1 kW సోలార్ ప్యానెళ్లు సగటు ఏడాదిలో ఇచ్చే కరెంటు. ఉపగ్రహ చిత్రాలు, గాలి ఉష్ణోగ్రత ఆధారంగా కంప్యూటర్ మోడల్ వేసిన అంచనా (Global Solar Atlas 2.0). విడిగా, సరైన వాలులో, చెట్లు లేదా ఇళ్ల నీడ పడకుండా అమర్చిన "
                  "ప్యానెళ్లకు. మండలం విలువ: దాని చుట్టూ ఉన్న పెట్టెలోని సుమారు 1 కి.మీ. గళ్ల సగటు, కాబట్టి పక్క మండలాల భాగాలు కూడా కలుస్తాయి; జిల్లాలు, రాష్ట్రం: విస్తీర్ణం ప్రకారం సగటు.",
        },
        "mandals": mandal, "districts": district, "state": state,
    })

    def row(roof_ha: float, yearly: float) -> list:
        mw = roof_ha * 10_000 * USABLE / M2_PER_KW / 1000
        return [round(roof_ha, 1), round(mw, 1 if mw < 100 else 0), round(mw * yearly / 1000, 1 if mw < 100 else 0)]

    def table(name: str, yearly) -> dict:
        f = read(f"towns/houses/{name}.json")
        col = f["columns"].index("roof_ha")
        rows = [(r[0], row(r[col], yearly(r[0]))) for r in f["rows"] if r[col]]
        return {"units": [i for i, _ in rows], "values": [v for _, v in rows]}

    towns = {u["id"]: u for u in read("units/towns.json")["units"]}
    town_yield = lambda i: mandal.get(towns.get(i, {}).get("mandal")) or district.get(towns.get(i, {}).get("parent")) or state
    matrix = {"district": table("districts", lambda i: district.get(i, state)), "mandal": table("mandals", lambda i: mandal.get(i, state)), "town": table("towns", town_yield)}
    # the state is the sum of its districts
    f = read("towns/houses/districts.json")
    total = sum(r[f["columns"].index("roof_ha")] for r in f["rows"])
    kwh = sum(v[2] for v in matrix["district"]["values"])
    matrix["state"] = {"units": ["s:28"], "values": [[round(total, 1), round(total * 10 * USABLE / M2_PER_KW), round(kwh)]]}
    keys = ["roof_ha", "roof_solar_mw", "roof_solar_gwh"]
    for path in sorted((OUT / "towns/houses").glob("villages-*.json")):
        code = path.stem.split("-")[1]
        home = {v["id"]: v["parent"] for v in read(f"units/villages/{code}.json")["units"]} if (OUT / f"units/villages/{code}.json").exists() else {}
        write(f"stats/extra/roof/{code}.json", {"metrics": keys, **table(path.stem, lambda i: mandal.get(home.get(i)) or district.get(f"d:{code}", state))})
        matrix[f"village:{code}"] = f"roof/{code}.json"

    levels = ["state", "district", "mandal", "town", "village"]
    common = {"group": "land", "levels": levels, "better": "none", "kind": "estimated", "as_of": "2023", "period": {"en": "Buildings of 2023", "te": "2023 నాటి భవనాలు"}}
    no_check = {"en": "What all roofs together could give at most, not a plan. Many roofs are in shade, too weak, or of sheet, tile or thatch; nobody has checked them.",
                "te": "అన్ని పైకప్పులు కలిపి గరిష్ఠంగా ఇవ్వగలిగేది ఇది; ప్రణాళిక కాదు. చాలా పైకప్పులు నీడలో ఉంటాయి, బలహీనంగా ఉంటాయి, లేదా రేకులు, పెంకులు, తాటాకు వేసినవి; వాటిని ఎవరూ తనిఖీ చేయలేదు."}
    write("stats/extra/roof.json", {
        "metrics": [
            {**common, "key": "roof_ha", "label": {"en": "All roofs together", "te": "అన్ని పైకప్పుల విస్తీర్ణం"}, "unit": "ha", "format": "0.0", "source": HOUSES,
             "method": "We added up the ground area of all buildings that a computer found in satellite pictures of 2023.",
             "note": {"en": "We added up the ground area of all buildings that a computer found in satellite pictures of 2023.", "te": "2023 ఉపగ్రహ చిత్రాల్లో కంప్యూటర్ గుర్తించిన అన్ని భవనాల నేల విస్తీర్ణాన్ని కలిపాం."}},
            {**common, "key": "roof_solar_mw", "label": {"en": "Solar panels that all roofs could hold", "te": "అన్ని పైకప్పుల మీద పట్టే సోలార్ ప్యానెళ్లు"}, "unit": "MW", "format": "0.0", "source": HOUSES,
             "unit_label": {"en": "MW", "te": "మెగావాట్లు"},
             "method": "We took half of the area of all roofs (our assumption) and counted 12 square metres for each kilowatt.",
             "note": {"en": "We took half of the area of all roofs (our assumption) and counted 12 square metres for each kilowatt. " + no_check["en"],
                      "te": "అన్ని పైకప్పుల విస్తీర్ణంలో సగం తీసుకుని (సగం అనేది మేము అనుకున్నది), ఒక్కో కిలోవాట్‌కు 12 చదరపు మీటర్లు లెక్కించాం. " + no_check["te"]}},
            {**common, "key": "roof_solar_gwh", "label": {"en": "Electricity from all roofs in a year", "te": "అన్ని పైకప్పుల నుంచి ఏడాదికి కరెంటు"}, "unit": "million kWh", "format": "0.0", "source": GSA,
             "unit_label": {"en": "million units (kWh)", "te": "మిలియన్ యూనిట్లు (kWh)"},
             "method": "The kilowatts of all roofs (half of the roof area, 12 square metres each) times the units that 1 kW gives there in an average year.",
             "note": {"en": "The kilowatts of all roofs (half of the roof area, 12 square metres each) times the units that 1 kW gives there in an average year. " + no_check["en"],
                      "te": "అన్ని పైకప్పుల కిలోవాట్లను (పైకప్పుల విస్తీర్ణంలో సగం, ఒక్కో కిలోవాట్‌కు 12 చదరపు మీటర్లు) అక్కడ 1 kW సగటు ఏడాదిలో ఇచ్చే యూనిట్లతో గుణించాం. " + no_check["te"]}},
        ],
        "matrix": matrix, "note": no_check,
    })
    write("catalog.d/roof.json", [
        {"id": "roof-sun", "type": "json", "path": "data/roof/sun.json", "attribution": "Global Solar Atlas 2.0 (World Bank, Solargis), CC BY 4.0", "sources": [GSA]},
        {"id": "roof-rules", "type": "json", "path": "data/roof/rules.json", "attribution": "Sources beside each figure", "sources": sorted(set(sources(read("roof/rules.json"))))},
        {"id": "stats-extra-roof", "type": "json", "path": "data/stats/extra/roof.json", "attribution": "Google Open Buildings; Global Solar Atlas 2.0 (World Bank, Solargis), CC BY 4.0", "sources": [HOUSES, GSA]},
    ], 1)


def sources(node):
    if isinstance(node, dict):
        if "value" in node:
            missing = [k for k in ("unit", "as_of", "source", "url", "kind") if not node.get(k)]
            if missing:
                raise SystemExit(f"rules.json: {missing} missing in {node}")
        if isinstance(node.get("source"), str):
            yield node["source"]
        for v in node.values():
            yield from sources(v)
    elif isinstance(node, list):
        for v in node:
            yield from sources(v)


if __name__ == "__main__":
    main()

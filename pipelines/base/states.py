"""States and union territories inside the official outline of India.

    python -m pipelines.base.states OUTLINE.geojson STATES.(parquet|geojson)

OUTLINE is the Survey of India outline (rules/india_outline.geojson of the app repository), STATES the state polygons of the Survey
of India. The outer line of every state is exactly the outline: what sticks out is cut, thin gaps go to the state beside them.
Four small areas that the Survey of India itself marks as disputed between two states belong to no state here.
"""
import json, sys
from pathlib import Path
import geopandas as gpd
import shapely
from shapely.geometry import mapping

OUT = Path(__file__).resolve().parents[2] / "out/units"
AS_OF = "2026-12-23"
NAMES = {  # LGD code: English, Telugu, union territory
    1: ("Jammu and Kashmir", "జమ్మూ కాశ్మీర్", 1), 2: ("Himachal Pradesh", "హిమాచల్ ప్రదేశ్", 0), 3: ("Punjab", "పంజాబ్", 0), 4: ("Chandigarh", "చండీగఢ్", 1),
    5: ("Uttarakhand", "ఉత్తరాఖండ్", 0), 6: ("Haryana", "హర్యానా", 0), 7: ("Delhi", "ఢిల్లీ", 1), 8: ("Rajasthan", "రాజస్థాన్", 0), 9: ("Uttar Pradesh", "ఉత్తర ప్రదేశ్", 0),
    10: ("Bihar", "బీహార్", 0), 11: ("Sikkim", "సిక్కిం", 0), 12: ("Arunachal Pradesh", "అరుణాచల్ ప్రదేశ్", 0), 13: ("Nagaland", "నాగాలాండ్", 0), 14: ("Manipur", "మణిపూర్", 0),
    15: ("Mizoram", "మిజోరం", 0), 16: ("Tripura", "త్రిపుర", 0), 17: ("Meghalaya", "మేఘాలయ", 0), 18: ("Assam", "అస్సాం", 0), 19: ("West Bengal", "పశ్చిమ బెంగాల్", 0),
    20: ("Jharkhand", "జార్ఖండ్", 0), 21: ("Odisha", "ఒడిశా", 0), 22: ("Chhattisgarh", "ఛత్తీస్‌గఢ్", 0), 23: ("Madhya Pradesh", "మధ్య ప్రదేశ్", 0), 24: ("Gujarat", "గుజరాత్", 0),
    27: ("Maharashtra", "మహారాష్ట్ర", 0), 28: ("Andhra Pradesh", "ఆంధ్రప్రదేశ్", 0), 29: ("Karnataka", "కర్ణాటక", 0), 30: ("Goa", "గోవా", 0), 31: ("Lakshadweep", "లక్షద్వీప్", 1),
    32: ("Kerala", "కేరళ", 0), 33: ("Tamil Nadu", "తమిళనాడు", 0), 34: ("Puducherry", "పుదుచ్చేరి", 1), 35: ("Andaman and Nicobar Islands", "అండమాన్ నికోబార్ దీవులు", 1),
    36: ("Telangana", "తెలంగాణ", 0), 37: ("Ladakh", "లడఖ్", 1), 38: ("Dadra and Nagar Haveli and Daman and Diu", "దాద్రా నగర్ హవేలీ, డామన్ డయ్యూ", 1),
}

# Capitals as in the table of Wikipedia, "States and union territories of India", read on 2026-12-23 (source src:wikipedia-units).
# Karnataka: that table alone, without a reference, adds Belagavi for the winter; "List of state and union territory capitals in India" (read on 2026-12-31) does not count it among the states with two capitals.
CAPITAL = {1: "Srinagar (summer), Jammu (winter)", 2: "Shimla (summer), Dharamshala (winter)", 3: "Chandigarh", 4: "Chandigarh", 5: "Gairsain (summer), Dehradun (winter)", 6: "Chandigarh", 7: "New Delhi",
           8: "Jaipur", 9: "Lucknow", 10: "Patna", 11: "Gangtok", 12: "Itanagar", 13: "Kohima", 14: "Imphal", 15: "Aizawl", 16: "Agartala", 17: "Shillong", 18: "Dispur", 19: "Kolkata", 20: "Ranchi",
           21: "Bhubaneswar", 22: "Raipur", 23: "Bhopal", 24: "Gandhinagar", 27: "Mumbai (summer), Nagpur (winter)", 28: "Amaravati", 29: "Bengaluru", 30: "Panaji",
           31: "Kavaratti", 32: "Thiruvananthapuram", 33: "Chennai", 34: "Pondicherry", 35: "Port Blair", 36: "Hyderabad", 37: "Leh, Kargil", 38: "Daman"}
CAPITAL_TE = {1: "శ్రీనగర్ (వేసవి), జమ్మూ (శీతాకాలం)", 2: "సిమ్లా (వేసవి), ధర్మశాల (శీతాకాలం)", 3: "చండీగఢ్", 4: "చండీగఢ్", 5: "గైర్సైణ్ (వేసవి), డెహ్రాడూన్ (శీతాకాలం)", 6: "చండీగఢ్",
              7: "న్యూఢిల్లీ", 8: "జైపూర్", 9: "లక్నో", 10: "పాట్నా", 11: "గాంగ్‌టక్", 12: "ఇటానగర్",
              13: "కోహిమా", 14: "ఇంఫాల్", 15: "ఐజ్వాల్", 16: "అగర్తలా", 17: "షిల్లాంగ్", 18: "డిస్పూర్",
              19: "కోల్‌కతా", 20: "రాంచీ", 21: "భువనేశ్వర్", 22: "రాయ్‌పూర్", 23: "భోపాల్", 24: "గాంధీనగర్",
              27: "ముంబై (వేసవి), నాగ్‌పూర్ (శీతాకాలం)", 28: "అమరావతి", 29: "బెంగళూరు", 30: "పనాజీ", 31: "కవరత్తి", 32: "తిరువనంతపురం",
              33: "చెన్నై", 34: "పుదుచ్చేరి", 35: "పోర్ట్ బ్లెయిర్", 36: "హైదరాబాద్", 37: "లేహ్, కార్గిల్", 38: "డామన్"}


def polygons(g):
    return shapely.MultiPolygon([p for p in shapely.get_parts(g) if p.geom_type == "Polygon" and p.area > 1e-7])


def main(outline: str, states: str) -> None:
    india = shapely.make_valid(gpd.read_file(outline).geometry.iloc[0])
    raw = gpd.read_parquet(states) if states.endswith(".parquet") else gpd.read_file(states)
    raw["geometry"] = shapely.make_valid(raw.geometry.simplify(0.001).values)
    code = {int(c): shapely.intersection(g, india) for c, g in zip(raw["State_LGD"], raw.geometry) if int(c)}
    assert set(code) == set(NAMES), set(code) ^ set(NAMES)
    disputed = shapely.union_all([g for c, g in zip(raw["State_LGD"], raw.geometry) if not int(c)])
    order = sorted(code, key=lambda c: code[c].area)
    taken = disputed                                        # no overlaps between neighbours
    for c in order:
        code[c] = shapely.difference(code[c], taken); taken = shapely.union(taken, code[c])
    gaps = [p for p in shapely.get_parts(shapely.difference(india, taken)) if p.geom_type == "Polygon"]
    tree, extra = shapely.STRtree([code[c] for c in order]), {c: [] for c in order}
    for part in gaps:
        near = [order[i] for i in tree.query(part, predicate="dwithin", distance=0.01)] or [order[tree.nearest(part)]]
        for c in near[:-1]:                                 # a sliver along several states is cut between them
            piece = shapely.intersection(part, shapely.clip_by_rect(code[c], *(float(x) for x in part.buffer(0.02).bounds)).buffer(0.01, quad_segs=2))
            extra[c].append(piece); part = shapely.difference(part, piece)
        extra[near[-1]].append(part)
    for c in order:
        code[c] = shapely.union_all([code[c], *extra[c]])
    keys = sorted(code)
    geo = shapely.set_precision([polygons(code[c]) for c in keys], 1e-5)
    simple = shapely.coverage_simplify(geo, 0.004, simplify_boundary=False)
    geo = [polygons(shapely.set_precision(g, 1e-4)) for g in simple]
    whole = polygons(shapely.set_precision(india, 1e-4))
    km = lambda gs: gpd.GeoSeries(gs, crs=4326).to_crs(6933).area / 1e6
    area = km(geo)
    feats, units = [], []
    for c, g, a in zip(keys, geo, area):
        en, te, ut = NAMES[c]
        big = max(shapely.get_parts(g), key=lambda p: p.area)
        p = shapely.maximum_inscribed_circle(big, 0.02).coords[0]
        feats.append({"type": "Feature", "properties": {"id": f"s:{c}", "en": en, "te": te}, "geometry": mapping(g)})
        units.append({"id": f"s:{c}", "name": {"en": en, "te": te}, "type": "ut" if ut else "state", "centre": [round(p[0], 3), round(p[1], 3)],
                      "bbox": [round(x, 3) for x in g.bounds], "area_km2": round(a, 1),
                      "headquarters": {"en": CAPITAL[c], **({"te": CAPITAL_TE[c]} if c in CAPITAL_TE else {})}})
    dump = lambda name, x: (OUT / name).write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    dump("states.geojson", {"type": "FeatureCollection", "features": feats})
    dump("india.geojson", {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"id": "in", "en": "India", "te": "భారతదేశం", "source": "src:soi-outline"}, "geometry": mapping(whole)}]})
    inner = shapely.line_merge(shapely.difference(shapely.union_all([g.boundary for g in geo]), whole.boundary.buffer(0.0008)))
    dump("state_lines.geojson", {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"source": "src:soi-states"}, "geometry": mapping(shapely.set_precision(inner.simplify(0.008), 1e-3))}]})
    ap = geo[keys.index(28)]
    dump("ap.geojson", {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"id": "s:28", "source": "src:soi-states"}, "geometry": mapping(polygons(shapely.set_precision(ap.simplify(0.002), 1e-3)))}]})
    dump("states.json", {"as_of": AS_OF, "source": "src:soi-states", "headquarters_source": "src:wikipedia-units", "method": "Area measured from the simplified outline of the Survey of India, equal-area projection; can differ from the official figure.", "units": units})
    rest = shapely.symmetric_difference(shapely.union_all(geo + [disputed]), whole)
    print(len(units), "states and territories;", round(area.sum()), "km2; difference to the outline", round(km([rest]).iloc[0]), "km2")


if __name__ == "__main__":
    main(*sys.argv[1:3])

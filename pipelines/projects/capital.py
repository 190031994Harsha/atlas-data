"""Capital plan layers for the map from the public map service of the capital authority.

python pipelines/projects/capital.py FOLDER_WITH_GEOJSON      (release `raw`, apcrda.zip)   -> out/projects/capital/*.geojson
Not used on purpose: gas pipelines, high-voltage lines, village and parcel outlines, plot numbers.
Possible volume of a plot: floor area = plot area x floor-space index; height = index / share of ground covered (0.4) x 3.5 m a floor.
"""
import json, sys
from pathlib import Path
from shapely.geometry import mapping, shape
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).parent))
import rules

SRC, OUT = Path(sys.argv[1]), Path(__file__).resolve().parents[2] / "out/projects/capital"
OUT.mkdir(parents=True, exist_ok=True)
COVER, FLOOR = 0.4, 3.5


def load(prefix):
    return json.loads(next(SRC.glob(prefix + "*.geojson")).read_text("utf-8"))["features"]


def rnd(c, n):
    return [rnd(x, n) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], n), round(c[1], n)]


def geom(g, tol, n=6):
    s = shape(g) if isinstance(g, dict) else g
    s = s.buffer(0) if s.geom_type.endswith("Polygon") else s
    m = mapping(s.simplify(tol))
    return {"type": m["type"], "coordinates": rnd(m["coordinates"], n)}


def save(name, features, as_of="2026-12-23"):
    features = [f for f in features if f]
    body = {"type": "FeatureCollection", "source": "src:apcrda-gis", "as_of": as_of, "features": features}
    p = OUT / f"{name}.geojson"
    p.write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(name, len(features), "features", p.stat().st_size, "bytes")


def feat(g, **p):
    return {"type": "Feature", "geometry": g, "properties": {k: v for k, v in p.items() if v is not None}}


save("roads", [feat(geom(f["geometry"], 0.000004), en=f["properties"]["roadname"].upper().replace(" ", ""), w=int(f["properties"]["rd_width"]))
               for f in load("AmaravatiCapitalCityLayers_00")]
     + [feat(geom(f["geometry"], 0.000004), block=f["properties"]["category"]) for f in load("AmaravatiCapitalCityLayers_32")])

TE = {"Health": "ఆరోగ్య నగరం", "Knowledge": "విజ్ఞాన నగరం", "Media": "మీడియా నగరం", "Justice": "న్యాయ నగరం", "Sports": "క్రీడా నగరం",
      "Electronics": "ఎలక్ట్రానిక్స్ నగరం", "Tourism": "పర్యాటక నగరం", "Finance": "ఆర్థిక నగరం", "Government": "ప్రభుత్వ నగరం"}
cities = []
for f in load("AmaravatiCapitalCityLayers_35"):
    p, s = f["properties"], shape(f["geometry"]).buffer(0)
    c = s.representative_point()
    cities.append(feat(geom(s, 0.00003), id=p["layer"].lower(), en=f"{p['layer']} City", te=TE[p["layer"]], jobs=p["jobs"],
                       area_km2=round(p["area_ha"] / 100, 1), at=[round(c.x, 5), round(c.y, 5)]))
save("theme_cities", cities)

plots, skipped = [], 0
for prefix, part in (("AmaravatiCapitalCityLayers_26", "government"), ("AmaravatiCapitalCityLayers_27", "seed"), ("AmaravatiCapitalCityLayers_28", "industry")):
    for f in load(prefix):
        p = f["properties"]
        try:
            fsi = float(p["fsi"])
        except ValueError:
            fsi, skipped = None, skipped + 1
        zone = p["zoning"].split("-", 1)[-1].strip() if "-" in p["zoning"] else p["zoning"].split(" ", 1)[-1]
        area = p["st_area(shape)"]
        s = shape(f["geometry"]).buffer(0)
        c = s.representative_point()
        plots.append(feat(geom(s, 0.000005), id=f"{part}-{p['objectid']}", part=part, zone=zone, fsi=fsi, m2=round(area),
                          floor_m2=round(area * fsi) if fsi else None, h=round(fsi / COVER * FLOOR, 1) if fsi else None,
                          at=[round(c.x, 6), round(c.y, 6)]))
save("plots", plots)
print("plots without a fixed index:", skipped)

save("allotments", [feat(geom(f["geometry"], 0.000005), en=f["properties"]["name"].strip(), group=" ".join(f["properties"]["category"].split()),
                         acres=round(f["properties"]["area_ac"], 2)) for f in load("AmaravatiCapitalCityLayers_25") if rules.ok(f["properties"]["name"])], "2025-02")

lines = []
for prefix, kind, en, te in (
    ("AmaravatiCapitalCityLayers_12", "ring", "Outer ring road, draft line", "ఔటర్ రింగ్ రోడ్డు, ముసాయిదా మార్గం"),
    ("AmaravatiCapitalCityLayers_09", "road", "Highway towards Rayalaseema, draft line", "రాయలసీమ వైపు రహదారి, ముసాయిదా మార్గం"),
    ("AmaravatiCapitalCityLayers_10", "road", "Vijayawada western bypass", "విజయవాడ పశ్చిమ బైపాస్"),
    ("AmaravatiCapitalCityLayers_15", "rail", "Railway line to Amaravati, planned line", "అమరావతికి రైలు మార్గం, ప్రణాళికలో ఉంది"),
    ("DMPRoads_05", "rail", "Freight rail corridor, draft line", "సరుకు రవాణా రైలు కారిడార్, ముసాయిదా మార్గం"),
    ("DMPRoads_06", "rail", "High-speed rail, draft line", "హైస్పీడ్ రైలు, ముసాయిదా మార్గం")):
    g = unary_union([shape(f["geometry"]) for f in load(prefix)])
    lines.append(feat(geom(g, 0.00004, 5), k=kind, en=en, te=te))
save("lines", lines)

b = [("capital", "Capital city area", "రాజధాని నగర ప్రాంతం", "AmaravatiCapitalCityLayers_01"), ("government", "Government complex", "ప్రభుత్వ సముదాయం", "AmaravatiCapitalCityLayers_02"),
     ("seed", "Start-up (seed) area", "సీడ్ రాజధాని ప్రాంతం", "AmaravatiCapitalCityLayers_03")]
save("areas", [feat(geom(load(x)[0]["geometry"], 0.00002), id=i, en=en, te=te, area_km2=round(load(x)[0]["properties"]["st_area(shape)"] / 1e6, 2)) for i, en, te, x in b])
save("water", [feat(geom(f["geometry"], 0.00001), en=f["properties"]["name"]) for f in load("AmaravatiInfra_05") if f["properties"]["symbology"].startswith(("P3", "SP3"))])

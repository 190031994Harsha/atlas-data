"""Maps for the school sheet: one small file per district, drawn from the finished tiles.

    python -m pipelines.play.school FOLDER      (FOLDER holds units, india and base.pmtiles of the release `tiles`)
    python -m pipelines.play.school lesson      (only the areas and out/play/school/lesson.json; needs no tiles)

Needs numpy, shapely, pmtiles, mapbox-vector-tile. Writes out/play/school/<district code>.json. Nothing here is a figure for visitors:
numbers come from out/stats and out/units. Lengths are in tenths of a millimetre on a map of 118 by 104 mm, x to the right, y down.

  id, name, km (kilometres per unit), bar (length of the scale bar in km), size, hq {en, te, at}, outline (path),
  mandals [{n, id, en, te, count, d (path), at, to (only if the number stands beside the outline: the spot it means), also (the number again in other pieces), reach [north, south, east, west]}],
  around [{id, d}] outlines of other districts in the frame, near [{id, kind, en, te, lines, area_km2, border_km, turn (compass direction of the common border), at, size, at2, size2}] neighbours with
  the place of their name (at2, size2: for two languages), sea (path), sea_at, coast (true if the district itself lies by the sea), rivers [{en, te, through (numbers of mandals), d, bed (area of a wide river), at}], water (path), inset {size, state, here}, area {km2, as_of, kind, source}.

out/play/school/lesson.json, for the page "Class": areas {district: {km2, as_of, kind, source}}, storms {as_of, source, url, since, near_km, method,
list {district: [{id, name, year, date, km, kind, kmh, provisional}]}}: date and wind belong to the point of the track nearest to the district, km 0 = the centre passed over it.
"""
from __future__ import annotations
import gzip, json, math, sys, unicodedata
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
import mapbox_vector_tile as mvt
import numpy as np
import shapely
from pmtiles.reader import MmapSource, Reader
from shapely.geometry import box, shape
from shapely.ops import polygonize
from shapely.prepared import prep

OUT = Path(__file__).resolve().parents[2] / "out"
W, H, PAD = 1180, 1040, 95
BOX = (76.7, 12.55, 84.85, 19.25)
# The map file has some Telugu names that say less than the English, or none.
TE = {"d:747": "డా. బి.ఆర్. అంబేద్కర్ కోనసీమ", "m:4886": "వై. రామవరం, గుర్తేడు", "m:5304": "డి. హీరేహాళ్"}
EN = {"m:4886": "Y. Ramavaram, Gurthedu"}
HQ_AT = {"d:502": "Anantapur", "d:790": "Markapur"}      # spelling of the same town in the map file
HQ_POINT = {"d:744": (83.0086, 17.6946)}      # Anakapalli: node n1056560972 of OpenStreetMap, as in out/search
# Rivers a pupil should know: name in the map file -> name on the sheet.
RIVERS = {
    "Godavari": ("Godavari", "గోదావరి"), "Gautami Godavari": ("Gautami Godavari", "గౌతమి గోదావరి"), "Vasishta Godavari": ("Vasishta Godavari", "వశిష్ట గోదావరి"),
    "Vainateya Godavari": ("Vainateya Godavari", "వైనతేయ గోదావరి"), "Vainateyam Godavari": ("Vainateya Godavari", "వైనతేయ గోదావరి"),
    "Krishna": ("Krishna", "కృష్ణా"), "Penna": ("Penna", "పెన్నా"), "Penna River": ("Penna", "పెన్నా"), "Tungabhadra": ("Tungabhadra", "తుంగభద్ర"),
    "Vamsadhara": ("Vamsadhara", "వంశధార"), "Nagavali": ("Nagavali", "నాగావళి"), "Handri": ("Handri", "హంద్రి"), "Chitravati": ("Chitravati", "చిత్రావతి"),
    "Papagni": ("Papagni", "పాపాగ్ని"), "Cheyyeru": ("Cheyyeru", "చెయ్యేరు"), "Cheyyeru River": ("Cheyyeru", "చెయ్యేరు"), "Kundu River": ("Kundu", "కుందూ"),
    "Sagileru": ("Sagileru", "సగిలేరు"), "Swarnamukhi": ("Swarnamukhi", "స్వర్ణముఖి"), "Gundlakamma": ("Gundlakamma", "గుండ్లకమ్మ"), "Gosthani": ("Gosthani", "గోస్తని"),
    "Champavathi": ("Champavathi", "చంపావతి"), "Vegavati": ("Vegavati", "వేగావతి"), "Suvarnamukhi": ("Suvarnamukhi", "సువర్ణముఖి"), "Sarada": ("Sarada", "శారద"),
    "Thandava": ("Thandava", "తాండవ"), "Tandava": ("Thandava", "తాండవ"), "Yerrakaluva": ("Yerrakaluva", "ఎర్రకాలువ"), "Tammileru": ("Tammileru", "తమ్మిలేరు"),
    "Budameru": ("Budameru", "బుడమేరు"), "Munneru River": ("Munneru", "మున్నేరు"), "Sabari River": ("Sabari", "శబరి"), "Palar": ("Palar", "పాలారు"),
    "Vedavati": ("Vedavati", "వేదావతి"), "Kalangi": ("Kalangi", "కాళంగి"), "Moosy": ("Musi", "మూసీ"), "Bahuda River": ("Bahuda", "బాహుదా"), "Upputeru": ("Upputeru", "ఉప్పుటేరు"),
}


def read(p: str): return json.loads((OUT / p).read_text(encoding="utf-8"))


def tiles(job):
    """Pieces of one layer in one tile column, longitude and latitude."""
    path, z, x, layers = job
    r = Reader(MmapSource(open(path, "rb"))); n = 2 ** z; out = []
    row = lambda lat: int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    for y in range(row(BOX[3]), row(BOX[1]) + 1):
        raw = r.get(z, x, y)
        if not raw: continue
        for name, layer in mvt.decode(gzip.decompress(raw), default_options={"y_coord_down": True}).items():
            if name not in layers: continue
            e = layer["extent"]; cell = box(0, 0, e, e)
            for f in layer["features"]:
                g = shape(f["geometry"])
                if g.geom_type.endswith("Polygon"): g = shapely.make_valid(g)
                g = shapely.intersection(g, cell)
                if g.is_empty: continue
                def ll(a, x=x, y=y, e=e): return np.column_stack([(x + a[:, 0] / e) / n * 360 - 180, np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (y + a[:, 1] / e) / n))))])
                out.append((name, f["properties"], shapely.transform(g, ll)))
    return out


def load(path: Path, z: int, layers: set[str]):
    col = lambda lon: int((lon + 180) / 360 * 2 ** z)
    with Pool(3) as p: return [f for part in p.map(tiles, [(str(path), z, x, layers) for x in range(col(BOX[0]), col(BOX[2]) + 1)]) for f in part]


def polys(g):
    parts = [p for p in shapely.get_parts(shapely.make_valid(g)) if p.geom_type in ("Polygon", "MultiPolygon")]
    return shapely.union_all(parts) if parts else shapely.Polygon()


def coverage(shapes: dict[str, object]) -> dict[str, object]:
    """Outlines out of tile pieces fit only nearly. Cut all lines at each other, give every cell to one owner: then borders are shared."""
    keys = list(shapes); tree = shapely.STRtree([shapes[k] for k in keys])
    lines = shapely.union_all([shapes[k].boundary for k in keys], grid_size=2e-5)
    mine = defaultdict(list)
    for cell in polygonize(lines):
        p = cell.representative_point()
        hit = tree.query(p, predicate="intersects")
        if len(hit): mine[keys[min(hit)]].append(cell)
        elif cell.area < 2e-6: mine[keys[tree.nearest(p)]].append(cell)      # a crack between two mandals, below 0.03 km2
    return {k: polys(shapely.union_all(v)) for k, v in mine.items()}


def path(g, close=True) -> str:
    """SVG path with whole numbers, steps from the last point."""
    out = []
    for part in shapely.get_parts(g):
        if part.is_empty: continue
        for ring in ([part.exterior, *part.interiors] if part.geom_type == "Polygon" else [part] if part.geom_type == "LineString" else []):
            pts = [(round(x), round(y)) for x, y in ring.coords]
            pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
            if len(pts) < (4 if close else 2): continue
            if close: pts = pts[:-1]
            s = f"M{pts[0][0]} {pts[0][1]}l" + " ".join(f"{x - a} {y - b}" for (a, b), (x, y) in zip(pts, pts[1:]))
            out.append(s.replace(" -", "-") + ("z" if close else ""))
    return "".join(out)


def wide(s: str) -> float:
    """Rough width of a text in units of the letter size."""
    return sum(0 if unicodedata.category(c) in ("Mn", "Cf") else 0.68 if "ఀ" <= c <= "౿" else 0.3 if c in " .,ilI" else 0.56 for c in s)


def wrap(s: str) -> list[str]:
    w = s.split(" ")
    if len(w) == 1 or wide(s) < 6.5: return [s]
    return min(([" ".join(w[:i]), " ".join(w[i:])] for i in range(1, len(w))), key=lambda p: max(map(wide, p)))


def place(region, avoid, em: float, rows: int, sizes) -> tuple[list[int], int]:
    """Middle and letter size of a text (width in letters, rows) that lies in the region and touches nothing else, as large as possible."""
    x0, y0, x1, y1 = region.bounds; best = None
    whole, no, edge, mid = prep(region), prep(avoid), region.boundary, region.centroid.coords[0]
    for size in sizes:
        bw, bh = em * size, rows * size * 1.25; spots = []
        for i in range(31):
            for j in range(31):
                x, y = x0 + (x1 - x0) * i / 30, y0 + (y1 - y0) * j / 30
                if x - bw / 2 < 12 or x + bw / 2 > W - 12 or y - bh / 2 < 12 or y + bh / 2 > H - 12: continue
                b = box(x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2)
                if no.intersects(b): continue
                if whole.contains(b): spots.append((min(b.distance(edge), 40) - math.dist((x, y), mid) * .05, x, y))
                else:
                    share = b.intersection(region).area / b.area
                    if best is None or share > best[0] + .08: best = (share, x, y, size)
        if spots: _, x, y = max(spots); return [round(x), round(y)], size
    if best: return [round(best[1]), round(best[2])], best[3]
    p = shapely.maximum_inscribed_circle(max(shapely.get_parts(region), key=lambda q: q.area), 1).coords[0]
    print("   no room for a name"); return [round(p[0]), round(p[1])], sizes[-1]


# Statistical Abstract 2024, table 4.2 "District-wise land utilisation, 2023-24", column 3 "Geographical area", hectares; printed total 1,62,96,690.
# The density of the district cards (out/stats) is worked out with these areas.
LAND_USE = {519: 459287, 521: 412399, 743: 365914, 745: 1225330, 520: 104862, 744: 429071, 746: 301979, 747: 208116, 505: 256069, 523: 227835, 748: 657711, 510: 377399, 749: 331618,
            506: 244245, 750: 382884, 751: 730123, 517: 1432349, 515: 1043975, 511: 797740, 755: 968060, 502: 1020435, 754: 892565, 504: 1122760, 753: 795126, 503: 685898, 752: 822940}
assert sum(LAND_USE.values()) == 16296690
NEAR_KM = 50      # a storm "touched" a district if its centre came this near to the outline


def areas() -> dict[str, dict]:
    """The official area where the district still has the borders of the table, else the one measured on the map. The test is the published density: it was worked out with the table only for unchanged districts."""
    file = read("units/districts.json"); out = {}
    for u in file["units"]:
        facts = {f["key"]: f for f in read(f"stats/unit/district/{u['id'][2:]}.json")["facts"]}; ha = LAND_USE.get(int(u["id"][2:]))
        same = ha and round(facts["population"]["value"] / (ha / 100)) == facts["density"]["value"] and facts["density"]["source"] == "src:des-ddp-2025"
        out[u["id"]] = {"km2": round(ha / 100, 2), "as_of": "2024-03-31", "kind": "official", "source": "src:des-abstract-2024"} if same else {"km2": u["area_km2"], "as_of": file["as_of"], "kind": "estimated", "source": file["outline_source"]}
    return out


def storms() -> dict:
    """Every storm of out/safety/tracks.json whose centre came within NEAR_KM of a district."""
    file = read("safety/tracks.json"); out = {}
    for f in read("units/districts.geojson")["features"]:
        g = polys(shape(f["geometry"])); lat = g.centroid.y; k = np.array([111.32 * math.cos(math.radians(lat)), 110.65])
        flat = lambda geom: shapely.transform(geom, lambda a: a * k)
        home, rows = flat(g), []
        for s in file["storms"]:
            pts = [p[:2] for p in s["points"]]; line = flat(shapely.LineString(pts) if len(pts) > 1 else shapely.Point(pts[0])); km = home.distance(line)
            if km > NEAR_KM: continue
            hit = line.intersection(home).centroid if km == 0 else shapely.shortest_line(line, home).interpolate(0)
            p = min(s["points"], key=lambda p: hit.distance(flat(shapely.Point(p[:2]))))
            rows.append({"id": s["id"], "name": s["name"], "year": int(p[2][:4]), "date": p[2], "km": round(km), "kind": s["kind"], **({"kmh": p[3]} if p[3] else {}), **({"provisional": True} if s.get("provisional") else {})})
        out[f["properties"]["id"]] = sorted(rows, key=lambda r: r["date"], reverse=True)
    return {"as_of": file["as_of"], "source": file["source"], "url": file["url"], "since": min(s["year"] for s in file["storms"]), "near_km": NEAR_KM, "method": {
        "en": f"Counted by us: storms whose centre passed over the district or within {NEAR_KM} km of its border. Wind and rain reach much farther. Cyclone means that it reached that strength somewhere on its way. The wind is that at the point nearest to the district; it is missing for many early storms and for the newest ones.",
        "te": f"మేము లెక్కించినది: కేంద్రం జిల్లా మీదుగా లేదా సరిహద్దుకు {NEAR_KM} కి.మీ. లోపు వెళ్లిన తుఫానులు, వాయుగుండాలు. గాలి, వాన ఇంకా చాలా దూరం చేరతాయి. తుఫాను అంటే: దారిలో ఎక్కడో ఒకచోట ఆ తీవ్రతకు చేరినది. గాలి వేగం, జిల్లాకు అన్నిటికంటే దగ్గరగా వచ్చిన చోటిది; చాలా పాతవాటికి, సరికొత్త వాటికి ఇది లేదు."}, "list": out}


def lesson() -> None:
    area = areas(); folder = OUT / "play/school"; put = lambda p, body: p.write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for d in area:      # the sheet, too, works with these areas
        p = folder / f"{d[2:]}.json"; body = json.loads(p.read_text(encoding="utf-8")); body["area"] = area[d]
        for n in body["near"]:
            if n["id"] in area: n["area_km2"] = area[n["id"]]["km2"]
        put(p, body)
    s = storms(); put(folder / "lesson.json", {"areas": area, "storms": s})
    print("official areas:", sum(a["kind"] == "official" for a in area.values()), "| storms:", {d[2:]: len(v) for d, v in s["list"].items()})


def main() -> None:
    if sys.argv[1] == "lesson": return lesson()
    folder = Path(sys.argv[1])
    units = {u["id"]: u for f in ("districts", "mandals") for u in read(f"units/{f}.json")["units"]}
    raw, info = defaultdict(list), {}
    for _, p, g in load(folder / "units.pmtiles", 12, {"mandal"}): raw[p["id"]].append(g); info[p["id"]] = p
    mandal = coverage({k: polys(shapely.union_all(v, grid_size=1e-6)) for k, v in sorted(raw.items())})
    keys = list(mandal)
    print(len(keys), "mandal outlines, borders that do not fit:", int(sum(not e.is_empty for e in shapely.coverage_invalid_edges([mandal[k] for k in keys]))))
    published = {f["properties"]["id"]: polys(shape(f["geometry"])) for f in read("units/districts.geojson")["features"]}
    state = {f["properties"]["id"]: (f["properties"], polys(shape(f["geometry"]))) for f in read("units/states.geojson")["features"] if f["properties"]["id"] in ("s:21", "s:22", "s:28", "s:29", "s:33", "s:34", "s:36")}
    state_land = state.pop("s:28")[1]
    line_of, area_of, water, towns = defaultdict(list), defaultdict(list), [], {}
    for _, p, g in load(folder / "india.pmtiles", 9, {"places"}): towns[p.get("en")] = g.centroid.coords[0]
    for _, p, g in load(folder / "base.pmtiles", 9, {"water"}):
        known = RIVERS.get(p.get("name:en") or p.get("name"))
        if p.get("kind") == "ocean": continue
        if g.geom_type in ("Polygon", "MultiPolygon"): (area_of[known] if known else water).append(g)
        elif known and p.get("kind") == "river": line_of[known].append(shapely.union_all([q for q in shapely.get_parts(g) if "Line" in q.geom_type]))
    town_at = {t["name"]["en"]: t["centre"] for t in read("units/towns.json")["units"] if not t.get("approximate")}
    whole = {d: polys(shapely.union_all([mandal[m] for m in keys if info[m]["p"] == d])) for d in published}
    size = []

    for d, dg in whole.items():
        u = units[d]; name = {**u["name"], **({"te": TE[d]} if d in TE else {})}
        x0, y0, x1, y1 = dg.bounds; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        kx, ky = 111.320 * math.cos(math.radians(cy)), 110.7
        km = max((x1 - x0) * kx / (W - 2 * PAD), (y1 - y0) * ky / (H - 2 * PAD))
        flat = lambda g: shapely.transform(g, lambda a: np.column_stack([W / 2 + (a[:, 0] - cx) * kx / km, H / 2 - (a[:, 1] - cy) * ky / km]))
        frame, big, wider = box(0, 0, W, H), box(-60, -60, W + 60, H + 60), box(x0 - 2, y0 - 2, x1 + 2, y1 + 2)
        inside = {k: flat(mandal[k]) for k in keys}
        inside = {k: g for k, g in inside.items() if g.intersects(big)}
        names = list(inside)
        fine = dict(zip(names, map(polys, shapely.coverage_simplify([inside[k] for k in names], 5.5))))
        own = sorted((k for k in names if info[k]["p"] == d), key=lambda k: (EN.get(k) or info[k]["en"]).lower())
        here = polys(shapely.union_all([fine[k] for k in own]))
        off = flat(published[d]).symmetric_difference(here).area / here.area

        # headquarters
        hq = u["headquarters"]
        at = HQ_POINT.get(d) or town_at.get(hq["en"]) or towns.get(HQ_AT.get(d, hq["en"])) or next((v["centre"] for v in read(f"units/villages/{d[2:]}.json")["units"] if v["name"]["en"] == hq["en"] and not v.get("approximate")), None)
        guess = at is None
        if guess: at = next(v["centre"] for k, v in units.items() if k.startswith("m:") and v["parent"] == d and v["name"]["en"].lower()[:7] == hq["en"].lower()[:7])
        hx, hy = flat(shapely.Point(at)).coords[0]; star = box(hx - 19, hy - 19, hx + 19, hy + 19)

        # numbers of the mandals; where the outline is too small the number stands beside it with a line
        items, taken, spot = [], [star], {}
        order = sorted(range(len(own)), key=lambda i: -fine[own[i]].area)
        main_part = lambda k: max(shapely.get_parts(fine[k]), key=lambda p: p.area)
        edges = shapely.union_all([fine[k].boundary for k in own])
        for i in order:
            g = main_part(own[i]); free = polys(g.difference(star.buffer(4))); half = 14 if i < 9 else 21
            x, y = shapely.maximum_inscribed_circle(max(shapely.get_parts(free), key=lambda p: p.area), 1).coords[0]; b = box(x - half, y - 16, x + half, y + 16)
            if g.buffer(5).contains(b) and not any(b.intersects(t) for t in taken): spot[i] = (x, y, None); taken.append(b)
        for i in order:
            if i in spot: continue
            x, y = shapely.maximum_inscribed_circle(main_part(own[i]), 1).coords[0]; half = 14 if i < 9 else 21; best = None
            for far in range(30, 260, 10):
                for a in range(0, 360, 15):
                    p = (x + far * math.cos(math.radians(a)), y + far * math.sin(math.radians(a))); b = box(p[0] - half, p[1] - 16, p[0] + half, p[1] + 16); ray = shapely.LineString([(x, y), p])
                    if not frame.buffer(-15).contains(b) or any(b.buffer(4).intersects(t) or (ray.intersects(t) and t is not star) for t in taken): continue
                    cost = far + (60 if b.intersects(edges) else 0) + (40 if b.intersects(here) else 0)
                    if best is None or cost < best[0]: best = (cost, p, b)
            _, p, b = best; spot[i] = (*p, (x, y)); taken.append(b)
        # a mandal in several pieces, with a narrow neck or cut by a river gets its number again in each large piece
        also = defaultdict(list); stream = flat(shapely.union_all([g for gs in line_of.values() for g in gs if g.intersects(wider)])).intersection(frame).buffer(6)
        for i, k in enumerate(own):
            half = 14 if i < 9 else 21
            pieces = [*shapely.get_parts(polys(fine[k].buffer(-9))), *(p for p in shapely.get_parts(polys(fine[k].buffer(-9).difference(stream))) if p.area > 8000)]
            for piece in pieces:
                c = shapely.maximum_inscribed_circle(piece, 1); x, y = c.coords[0]; b = box(x - half, y - 16, x + half, y + 16)
                if piece.area < 1800 or piece.distance(shapely.Point(spot[i][:2])) < 12 or math.dist((x, y), spot[i][:2]) < 80 or not fine[k].buffer(4).contains(b) or any(b.intersects(t) for t in taken): continue
                also[i].append([round(x), round(y)]); taken.append(b)
        for i, k in enumerate(own):
            p = info[k]; x, y, to = spot[i]; bx = inside[k].bounds
            items.append({"n": i + 1, "id": k, "en": EN.get(k) or p["en"], "te": TE.get(k) or p["te"], **({"count": 1 + len(p["with"].split(","))} if p.get("with") else {}),
                          "d": path(fine[k]), "at": [round(x), round(y)], **({"to": [round(to[0]), round(to[1])]} if to else {}), **({"also": also[i]} if also[i] else {}),
                          "reach": [round(bx[1]), round(bx[3]), round(bx[2]), round(bx[0])]})

        # the others around it
        around, near = [], []
        for e in whole:
            parts = [fine[k] for k in names if info[k]["p"] == e]
            if e == d or not parts: continue
            g = polys(shapely.union_all(parts).intersection(frame))
            if g.area < 200: continue
            around.append({"id": e, "d": path(g)})
            border = flat(dg.boundary.intersection(whole[e].boundary.buffer(1e-4))); length = border.length * km
            if 0 < length < 5: print("   short border", u["name"]["en"], units[e]["name"]["en"], round(length, 1), "km")
            if length >= 1.5: near.append((e, "district", {**units[e]["name"], **({"te": TE[e]} if e in TE else {})}, g, length, border))
        ap = shapely.union_all(list(inside.values()))
        outside = {s: polys(shapely.intersection(g, wider)) for s, (_, g) in state.items()}
        land = flat(polys(shapely.union_all([polys(shapely.intersection(state_land, wider)), *outside.values()]))).union(ap)
        for s, g in outside.items():
            if g.is_empty: continue
            border = flat(dg).boundary.intersection(flat(g).buffer(2.5 / km)); length = border.length * km
            seen = polys(flat(g).difference(ap.buffer(2)).intersection(frame))
            if length < 5 or seen.is_empty: continue
            text = {"en": "Yanam (Puducherry)", "te": "యానాం (పుదుచ్చేరి)"} if s == "s:34" else {"en": state[s][0]["en"], "te": state[s][0]["te"]}
            near.append((s, "state", text, seen, length, border))
        sea = polys(big.difference(land.buffer(6)).buffer(-14).buffer(20)).difference(ap)
        sea = polys(shapely.union_all([p for p in shapely.get_parts(polys(sea)) if p.area > 9000]))
        coast = flat(dg).boundary.intersection(sea.buffer(22)).length * km if not sea.is_empty else 0
        avoid = shapely.union_all([here.buffer(9), *taken, box(0, H - 95, 400, H), box(W - 90, 0, W, 130)])      # scale bar and arrow stand there
        body = {"id": d, "name": name, "km": round(km, 5), "size": [W, H], "bar": next(b for b in (50, 40, 30, 20, 10, 5, 2) if b / km < 330), "hq": {**hq, "at": [round(hx), round(hy)], **({"about": True} if guess else {})},
                "outline": path(here), "mandals": items, "around": around, "near": []}
        turn = lambda b: round(math.degrees(math.atan2(b.x - here.centroid.x, here.centroid.y - b.y))) % 360
        for k, kind, text, g, length, border in sorted(near, key=lambda t: t[3].area):
            rows = {l: wrap(text[l]) for l in ("en", "te")}; em = max(wide(r) for l in rows for r in rows[l]); n1, n2 = max(map(len, rows.values())), sum(map(len, rows.values()))
            at, s1 = place(g, avoid, em, n1, (32, 29, 26, 23, 20)); at2, s2 = place(g, avoid, em, n2, (27, 24, 21, 18))
            for a, s, n in ((at, s1, n1), (at2, s2, n2)): avoid = avoid.union(box(a[0] - em * s / 2, a[1] - n * s * .6, a[0] + em * s / 2, a[1] + n * s * .6))
            body["near"].append({"id": k, "kind": kind, **text, "lines": rows, **({"area_km2": units[k]["area_km2"]} if kind == "district" else {}), "border_km": round(length), "turn": turn(border.centroid), "at": at, "size": s1, "at2": at2, "size2": s2})
        if coast > 8: body["coast"] = True
        seen = polys(sea.intersection(frame)) if not sea.is_empty else sea
        if seen.area > 9000:
            body["sea"] = path(seen.simplify(2)); body["sea_at"], body["sea_size"] = place(seen, avoid, 7, 2, (40, 34, 28, 22, 18))

        # rivers and large water
        rivers = []
        for en, te in {**line_of, **area_of}:
            g = flat(shapely.union_all(line_of[en, te])).intersection(frame) if line_of[en, te] else shapely.LineString()
            bed = polys(shapely.union_all([polys(flat(w).buffer(.8)) for w in area_of[en, te] if w.intersects(wider)] or [shapely.Polygon()]).intersection(frame))
            if not sea.is_empty: g, bed = g.difference(sea), polys(bed.difference(sea))
            bed = polys(shapely.union_all([p for p in shapely.get_parts(bed) if p.area > 250])).simplify(1.5)
            g = g.difference(bed)
            if g.geom_type == "MultiLineString": g = shapely.line_merge(g)
            g = shapely.union_all([p for p in shapely.get_parts(g) if p.geom_type == "LineString" and p.length > 12]).simplify(2)
            part = shapely.union_all([g, bed.boundary]).intersection(here)
            if part.length >= 90: rivers.append((g.intersection(here).length + bed.boundary.intersection(here).length / 2, en, te, g, bed, part))
        body["rivers"] = []; full = [*taken, box(0, H - 95, 400, H), box(W - 90, 0, W, 130)]
        for length, en, te, g, bed, part in sorted(rivers, key=lambda r: -r[0])[:5]:
            em = max(wide(en), wide(te)) * 23; at = score = keep = None
            for i in range(1, 60):
                p = part.interpolate(i / 60, normalized=True)
                for dx, dy in ((0, -18), (0, 18), (em / 2 + 9, 0), (-em / 2 - 9, 0), (0, -28), (0, 28)):
                    b = box(p.x + dx - em / 2, p.y + dy - 13, p.x + dx + em / 2, p.y + dy + 13)
                    if any(b.intersects(t) for t in full) or not frame.contains(b): continue
                    cost = edges.intersection(b).length + 2 * part.intersection(b).length + .2 * abs(i - 30)
                    if score is None or cost < score: score, at, keep = cost, [round(p.x + dx), round(p.y + dy)], b
            if at: full.append(keep)
            body["rivers"].append({"en": en, "te": te, "through": [i + 1 for i, k in enumerate(own) if part.intersection(fine[k].buffer(4)).length > 24], "d": path(g, False), **({"bed": path(bed)} if not bed.is_empty else {}), **({"at": at} if at else {})})
        wet = [polys(flat(g).buffer(.8)) for g in water if g.intersects(wider)]
        wet = polys(shapely.union_all(wet).intersection(frame).intersection(ap)) if wet else shapely.Polygon()
        wet = polys(shapely.union_all([p for p in shapely.get_parts(wet) if p.area > 250])).simplify(1.5)
        if not wet.is_empty: body["water"] = path(wet)

        # the whole state, small
        a0, b0, a1, b1 = state_land.bounds; q = math.cos(math.radians(16)); f = 400 / ((a1 - a0) * q)
        small = lambda g: shapely.transform(g, lambda a: np.column_stack([(a[:, 0] - a0) * q * f + 5, (b1 - a[:, 1]) * f + 5]))
        body["inset"] = {"size": [410, round((b1 - b0) * f) + 10], "state": path(polys(small(polys(shapely.union_all(list(published.values())).buffer(.002)))).simplify(1.2)), "here": path(polys(small(published[d])).simplify(.8))}
        text = json.dumps(body, ensure_ascii=False, separators=(",", ":")); (OUT / "play/school").mkdir(parents=True, exist_ok=True)
        (OUT / f"play/school/{d[2:]}.json").write_text(text, encoding="utf-8"); size.append(len(text.encode()))
        print(f"{name['en']:28} {size[-1] / 1000:5.1f} KB  {len(items)} outlines, off {off * 100:.2f} %, coast {coast:.0f} km, near {[n['en'] + ' ' + str(n['border_km']) for n in body['near']]}, rivers {[(r['en'], r['through'], 'bed' in r) for r in body['rivers']]}, headquarters {'middle of the mandal' if guess else 'ok'}, beside {sum('to' in m for m in items)}, again {[m['n'] for m in items if 'also' in m]}")
    print("together", round(sum(size) / 1000), "KB, largest", round(max(size) / 1000, 1))
    lesson()


if __name__ == "__main__":
    main()

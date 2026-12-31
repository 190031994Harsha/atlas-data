"""Do the checks find what they should? Builds a small invented data set with planted errors and counts which are found.

    python tools/check_selftest.py          (all names and places here are invented; every number, key and address too)
"""
import gzip, json, shutil, struct, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_common as cc, check_facts, check_pmtiles as pm, check_privacy, check_tiles

FAILED = []


def expect(what: str, ok: bool) -> None:
    print("ok  " if ok else "MISS", what)
    if not ok: FAILED.append(what)


# ---- a tiny writer for tiles, only for this test ----
def vi(n: int) -> bytes:
    out = b""
    while True:
        out += bytes([n & 127 | (128 if n > 127 else 0)]); n >>= 7
        if not n: return out


def fld(no: int, v) -> bytes:
    return vi(no << 3) + vi(v) if isinstance(v, int) else vi(no << 3 | 2) + vi(len(v)) + v


def layer(name: str, feats: list) -> bytes:
    keys, vals, body = [], [], b""
    for tags, kind in feats:
        ids = []
        for k, v in tags.items():
            if k not in keys: keys.append(k)
            if v not in vals: vals.append(v)
            ids += [keys.index(k), vals.index(v)]
        geo = [9, 200, 200] if kind == 1 else [9, 200, 200, 18, 400, 0, 0, 400] + ([15] if kind == 3 else [])
        body += fld(2, fld(2, b"".join(map(vi, ids))) + fld(3, kind) + fld(4, b"".join(map(vi, geo))))
    val = b"".join(fld(4, fld(1, v.encode()) if isinstance(v, str) else fld(5, v)) for v in vals)
    return fld(3, fld(15, 2) + fld(1, name.encode()) + body + b"".join(fld(3, k.encode()) for k in keys) + val + fld(5, 4096))


def archive(path: Path, tiles: dict, zooms: tuple, meta: dict) -> None:
    data, rows = b"", []
    for tid, raw in sorted(tiles.items()):
        z = gzip.compress(raw); rows.append((tid, 1, len(z), len(data))); data += z
    d = vi(len(rows)); last = 0
    for t, *_ in rows: d += vi(t - last); last = t
    d += b"".join(vi(x[1]) for x in rows) + b"".join(vi(x[2]) for x in rows) + b"".join(vi(x[3] + 1) for x in rows)
    root, m = gzip.compress(d), gzip.compress(json.dumps(meta).encode())
    head = b"PMTiles\x03" + struct.pack("<11Q", 127, len(root), 127 + len(root), len(m), 127 + len(root) + len(m), 0, 127 + len(root) + len(m), len(data), len(rows), len(rows), len(rows))
    head += bytes([1, 2, 2, 1, *zooms]) + struct.pack("<4i", 0, 0, 0, 0) + b"\0" + struct.pack("<2i", 0, 0)
    path.write_bytes(head + root + m + data)


def tiles_test(tmp: Path) -> None:
    good = {"attribution": "invented"}
    first = lambda z: sum(4 ** i for i in range(z))
    expect("tile numbers are read correctly", [pm.tile_xyz(first(1) + i) for i in range(4)] == [(1, 0, 0), (1, 0, 1), (1, 1, 1), (1, 1, 0)] and pm.tile_xyz(19078479) == (12, 3423, 1763))
    bad = layer("stops", [({"name": n, "kind": "bus_stop"}, 1) for n in ("INS LEMON", "Ins Lemon", "ins lemon", "Lemon Shar bus stop", "Lemon Crpf Gate", "Lemon Sfc Chicken")]) + layer("pois", [({"name": "Lemon Army Camp", "kind": "attraction"}, 1), ({"name": "Lemon Petroleum Depot", "kind": "fuel"}, 1), ({"name": "Terminal of Lemon", "kind": "industrial"}, 1), ({"name": "Lemon Depot", "kind": "fuel"}, 1), ({"name": "Lemon LPG Limited", "kind": "industrial"}, 1), ({"name": "Lemon Shop"}, 1), ({"name": "Lemon's House"}, 1)]) + \
        layer("roads", [({"name": "Old Cantonment Road", "kind": "minor_road"}, 2)]) + layer("places", [({"name": "Lemon Cantonment", "kind": "locality", "kind_detail": "town"}, 1)]) + \
        layer("landuse", [({"kind": "naval_base"}, 3)]) + layer("boundaries", [({"kind": "country"}, 2), ({"kind": "region"}, 2)])
    clean = layer("pois", [({"name": "Lemon Shop"}, 1), ({"name": "Lemon Military Hotel", "kind": "restaurant"}, 1), ({"name": "Lemon Bus Depot", "kind": "industrial"}, 1), ({"name": "Lemon cold storage", "kind": "industrial"}, 1),
                           ({"name": "Lemon Depot", "kind": "bus_station"}, 1), ({"name": "Lemon Oil Petrol Pump", "kind": "fuel"}, 1), ({"name": "Lemon Auto LPG", "kind": "fuel"}, 1)])
    own = check_tiles.texts(b'\x07\x01{"l":[[1,2,"INS LEMON","Lemon \\"Shop\\""]]}\xff"\x00\xfe"')
    expect("texts of a tile in an own format are all read, whatever stands between them", own >= {"INS LEMON", 'Lemon "Shop"'} and sum(bool(cc.Labels().hit(x)) for x in own) == 1)
    archive(tmp / "base.pmtiles", {first(z): (bad if z == 9 else clean) for z in range(15)}, (0, 14), good)
    archive(tmp / "buildings.pmtiles", {first(13): layer("b", [({"h": 60, "a": 80, "t": 1}, 3)]), first(14): layer("b", [({"h": 60, "a": 80, "t": 77}, 3)])}, (13, 14), good | {"made": "C:\\Users\\Lemon\\x"})
    archive(tmp / "people.pmtiles", {first(z): layer("d", [({"n": 1000}, 1), ({"n": 500}, 1)]) for z in range(3, 13)}, (3, 12), good)
    r = cc.Report("t"); check_tiles.check(tmp, True, 50, r, 2, people=3000); f = {(b, c): (a, n) for (a, b, c), n in r.rows.items()}
    get = lambda file, part: next(((a, n) for (b, c), (a, n) in f.items() if b == file and part in c), None)
    expect("forbidden name is found once, false friends are left alone", get("base.pmtiles", "layer pois: name of the forbidden group military") == ("stop", 1))
    expect("stores of fuel are found in any order of words and with the tag of a pump; pumps, bus depots and cold stores are left alone", get("base.pmtiles", "name of the forbidden group fuel_storage") == ("stop", 4))
    expect("ship names are found in any capitals, on a bus stop too", get("base.pmtiles", "layer stops: name of the forbidden group military") == ("stop", 4))
    expect("initials are found in any capitals, a food shop is left alone", get("base.pmtiles", "layer stops: name of the forbidden group space") == ("stop", 1))
    expect("home of a person", get("base.pmtiles", "home with the name") == ("small", 1))
    expect("forbidden kind", get("base.pmtiles", "forbidden kind") == ("stop", 1))
    expect("foreign border is a stop, state line is not", get("base.pmtiles", "border of a country") == ("stop", 1) and get("base.pmtiles", "border tag") == ("soon", 1))
    expect("building code outside the contract", get("buildings.pmtiles", "outside the contract") is not None)
    expect("private path in the file header", get("buildings.pmtiles", "private path") is not None)
    expect("people dots do not add up", get("people.pmtiles", "dots add up to 1500") is not None)
    (tmp / "trees.pmtiles").write_bytes(b"broken" * 50)
    r = cc.Report("t"); check_tiles.check(tmp, False, 5, r, 1); expect("broken file", ("stop", "trees.pmtiles", "cannot be opened (ValueError)") in r.rows)


def privacy_test() -> None:
    c = cc.personal("mail lemon.person@post.test, builder@bharatatlas.invalid, call 81234 56780 or +91-8123456780, not 98765 43210; n9876543210 80.9876543210 id=9876543210 \"o:n7012345678\" C:\\Users\\lemon\\x /home/user/atlas/ sk-ant-" + "a" * 24)
    expect("one address, two numbers, one path, one key; map ids are no telephone numbers", (c["e-mail address"], c["mobile number"], c["private path"], c["Anthropic key"]) == (1, 2, 1, 1))
    expect("account of the owner in the private repository is allowed only in docs/", check_privacy.level("name or account of the owner", True, "docs/x.md") is None and check_privacy.level("name or account of the owner", True, "app/x.ts") == "soon" and check_privacy.level("name or account of the owner", False, "x") == "stop")


def exceptions_test() -> None:
    """Every exception has a neighbour that must still be found."""
    look = lambda name, t: check_privacy.look(t.encode(), name, None)
    page, press = {"url": "https://office.gov.in/x", "kind": "official"}, {"url": "https://paper.test/x", "kind": "press"}
    office = lambda ways, pages=(page,), i="lemon", **k: {"id": i, "pages": list(pages), "ways": [{"way": w, "value": v} for w, v in ways]} | k
    listed, line = "pipelines/report/data/channels_2026-12-23.json", ("whatsapp", "8123456780")
    f = lambda *o, name=listed: look(name, json.dumps({"channels": o}))
    expect("complaint line of an office with its official page is left alone", not f(office([line, ("mail", "help@gov.in")])))
    expect("the same line without an official page is found", f(office([line], [press])).get("mobile number") == 1)
    expect("a page that only calls itself official does not help", f(office([line], [press | {"kind": "official"}])).get("mobile number") == 1)
    expect("the same line once more in a note is found", f(office([line], note="ask 8123456780")).get("mobile number") == 1)
    expect("a private number beside it is found", f(office([line], officer={"value": "7123456780"})).get("mobile number") == 1)
    expect("the same record in another file is found", f(office([line]), name="out/report/other.json").get("mobile number") == 1)
    expect("an address of another house and an address with first and last name are found", f(office([("mail", "lemon@post.test")])).get("e-mail address") == 1 and f(office([("mail", "lemon.person@office.gov.in")])).get("e-mail address") == 1)
    expect("the one line known from the press: only for this office, this way and this file", not f(office([line], [press], "power-east")) and f(office([("call", line[1])], [press], "power-east")) != {} and f(office([line], [press], "power-west")) != {}
           and f(office([line], [press], "power-east"), name="out/report/index.json") != {})
    copy = "app/src/modules/report/offices.ts"
    real = next(v for v in check_privacy.desk_values((cc.ROOT / listed).read_text("utf-8"), listed) if len(v) == 10)
    expect("the app may repeat a listed line, nothing else, and nowhere else", not look(copy, f"value: '{real}'") and look(copy, f"value: '{real}', x: '8123456780'") == {"mobile number": 1} and look("app/src/x.ts", f"value: '{real}'") == {"mobile number": 1})
    expect("the counted-up number is allowed in a test only, its neighbour nowhere", not look("pipelines/x/test_x.py", "call 91234 56789") and look("pipelines/x/x.py", "call 91234 56789") == {"mobile number": 1} and look("pipelines/x/test_x.py", "call 91234 56780") == {"mobile number": 1})


def facts_test(tmp: Path) -> None:
    root = tmp / "atlas-data"; out = root / "out"
    for d in ("units", "stats/matrix", "stats/unit/state", "projects/item", "problems"): (out / d).mkdir(parents=True)
    w = lambda p, d: (root / p).write_text(json.dumps(d), "utf-8")
    (root / "sources.csv").write_text("id,title,publisher,url,licence,terms_note,retrieved_at,publish\nsrc:press,P,P,https://www.thehindu.com/x,,,2026-12-23,figures\nsrc:office,O,O,https://office.gov.in/x,,,2026-12-23,figures\n", "utf-8")
    box = lambda x: {"type": "Polygon", "coordinates": [[[x, 15], [x + 1, 15], [x + 1, 16], [x, 16], [x, 15]]]}
    ds = [{"id": f"d:{i}", "name": {"en": f"Lemon {i}"}, "parent": "s:28", "centre": [70.5 + i, 15.5], "bbox": [70 + i, 15, 71 + i, 16], "area_km2": 100} for i in range(28)]
    w("out/units/districts.json", ds); w("out/units/states.json", [{"id": "s:28", "name": {"en": "AP"}, "area_km2": 3500}])
    w("out/units/districts.geojson", {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"id": f"d:{i}"}, "geometry": box(70 + i)} for i in range(28)]})
    w("out/units/india.geojson", {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": box(75)}]})
    w("out/stats/metrics.json", [{"key": "population", "unit": "people", "as_of": "2026"}, {"key": "literacy", "unit": "%", "as_of": "2011"}])
    w("out/stats/matrix/district.json", {"metrics": ["population", "literacy"], "units": [d["id"] for d in ds], "values": [[10, 140 if i == 3 else 60 + i] for i in range(28)]})
    fact = lambda **k: {"key": "population", "value": 300, "unit": "people", "as_of": "2026-03", "kind": "official", "source": "src:office"} | k
    w("out/stats/unit/state/28.json", {"id": "s:28", "name": {"en": "AP"}, "facts": [fact(), fact(key="later", as_of="2031"), fact(key="ok_later", as_of="2036", note={"en": "Projection"}), fact(key="share", unit="percent", value=130), fact(key="p", source="src:press")]})
    p = lambda i, n, **k: {"id": f"p:{i}", "name": {"en": n}, "kind": "port", "status": "construction", "at": [70.5, 15.5], "position": "exact", "district": "d:0", "percent": 50, "crore": 100, "confidence": "high"} | k
    w("out/projects/index.json", [p("a", "Lemon Harbour"), p("b", "Lemon Harbour Project"), p("c", "Melon Road Package 3", at=[80.123, 15.123]), p("d", "Melon Road Package 4", at=[70.123, 15.123]), p("e", "Far", at=[15.5, 70.5]), p("f", "Paper", status="announced", percent=40, at=[70.2511, 15.2511])])
    w("out/projects/item/a.json", p("a", "Lemon Harbour") | {"status": "operating", "status_as_of": "2030-01", "updated": "2026-12-23", "today": {"en": "The TDP says it is world-class."}, "timeline": [{"date": "2029-01", "type": "completed", "text": {"en": "x"}, "source": "src:press"}],
      "progress": [{"date": "2026-10", "percent": 86, "source": "src:press"}], "money": [{"crore": 550, "what": "announced", "as_of": "2020", "source": "src:press"}, {"crore": 55000, "what": "revised", "as_of": "2026", "source": "src:press"}]})
    (out / "search").mkdir(); w("out/search/l.json", [["o:n1", "Lemon Naval Dockyard"], ["v:12", "Lemon Cantonment"], ["o:n5", "Lemon Cantonment"], {"id": "o:n2", "en": "Lemon Army Camp"}, {"id": "o:n3", "en": "Lemon Shop", "k": "shop"}])
    (out / "travel").mkdir(); w("out/travel/fuel.json", {"kind": "fuel", "items": [[80.1, 15.1, "Lemon Terminal"], [80.2, 15.1, "Lemon Oil Petrol Pump"], [80.3, 15.1, "Melon Oil Company Railfed Depot"]]})
    w("out/stats/radar2.json", {"items": [{"name": "Lemon Satellite Radar"}, {"name": {"en": "Lemon Radar Station"}}, {"period": {"en": "Satellite radar station Lemon"}}, {"period": {"en": "Satellite radar, beside Lemon Radar"}}]})
    dear = lambda i, spent: w(f"out/projects/item/{i[2:]}.json", {"id": i, "status": "construction", "money": [{"crore": 432.91, "what": "revised", "as_of": "2026", "source": "src:office"}, {"crore": spent, "what": "spent", "as_of": "2026", "source": "src:office"}]})
    dear("p:thimmapuram-gurajanapalli-road", 481.36); dear("p:lemon-road", 481.36)
    (out / "stats/extra").mkdir(); extra = {"metrics": [{"key": "h", "label": {"en": "Lemon satellite radar"}, "period": {"en": "Satellite radar, 2011 to 2015", "te": "ఉపగ్రహ రాడార్, 2011-2015"}, "method": "Height from satellite radar."},
        {"key": "i", "label": {"en": "I"}, "period": {"en": "Satellite radar station of Lemon"}, "method": "Satellite radar, and the Lemon radar."}]}
    w("out/stats/extra/finder.json", extra); w("out/stats/extra/other.json", extra)
    r = cc.Report("f"); check_facts.run(root, r); lines = [f"{a} {b} {c}" for a, b, c in r.rows]
    has = lambda *x: any(all(s in l for s in x) for l in lines)
    for what, parts in {"area of districts and state": ("district areas add up",), "districts do not add up to the state": ("population: districts add up to 280",), "share over 100 in the matrix": ("matrix/district", "outside 0 to 100"),
        "share over 100 in a fact": ("unit/state/28", "percentage outside"), "date in the future": ("unit/state/28", "date in the future"), "official figure from the press": ("marked official or measured",),
        "same project twice": ("the same project twice",), "point in another district": ("outside its district",), "longitude and latitude changed": ("point outside India",), "announced with progress": ("only announced or approved",),
        "marked exact but centre": ("centre of the district",), "list and page differ": ("list and full page differ (status)",), "newest progress": ("not the newest one",), "factor of ten": ("factor of ten",), "completed in the future": ("'completed' in the future",),
        "status in the future": ("status is dated",), "party name": ("political party",), "praise": ("word of praise",), "high confidence from the press": ("confidence is high",), "India cut short": ("stop", "parts of India")}.items():
        expect(what, has(*parts))
    expect("forbidden names in short fields and rows, but not the village", r.rows[("stop", "out/search/l.json", "name of the forbidden group military")] == 2)
    expect("a name with the word, a station, and a second mention are still found", r.rows[("stop", "out/stats/radar2.json", "name of the forbidden group radar")] == 4)
    expect("more spent than the cost: found, except where the paper was looked up", has("item/lemon-road.json", "more spent") and not has("thimmapuram", "more spent"))
    expect("stores of fuel in a list of one kind, but not the pump", r.rows[("stop", "out/travel/fuel.json", "name of the forbidden group fuel_storage")] == 2)
    radar = lambda file: (r.rows[("stop", f"out/stats/extra/{file}.json", "name of the forbidden group radar")], r.rows[("soon", f"out/stats/extra/{file}.json", "text mentions the group radar: read by hand")])
    expect("satellite radar as a method is left alone, a label, a station and a second mention are found, in another file everything", radar("finder") == (2, 1) and radar("other") == (4, 2))
    expect("a marked projection is no error", r.rows[("soon", "out/stats/unit/state/28.json", "date in the future, but neither planned nor marked as a projection")] == 1)
    expect("package 3 and 4 are not called the same", sum("project twice" in l for l in lines) == 1)


def cut_test(tmp: Path) -> None:
    try:
        import osmium  # noqa: F401
    except ImportError:
        print("skip forbidden areas: osmium is not installed"); return
    import check_cut
    first = sum(4 ** i for i in range(14)); w, s, e, n = pm.tile_box(14, 0, 0); half = (e - w) / 2
    xml = '<osm version="0.6">' + "".join(f'<node id="{i + k}" version="1" lon="{x}" lat="{y}"/>' for i, dx in ((1, 0), (11, 1)) for k, (x, y) in enumerate(
        [(w + dx, s), (w + half + dx, s), (w + half + dx, n), (w + dx, n)])) + "".join(f'<way id="{i}" version="1">' + "".join(f'<nd ref="{i + k}"/>' for k in (0, 1, 2, 3, 0)) + f"{t}</way>"
        for i, t in ((1, '<tag k="landuse" v="military"/>'), (11, '<tag k="landuse" v="residential"/>'))) + "</osm>"
    (tmp / "a.osm").write_text(xml)
    for name, l, want in (("buildings.pmtiles", layer("b", [({"h": 60}, 3)]), True), ("places.pmtiles", layer("p", [({"en": "Lemon Shop"}, 1)]), True), ("trees.pmtiles", layer("t", [({"h": 60}, 1)]), False)):
        d = tmp / name[:4]; d.mkdir(); archive(d / name, {first: l}, (14, 14), {})
        r = cc.Report("c"); check_cut.run(tmp / "a.osm", d, r, tmp / "nothing")
        expect(f"{name}: {'left over inside a forbidden area is found' if want else 'trees alone are no finding'}", any(k[0] == "stop" for k in r.rows) == want)
    root = tmp / "root"; (root / "out/projects/item").mkdir(parents=True); (root / "out/projects/item/lemon.json").write_text(json.dumps({"id": "p:lemon", "at": [w + half / 2, (s + n) / 2]}), "utf-8")
    seen = []
    for local in (False, True):
        r = cc.Report("c"); check_cut.run(tmp / "a.osm", tmp / "nothing", r, root, local); seen.append([k[1] for k in r.rows if k[0] == "stop"])
    expect("a project inside such an area is found; the public log says only its folder", seen == [["out/projects/item/ (file not named)"], ["out/projects/item/lemon.json"]])


if __name__ == "__main__":
    t = Path(tempfile.mkdtemp())
    try:
        (t / "tiles").mkdir(); tiles_test(t / "tiles"); privacy_test(); exceptions_test(); facts_test(t); (t / "cut").mkdir(); cut_test(t / "cut")
    finally:
        shutil.rmtree(t)
    print("RESULT:", f"{len(FAILED)} missed" if FAILED else "every planted error was found"); sys.exit(bool(FAILED))

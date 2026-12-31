"""All names here are invented. Never put a real site into this file."""
import pytest
from pipelines.common.no_label import NoLabel

R = NoLabel()
DROP = [
    {"landuse": "military"}, {"military": "office", "name": "Blue Hill Office"}, {"building": "barracks"},
    {"aeroway": "aerodrome", "aerodrome:type": "military/public", "name": "Lemon Field"},
    {"name": "Lemon Hill Army Camp", "amenity": "school"}, {"name": "INS Mangotree", "building": "yes"},
    {"name": "Air-Force Station Lemon"}, {"name": "AIRFORCE gate"}, {"place": "locality", "name": "Lemon Naval Base"},
    {"highway": "bus_stop", "name": "Lemon Naval Gate"}, {"amenity": "bank", "operator": "Lemon Navy Trust"},
    {"name:te": "నిమ్మ నౌకాదళ కేంద్రం"}, {"name": "Lemon Cantt"},
    {"place": "village", "landuse": "military", "name": "Lemon"},
    {"name": "Lemon Hill Base Camp"}, {"name": "9th Battalion Lemon", "amenity": "police"}, {"name": "Lemon Special Forces Office"}, {"name": "Lemon CISF Quarters"}, {"name": "Lemon Police Camp Ground"},
    {"man_made": "radar"}, {"man_made": "tower", "tower:type": "radar"}, {"tourism": "attraction", "name": "Lemon Radar"},
    {"man_made": "storage_tank"}, {"man_made": "storage_tank", "content": "oil"}, {"industrial": "oil"},
    {"name": "Lemon LPG Bottling Plant", "landuse": "industrial"}, {"name": "Lemon Oil Terminal"},
    # stores of fuel: any order, words between, and not saved by the tag of a pump or a shop
    {"name": "Lemon Gas Storage"}, {"name": "Lemon Oil Company Melon Railfed Depot"}, {"name": "Terminal of the Lemon Petroleum Company"}, {"name": "Lemon Onshore Terminal"}, {"name": "Lemon Oil Jetty"},
    {"amenity": "fuel", "name": "Lemon Fuel Depot"}, {"amenity": "fuel", "name": "Lemon Terminal"}, {"shop": "gas", "name": "Lemon LPG Storage and Sale"}, {"shop": "gas", "name": "Lemon Bottling"},
    {"landuse": "industrial", "name": "Lemon Installation"}, {"man_made": "works", "name": "Lemon Tank Farm"}, {"man_made": "works", "name": "Lemon LPG Private Limited"}, {"amenity": "ferry_terminal", "name": "LNG Berth"},
    {"landuse": "industrial", "name": "Lemon", "operator": "Lemon Terminals"}, {"k": "factory", "en": "Lemon Depot"}, {"kind": "industrial", "name": "Lemon Terminal"}, {"k": "fuel", "te": "నిమ్మ డిపో"},
    {"name": "Lemon Explosives Pvt Ltd"},
    {"power": "plant", "plant:source": "nuclear"}, {"name": "Lemon Atomic Power Project"},
    {"name": "Lemon Uranium Mine", "landuse": "quarry"}, {"resource": "uranium"},
    {"name": "Lemon Space Centre"}, {"aeroway": "launchpad"}, {"name": "ISRO Lemon"},
    {"name": "Intelligence Bureau, Lemon"}, {"barrier": "border_fence"},
]
KEEP = [
    {"amenity": "fuel", "name": "Lemon Petrol Pump", "brand": "Lemon Oil"}, {"amenity": "fuel", "name": "Lemon Auto LPG"}, {"amenity": "fuel", "name": "Lemon Oil, near Bus Depot"},
    {"amenity": "fuel", "name": "Lemon Oil opposite LSRTC Depot"}, {"amenity": "bus_station", "name": "Lemon Depot"}, {"landuse": "industrial", "name": "Lemon Bus Depot"}, {"landuse": "industrial", "name": "Lemon Cold Storage"},
    {"shop": "trade", "name": "Lemon Timber Depot"}, {"landuse": "industrial", "industrial": "port", "name": "Lemon Container Terminal"}, {"aeroway": "terminal", "name": "Lemon Terminal"}, {"shop": "gas", "name": "Lemon LPG Agency"},
    {"man_made": "works", "name": "Lemon Oil Mill"}, {"place": "suburb", "name": "Defence Colony"}, {"place": "neighbourhood", "name": "Lemon Navy Colony"},
    {"highway": "residential", "name": "Old Cantonment Road"}, {"highway": "primary", "name": "Navy Road"},
    {"man_made": "water_tower", "name": "Lemon Tank"}, {"man_made": "storage_tank", "content": "water"},
    {"railway": "station", "name": "Lemon Cantonment"}, {"railway": "station", "name": "Lemon Town"},
    {"amenity": "hospital", "name": "Salvation Army Hospital"}, {"amenity": "restaurant", "name": "Lemon Military Hotel"},
    {"name": "Navyuga Lemon Office"}, {"name": "Inspection Bungalow"},
    {"name": "Insight School"}, {"military": "no", "name": "Lemon Fort"}, {"shop": "books", "name": "Lemon Magazine Shop"},
    {"aeroway": "aerodrome", "aerodrome": "international", "name": "Lemon Airport"}, {"power": "plant", "plant:source": "solar"},
    {"name": "Harmony School"}, {"name": "Base Camp Restaurant", "amenity": "restaurant"}, {"name": "Lemon Police Station", "amenity": "police"}, {"name": "Lemon Special School"}, {"amenity": "place_of_worship", "name": "Lemon Temple"}, {"industrial": "food"},
]


@pytest.mark.parametrize("tags", DROP, ids=str)
def test_dropped(tags):
    assert R.clean(tags) is None


@pytest.mark.parametrize("tags", KEEP, ids=str)
def test_kept(tags):
    assert R.clean(tags) == tags


def test_cut_only_for_cut_groups():
    assert R.verdict({"landuse": "military"}).cut
    assert not R.verdict({"industrial": "oil"}).cut


def test_strip():
    assert R.clean({"aeroway": "runway", "ref": "09/27", "surface:strength": "9", "pcn": "50"}) == {"aeroway": "runway", "ref": "09/27"}
    assert R.clean({"amenity": "laboratory", "name": "Lemon Lab", "biosafety": "3"}) == {"amenity": "laboratory", "name": "Lemon Lab"}
    assert R.clean({"amenity": "laboratory", "name": "Lemon BSL-4 Lab"}) == {"amenity": "laboratory"}


def test_contacts():
    from pipelines.common.no_label import without_contacts
    assert without_contacts({"shop": "yes", "name": "Lemon Shop 98765 43210", "phone": "1", "contact:email": "a"}) == {"shop": "yes"}
    assert without_contacts({"name": "Lemon Shop 24/7", "ref": "1234567890"}) == {"name": "Lemon Shop 24/7", "ref": "1234567890"}
    assert without_contacts({"building": "yes", "addr:housenumber": "098765 43210", "addr:street": "Lemon Road"}) == {"building": "yes", "addr:street": "Lemon Road"}


def test_names_against_the_outline():
    from pipelines.common.no_label import without_contacts
    assert without_contacts({"waterway": "river", "name:en": "Lemon River (Disputed Border)", "name": "Lemon River"}) == {"waterway": "river", "name": "Lemon River"}


def test_names_go_when_a_part_touches(tmp_path):
    osmium = pytest.importorskip("osmium")
    from pipelines.common.osm_filter import run
    pts = {1: (0, 0), 2: (.02, 0), 3: (.02, .02), 4: (0, .02), 5: (-.05, -.05), 6: (.07, -.05), 7: (.07, .07), 8: (-.05, .07), 9: (-.05, .01), 10: (.07, .01), 11: (-.05, .09), 12: (.07, .09)}
    ways = {1: ([1, 2, 3, 4, 1], {"landuse": "military"}), 2: ([5, 6, 7, 8, 5], {"leisure": "park", "name": "Lemon Park"}), 3: ([9, 10], {"highway": "service", "name": "Lemon Lane"}),
            4: ([9, 10], {"waterway": "river", "name": "Lemon River"}), 5: ([11, 12], {"highway": "service", "name": "Far Lane"})}
    src, dst = tmp_path / "a.osm", tmp_path / "b.osm.pbf"
    src.write_text("\n".join(['<osm version="0.6">'] + [f'<node id="{i}" version="1" lon="{80 + x}" lat="{16 + y}"/>' for i, (x, y) in pts.items()] + [
        f'<way id="{i}" version="1">' + "".join(f'<nd ref="{r}"/>' for r in refs) + "".join(f'<tag k="{k}" v="{v}"/>' for k, v in tags.items()) + "</way>" for i, (refs, tags) in ways.items()] + ["</osm>"]))
    run(str(src), str(dst))
    got = {o.id: {t.k: t.v for t in o.tags} for o in osmium.FileProcessor(str(dst)) if o.is_way() and len(o.tags)}
    assert got == {2: {"leisure": "park"}, 3: {"highway": "service"}, 4: {"waterway": "river", "name": "Lemon River"}, 5: {"highway": "service", "name": "Far Lane"}}


def test_border_names():
    from pipelines.common.no_label import without_border_names as f
    for name in ("Line of Control", "Lemon Line of Actual Control", "Bangladesh - India", "India–Nepal", "International Boundary", "LoC"):
        assert f({"waterway": "river", "name": name, "name:en": name}) == {"waterway": "river"}
    for tags in ({"highway": "primary", "name": "Boundary Road"}, {"waterway": "river", "name": "Lemon River"}, {"place": "village", "name": "Borderpalle"}):
        assert f(tags) == tags


def test_plain_names():
    assert R.name_ok("Lemon Town") and not R.name_ok("Lemon Missile Works")
    assert R.name_ok("Lemon Depot", k="shop") and not R.name_ok("Lemon Depot", k="factory") and not R.name_ok("Lemon Depot", k="fuel", amenity="fuel")
    assert R.name_ok("Lemon Cantonment", place="town") and not R.name_ok("Lemon Cantonment")
    assert list(R.keep([{"n": "Lemon"}, {"n": "Lemon Ordnance Factory"}], name=lambda r: r["n"])) == [{"n": "Lemon"}]


def test_osm_file(tmp_path):
    osmium = pytest.importorskip("osmium")
    from pipelines.common.osm_filter import cut_areas, leaks, run
    xml = ['<osm version="0.6">']
    pts = {1: (0, 0), 2: (.02, 0), 3: (.02, .02), 4: (0, .02), 5: (.01, .01), 6: (.05, .05), 7: (-.02, .011), 8: (.012, .011),
           9: (.005, .005), 10: (.006, .005), 11: (.006, .006), 12: (.04, .011), 13: (.013, .011), 14: (.011, .011), 15: (.07, .07), 16: (.07, .071), 17: (.071, .07)}
    names = {5: "Lemon Shop", 6: "Melon Shop"}
    for i, (x, y) in pts.items():
        t = f'<tag k="shop" v="yes"/><tag k="name" v="{names[i]}"/>' if i in names else ""
        xml.append(f'<node id="{i}" version="1" lon="{80 + x}" lat="{16 + y}">{t}</node>')
    ways = {1: ([1, 2, 3, 4, 1], {"landuse": "military"}), 2: ([9, 10, 11, 9], {"building": "yes"}), 3: ([15, 16, 17, 15], {"building": "yes"}),
            4: ([14, 8, 13, 12], {"highway": "primary", "name": "Through Road", "ref": "LM 1"}), 5: ([9, 5, 11], {"highway": "service", "name": "Inner Road"}),
            6: ([6, 15], {"highway": "service", "name": "Outer Road"})}
    for i, (refs, tags) in ways.items():
        xml.append(f'<way id="{i}" version="1">' + "".join(f'<nd ref="{r}"/>' for r in refs) + "".join(f'<tag k="{k}" v="{v}"/>' for k, v in tags.items()) + "</way>")
    src, dst = tmp_path / "a.osm", tmp_path / "b.osm.pbf"
    src.write_text("\n".join(xml + ["</osm>"]))
    assert len(cut_areas(src)) == 1
    run(str(src), str(dst))
    got = {(o.type_str(), o.id): {t.k: t.v for t in o.tags} for o in osmium.FileProcessor(str(dst)) if len(o.tags)}
    assert got == {("n", 6): {"shop": "yes", "name": "Melon Shop"}, ("w", 3): {"building": "yes"},
                   ("w", 4): {"highway": "primary", "ref": "LM 1"}, ("w", 6): {"highway": "service", "name": "Outer Road"}}
    assert not leaks(dst)


def test_homes_lose_their_names():
    from pipelines.common.no_label import without_home_names as f
    assert f({"building": "house", "name": "Lemon Nilayam", "addr:street": "Melon Road"}) == {"building": "house"}
    assert f({"building": "yes", "name": "Lemon's House"}) == {"building": "yes"}
    for tags in ({"building": "house", "tourism": "museum", "name": "Lemon Birthplace"}, {"building": "apartments", "name": "Lemon Towers"}, {"highway": "residential", "name": "Lemon's Home"},
                 {"building": "school", "name": "Lemon School"}, {"amenity": "social_facility", "name": "Lemon Old Age Home"}, {"place": "village", "name": "Lemon"}):
        assert f(tags) == tags


def test_ship_names_in_any_capitals():
    for name in ("INS Lemon", "INS LEMON", "Ins Lemon", "ins lemon"):
        assert not R.name_ok(name) and R.clean({"highway": "bus_stop", "name": name}) is None and R.clean({"amenity": "bus_station", "name": name}) is None
        assert R.clean({"highway": "residential", "name": name + " Road"})
    assert R.name_ok("Insurance Office") and R.name_ok("Lemon Inspection Bungalow")


def test_initials_in_any_capitals():
    """Initials of the services and laboratories, as mappers write them; a food shop is no missile command."""
    for w in ("CRPF", "BSF", "IAF", "NPCIL", "BARC", "UCIL", "SDSC", "SHAR", "ISRO", "CISF"):
        for name in (f"Lemon {w} Gate", f"Lemon {w.title()} Gate", f"lemon {w.lower()} gate"):
            assert not R.name_ok(name) and R.clean({"highway": "bus_stop", "name": name}) is None, w
    assert R.clean({"amenity": "fast_food", "name": "Lemon Sfc Chicken"}) and R.name_ok("Lemon Sharma Stores")
    for w in ("NPCIL", "SDSC"): assert R.verdict({"place": "village", "name": f"{w.title()} Lemon"}).groups       # only the first group forgives settlements

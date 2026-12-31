"""python -m unittest pipelines.live.test_storms      (no internet; the numbers are cut from the real files of GDACS and IBTrACS, October and November 2026)"""
import json, unittest
from unittest import mock
from . import common, storms
from .feeds import cyclones

W, G = "http://www.w3.org/2003/01/geo/wgs84_pos#", "http://www.gdacs.org"
RSS = f"""<rss xmlns:geo="{W}" xmlns:gdacs="{G}"><channel><item><geo:Point><geo:lat>15.9</geo:lat><geo:long>87.2</geo:long></geo:Point><gdacs:eventtype>TC</gdacs:eventtype>
<gdacs:iscurrent>true</gdacs:iscurrent><gdacs:eventid>1001345</gdacs:eventid><gdacs:episodeid>3</gdacs:episodeid><gdacs:eventname>ARNAB-26</gdacs:eventname>
<gdacs:todate>Mon, 26 Oct 2026 12:00:00 GMT</gdacs:todate></item></channel></rss>"""
JTWC = "<rss><channel><item><title>Current Northwest Pacific/North Indian Ocean* Tropical Systems</title><description>{}</description></item></channel></rss>"
TCW = """WTIO51 PGTW 261500
2026102612 05B ARNAB      003  01 265 11 SATL 030
T000 159N 0872E 080 R034 110 NE QD 090 SE QD 080 SW QD 035 NW QD
T012 161N 0848E 089
T024 161N 0830E 119
T036 164N 0823E 070
AMP
0526102606 153N 884E  64
0526102612 159N 872E  80
"""


def disc(x, y, r):
    import math
    return {"type": "Polygon", "coordinates": [[[x + r * math.cos(a * math.pi / 180), y + r * math.sin(a * math.pi / 180)] for a in range(361)]]}


def part(kind, label, date, shape, **more):
    return {"type": "Feature", "geometry": shape, "properties": {"Class": kind, "polygonlabel": label, "polygondate": date, "source": "JTWC", **more}}


def episode(cone=True):
    """Episode 3 of Arnab: positions, one line of each kind, two wind areas, one dot (no such wind) and a cut-down cone."""
    known = "2026-10-26T12:00:00"
    spots = [("26/10 00:00", 89.1, 16.0), ("26/10 06:00", 88.4, 15.3), ("26/10 12:00", 87.2, 15.9), ("27/10 00:00", 84.8, 16.1), ("27/10 12:00", 83.0, 16.1), ("28/10 00:00", 82.3, 16.4), ("28/10 12:00", 81.9, 17.6)]
    f = [part("Point_Centroid", "Centroid", None, {"type": "Point", "coordinates": [81.8, 16.4]}), part("Poly_Green", "60 km/h", None, disc(85.5, 17, 3)),
         part("Poly_Green", "60 km/h", known, disc(87.2, 15.9, 1.6)), part("Poly_Red", "120 km/h", known, disc(87.2, 15.9, 0.8)), part("Poly_Red", "120 km/h", "2026-10-28T12:00:00", disc(81.9, 17.6, 0.0001)),
         part("Line_Line_0", "HU", known, {"type": "LineString", "coordinates": [[83.0, 16.1], [82.3, 16.4]]}, forecast=True)]
    f += [part(f"Point_Polygon_Point_{n}", f"{t} UTC", known, disc(x, y, 0.03)) for n, (t, x, y) in enumerate(spots)]
    if cone:
        f.append(part("Poly_Cones", "Uncertainty Cones", known, {"type": "Polygon", "coordinates": [[[87.2, 15.65], [84.8243, 15.6827], [83.0, 15.466], [80.2, 17.5], [82, 19.4], [84.8, 16.7], [87.2, 16.15], [87.2, 15.65]]]}))
    return {"type": "FeatureCollection", "features": f}


def answers(rss=RSS, jtwc=JTWC.format(""), shapes=None, tcw=TCW):
    def fetch(url, **_):
        for key, body in (("jtwc.rss", jtwc), (".tcw", tcw), ("gdacs.org/xml/rss.xml", rss), ("getgeometry", json.dumps(shapes) if shapes else None)):
            if key in url:
                if body is None:
                    raise common.FeedError(f"{key}: http 503")
                return body.encode()
        raise AssertionError(url)
    clock = common.dt.datetime(2026, 10, 26, 16, tzinfo=common.dt.timezone.utc)
    return mock.patch.multiple(cyclones, fetch=fetch, fetch_json=lambda url, **k: json.loads(fetch(url)), now=lambda: clock)


LIVE = JTWC.format("&lt;a href='https://www.metoc.navy.mil/jtwc/products/io0526.tcw'&gt;")


class Shapes(unittest.TestCase):
    def test_episode(self):
        g = cyclones.parse_geometry(episode())
        self.assertEqual((g["known_until"], len(g["points"]), sum(p["known"] for p in g["points"])), ("2026-10-26T12:00:00Z", 7, 3))
        self.assertEqual(g["points"][2], {"time": "2026-10-26T12:00:00Z", "at": [87.2, 15.9], "known": True})
        self.assertEqual([(a["time"], a["kmh"]) for a in g["areas"]], [("2026-10-26T12:00:00Z", 60), ("2026-10-26T12:00:00Z", 120)])  # neither the sum of all times nor the dot
        self.assertLess(len(g["areas"][0]["shape"]["coordinates"][0]), 40)
        self.assertEqual(g["cone"]["coordinates"][0][0], g["cone"]["coordinates"][0][-1])

    def test_year_changes(self):
        f = [part("Poly_Cones", "", "2026-12-31T18:00:00", disc(85, 12, 1)), part("Point_Polygon_Point_0", "31/12 18:00 UTC", None, disc(85, 12, .03)), part("Point_Polygon_Point_1", "01/01 06:00 UTC", None, disc(84, 12, .03))]
        self.assertEqual([p["time"] for p in cyclones.parse_geometry({"features": f})["points"]], ["2026-12-31T18:00:00Z", "2027-01-01T06:00:00Z"])

    def test_unknown_form(self):
        for bad in ({}, {"features": [part("Poly_Cones", "", "2026-10-26T12:00:00", disc(85, 12, 1))]}):
            with self.assertRaises(common.FeedError): cyclones.parse_geometry(bad)

    def test_first_town_counts(self):
        at = lambda h, x, y: {"time": f"2026-10-2{7 + h // 24}T{h % 24:02}:00:00Z", "at": [x, y]}
        track = [at(0, 83.6, 16.7), at(12, 82.0, 16.7), at(24, 80.0, 16.7)]; near = cyclones.closest(track); list_ = cyclones.towns(track)
        self.assertEqual(near["place"]["en"], "Eluru"); self.assertEqual(near["km"], min(t["km"] for t in list_))  # "closest" means closest
        self.assertEqual([t["time"] for t in list_], sorted(t["time"] for t in list_)); self.assertLessEqual(len(list_), 6)
        self.assertNotIn("open", near); half = cyclones.closest(track[:2]); self.assertTrue(half["open"])  # the forecast ends before the centre has passed
        self.assertIn("may come closer later", cyclones.texts(half, None)["en"])


class Feed(unittest.TestCase):
    def test_no_storm_needs_both(self):
        empty = f'<rss xmlns:gdacs="{G}"><channel/></rss>'
        with answers(rss=empty): self.assertEqual(cyclones.run({})["items"], [])
        for lost in ({"rss": None}, {"rss": empty, "jtwc": None}):
            with answers(**lost), self.assertRaises(common.FeedError): cyclones.run({})

    def test_both(self):
        with answers(jtwc=LIVE, shapes=episode()): (i,) = cyclones.run({})["items"]
        self.assertEqual((i["id"], i["cone_by"], i["by"], len(i["areas"]), i["level"]), ("tc:05B:2026", "src:gdacs", "src:jtwc", 2, 3))
        self.assertIn("may come closer later", i["text"]["en"])  # the sample ends before the centre has passed
        self.assertTrue(i["nearest"]["open"]); self.assertIn("IMD uses three minutes", i["text"]["en"]); self.assertNotIn("landfall", i["text"]["en"].lower())
        self.assertEqual(i["title"]["en"], "Arnab: cyclone")

    def test_without_cone(self):
        with answers(jtwc=LIVE, shapes=episode(cone=False)): (i,) = cyclones.run({})["items"]
        self.assertIsNone(i["cone"]); self.assertIsNone(i["cone_by"]); self.assertEqual(len(i["track"]), 4)

    def test_shapes_lost(self):
        with answers(jtwc=LIVE): f = cyclones.run({})
        self.assertIsNone(f["items"][0]["cone"]); self.assertTrue(f["missing"])
        with answers(): f = cyclones.run({})
        self.assertNotIn("track", f["items"][0]); self.assertEqual(f["items"][0]["at"], [87.2, 15.9])

    def test_old_cone_is_not_put_on_a_new_track(self):
        newer = TCW.replace("2026102612 05B", "2026102618 05B")
        with answers(jtwc=LIVE, tcw=newer, shapes=episode()): (i,) = cyclones.run({})["items"]
        self.assertIsNone(i["cone"]); self.assertEqual(i["areas"], [])

    def test_gdacs_alone(self):
        with answers(jtwc=None, shapes=episode()): f = cyclones.run({})
        (i,) = f["items"]
        self.assertEqual((i["id"], len(i["past"]), len(i["track"]), i["by"]), ("gdacs:1001345", 3, 5, "src:gdacs"))
        self.assertNotIn("kmh", i["track"][0]); self.assertNotIn("wind about", i["text"]["en"]); self.assertTrue(f["missing"])


class LookBack(unittest.TestCase):
    ROW = {"IFLAG": "O____", "USA_LAT": "15.8", "USA_LON": "81.7", "USA_WIND": "50", "NEWDELHI_WIND": "50", "ISO_TIME": "2025-10-28 12:00:00", "TRACK_TYPE": "main"}

    def test_track(self):
        track, provisional = storms.real_track([self.ROW, self.ROW | {"IFLAG": "P____"}, self.ROW | {"USA_WIND": " ", "NEWDELHI_WIND": " "}])
        self.assertEqual(track, [{"time": "2025-10-28T12:00:00Z", "at": [81.7, 15.8], "kmh": 93, "imd_kmh": 93}, {"time": "2025-10-28T12:00:00Z", "at": [81.7, 15.8]}]); self.assertFalse(provisional)
        self.assertTrue(storms.real_track([self.ROW | {"TRACK_TYPE": "PROVISIONAL"}])[1])

    def test_files(self):
        index = json.loads((storms.OUT / "index.json").read_text("utf-8"))["storms"]
        self.assertEqual({s["id"]: s["provisional"] for s in index}, {"arnab-2026": True, "murasu-2026": True, "montha-2025": False})
        for s in index:
            path = storms.OUT / f"{s['id']}.json"; self.assertLess(path.stat().st_size, 60_000)
            d = json.loads(path.read_text("utf-8")); known = [f["known_until"] for f in d["forecasts"]]; self.assertEqual(known, sorted(set(known)))
            words = json.dumps(d).lower(); self.assertFalse([w for w in ("death", "killed", "damage", "landfall") if w in words])
            recorded = {p["time"]: p["at"] for p in d["track"]}
            for f in d["forecasts"]:  # what GDACS called known then lies near what was recorded later
                last = [p for p in f["points"] if p["known"]][-1]; self.assertEqual(last["time"], f["known_until"])
                self.assertLess(common.km(*last["at"], *recorded[last["time"]]), 75, (s["id"], f["episode"]))

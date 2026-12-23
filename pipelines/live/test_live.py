"""python -m unittest pipelines.live.test_live      (no internet needed; short made-up samples in the form of the real files)"""
import json, tempfile, unittest
from pathlib import Path
from unittest import mock
from . import common, history
from .feeds import air, alerts, cyclones, fires, news, tirumala, weather
from .no_label import name_ok
from .places import PLACES

CAP = """<cap:alert xmlns:cap="urn:oasis:names:tc:emergency:cap:1.2"><cap:sender>SDMA</cap:sender><cap:sent>2026-12-10T07:29:26+05:30</cap:sent>
<cap:status>{status}</cap:status><cap:msgType>Alert</cap:msgType><cap:info><cap:language>en-IN</cap:language><cap:event>Lightning</cap:event><cap:severity>Severe</cap:severity>
<cap:certainty>Likely</cap:certainty><cap:effective>2026-12-10T07:30:00+05:30</cap:effective><cap:expires>2026-12-10T09:30:00+05:30</cap:expires>
<cap:headline>Lightning over abc-firstplace, xyz-secondplace mandals . Take care.</cap:headline><cap:area><cap:areaDesc>abc-firstplace, xyz-secondplace mandals </cap:areaDesc></cap:area></cap:info></cap:alert>"""
TCW = """WTIO51 PGTW 230900
2026122306 08B TESTNAME   003  01 220 06 SATL 060
T000 125N 0860E 065 R064 015 NE QD 020 SE QD 020 SW QD 010 NW QD R034 110 NE QD 090 SE QD 080 SW QD 035 NW QD
T012 136N 0850E 075 R034 100 NE QD 080 SE QD 060 SW QD 030 NW QD
T024 150N 0835E 040
AMP
0826122300 120N0865E  60
0826122306 125N 860E  65
"""
TTD = """<item><title>Total pilgrims who had darshan on 02.12.2026: 71,234</title><link>https://example.org/a</link><pubDate>Thu, 03 Dec 2026 03:03:11 +0000</pubDate>
<description><![CDATA[<p>x</p>Tonsures: 27,148Hundi: 5.93 CR Approx. Darshan Time for Sarvadarshanam (without SSD Tokens)...20 H. ]]></description></item>"""


class Parsers(unittest.TestCase):
    def test_warning(self):
        with mock.patch.object(alerts, "fetch", lambda *a, **k: CAP.format(status="Actual").encode()):
            e = alerts.read("1")
        self.assertEqual(e["title"], {"en": "Lightning: Firstplace, Secondplace mandals", "te": "పిడుగులు"})
        self.assertEqual((e["from"], e["until"], e["level"]), ("2026-12-10T02:00:00Z", "2026-12-10T04:00:00Z", 2))

    def test_telugu_title_names_the_mandals(self):
        units = [{"id": "m:1", "name": {"en": "First Place", "te": "ఒకటి"}, "centre": [79.0, 14.0]}, {"id": "m:2", "name": {"en": "Secondplace", "te": "రెండు"}, "centre": [79.1, 14.1]}]
        entry = {"event": "Lightning", "area": "Firstplace, Secondplace mandals", "units": []}
        with mock.patch.object(common, "_mandals", units):
            self.assertEqual(alerts.telugu_title(entry, [[79.0, 14.0]]), "పిడుగులు: ఒకటి, రెండు మండలాలు")
            self.assertEqual(alerts.telugu_title(entry | {"area": "Elsewhere Mandal"}, [[79.0, 14.0]]), "పిడుగులు")

    def test_every_heat_point_has_a_district(self):
        box = {"type": "Polygon", "coordinates": [[[80, 15], [81, 15], [81, 16], [80, 16], [80, 15]]]}; u = common.Units.__new__(common.Units); u.rows = [("d:1", {"en": "X"}, box, (80, 15, 81, 16))]
        table = "latitude,longitude,acq_date,acq_time,confidence,frp,daynight\n15.5,80.5,2026-12-23,837,nominal,2.8,D\n17.5,80.5,2026-12-23,837,nominal,2.8,D\n"
        with mock.patch.object(fires, "fetch", lambda *a, **k: table.encode()), mock.patch.object(common, "_units", u), mock.patch.object(common, "_state", [box]):
            items = fires.run({})["items"]
        self.assertEqual([i["units"] for i in items], [["d:1"], ["d:1"]])  # one point inside, seen in the files of both satellites

    def test_history_only_grows(self):
        a = {"id": "sachet:1", "event": "Lightning", "title": {"en": "L"}, "units": ["d:1"], "from": "2026-12-10T02:00:00Z", "until": "2026-12-10T04:00:00Z", "level": 2}
        fire = {"time": "2026-12-23T08:37:00Z", "units": ["d:1"]}; river = {"id": "r:1", "time": "2026-12-23", "flow": 5.0}
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t)
            history.remember(folder, {"alerts": {"items": [a]}, "fires": {"items": [fire, fire]}, "rivers": {"items": [river]}})
            history.remember(folder, {"alerts": {"items": [], "ended": [{k: a[k] for k in ("id", "title", "from", "until", "level")}, a | {"id": "sachet:2"}]}, "fires": {"items": [fire]}})
            kept = json.loads((folder / "history/alerts-2026-12.json").read_text("utf-8"))["items"]; daily = json.loads((folder / "history/daily-2026-12.json").read_text("utf-8"))
        self.assertEqual([(i["id"], i["event"]) for i in kept], [("sachet:1", "Lightning"), ("sachet:2", "Lightning")])
        self.assertEqual((daily["fires"], daily["rivers"]), ({"2026-12-23": {"d:1": 2}}, {"2026-12-23": {"r:1": 5.0}}))

    def test_exercise_is_not_a_warning(self):
        with mock.patch.object(alerts, "fetch", lambda *a, **k: CAP.format(status="Exercise").encode()):
            self.assertIsNone(alerts.read("1"))

    def test_storm(self):
        s = cyclones.parse_tcw(TCW)
        self.assertEqual((s["id"], s["name"], len(s["track"]), len(s["past"])), ("08B", "Testname", 3, 2))
        self.assertEqual(s["track"][1]["at"], [85.0, 13.6]); self.assertEqual(s["track"][1]["time"], "2026-12-23T18:00:00Z")
        ring = cyclones.cone(s["track"])["coordinates"][0]
        self.assertEqual(ring[0], ring[-1]); self.assertTrue(common._in_ring(85.0, 13.7, ring))
        with self.assertRaises(common.FeedError): cyclones.parse_tcw("something else")

    def test_tirumala(self):
        d = tirumala.parse(TTD)
        self.assertEqual((d["day"], d["pilgrims"], d["wait_h"], d["tonsures"]), ("2026-12-02", 71234, [20], 27148))
        self.assertIsNone(tirumala.parse("<item><title>A festival notice</title></item>"))

    def test_no_label_words(self):
        for bad in ("Naval show on the beach", "New radar for the state", "ISRO to launch"): self.assertFalse(name_ok(bad))
        for good in ("Navya wins a medal in Guntur", "Rain likely in Nellore", "Collector visits school"): self.assertTrue(name_ok(good))

    def test_headlines(self):
        def line(title, url="https://example.org/x", lang=""):
            row = [""] * 27; row[1], row[3], row[4], row[25], row[26] = "20261223144500", "example.org", url, lang, f"<PAGE_TITLE>{title}</PAGE_TITLE>"; return row
        e = news.entry(line("New bus station opens in Vizag next week , says minister | Example News"), False)
        self.assertEqual((e["title"]["en"], e["place"]), ("New bus station opens in Vizag next week, says minister", "visakhapatnam"))
        self.assertIsNone(news.entry(line("New bus station opens in Pune next week"), False))
        self.assertIsNone(news.entry(line("Man arrested in Guntur after a quarrel in the market"), False))
        self.assertIsNone(news.entry(line("Naval parade in Vizag draws a large crowd"), False))
        for slogan in ("ఏపీలో డబుల్‌ ఇంజిన్‌ సర్కార్‌.. ట్రిపుల్‌ ఇంజిన్‌ స్పీడ్‌తో దూసుకెళ్తోంది: సీఎం చంద్రబాబు", "ఏపీలో కొత్త పరిశ్రమలు వస్తాయి: మంత్రి ఒకరు"):
            self.assertIsNone(news.entry(line(slogan, lang="srclc:tel;eng:Moses"), True))
        self.assertEqual(news.entry(line("విజయవాడలో కొత్త గ్రంథాలయం ప్రారంభం", lang="srclc:tel;eng:Moses"), True)["place"], "vijayawada")

    def test_a_file_that_is_not_there_yet_is_asked_for_again(self):
        import datetime as dt
        last = dt.datetime(2026, 12, 23, 15, 30, tzinfo=dt.timezone.utc)
        def read(stamp, telugu):
            if stamp == "20261223153000": raise common.FeedError("http 404")
            return 5, []
        with mock.patch.object(news, "newest", lambda n: last), mock.patch.object(news, "read", read):
            f = news.run({"news": {"items": [], "read": {"en": "2026-12-23T15:00:00Z", "te": "2026-12-23T15:15:00Z"}}})
        self.assertEqual((f["read"], f["found"]), ({"en": "2026-12-23T15:15:00Z", "te": "2026-12-23T15:15:00Z"}, 5))

    def test_air_index(self):
        self.assertEqual([air.sub_index(v, air.PM25) for v in (30, 60, 90, 120, 250, 999)], [50, 100, 200, 300, 400, 500])

    def test_effects(self):
        self.assertEqual(weather.effects(0, [0, 0, 0], 0, 24000, 10, 0), {"wet": 0.0, "rain": 0.0, "haze": 0.0, "cloud": 0.0, "wind": 0.0})
        self.assertGreater(weather.effects(2, [4, 0, 0], 100, 1000, 10, 60)["wet"], 0.95)

    def test_telugu_endings(self):
        self.assertEqual(common.to_te("విజయనగరం"), "విజయనగరానికి"); self.assertEqual(common.to_te("ఢిల్లీ"), "ఢిల్లీకి"); self.assertEqual(common.to_te("గుంటూరు"), "గుంటూరుకు")

    def test_lists(self):
        self.assertEqual((len(PLACES), sum(p[6] for p in PLACES), len({p[0] for p in PLACES}), len({p[5] for p in PLACES if p[6]})), (40, 28, 40, 28))


if __name__ == "__main__":
    unittest.main()

"""python -m unittest pipelines.live.test_live      (no internet needed; short made-up samples in the form of the real files)"""
import contextlib, datetime as dt, io, json, math, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
from . import common, gate, history, run
from .feeds import air, alerts, cyclones, fires, news, sea, tides, tirumala, weather, wind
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

    def test_party_politics_and_mockery_are_left_out_for_all_alike(self):
        for title in ("ఆక్రమణకు గురి అవుతున్న మున్సిపల్ స్థలాల్లో పేదలకు ఇళ్ల స్థలాలు ఇవ్వాలి-సిపిఐ నంద్యాల పట్టణ కార్యదర్శి ప్రసాద్", "Leaders call for united agitation against Amaravati ORR land acquisition",
                      "Raptadu Attack Case: హేమంత్ కాలు భద్రపరిచారు.. హైకోర్టుకు తెలిపిన ఏపీ ప్రభుత్వం", "Google project, data centres will transform North Andhra into AI hub, says Andhra CM Naidu",
                      "Woolworths-Loss-5400-Crore: వూల్‌వర్త్స్ గుల్ల గుల్ల‌..!", "Assam-Chutia-Controversy: చుటియా చిచ్చు..!"):  # real ones
            self.assertIsNotNone(news.unwanted(title), title)
        # One party, every spelling; and the same sentence for every party.
        for party in ("సీపీఐ", "సిపిఐ", "సి.పి.ఐ", "సీపీఎం", "సిపిఎం", "టీడీపీ", "టిడిపి", "టి.డి.పి.", "తెలుగుదేశం", "తెలుగు దేశం", "తెదేపా", "వైసీపీ", "వైసిపి", "వైఎస్సార్‌సీపీ", "వైఎస్ఆర్ సిపి", "వైకాపా",
                      "బీజేపీ", "బిజెపి", "భాజపా", "కాంగ్రెస్", "కాంగ్రెస్‌", "జనసేన", "జన సేన", "ఎన్డీఏ", "ఎన్‌డీఏ", "బీఎస్పీ", "TDP", "T.D.P.", "YSRCP", "YSR CP", "BJP", "B.J.P.", "CPI", "CPI(M)", "CPM", "Jana Sena", "Congress", "BSP"):
            self.assertEqual(news.unwanted(f"విజయవాడలో {party} సభ"), "party", party)
        for name in ("Chandrababu", "Jagan", "Lokesh", "Pawan Kalyan", "Sharmila", "చంద్రబాబు", "జగన్", "లోకేష్", "లోకేశ్", "పవన్"):
            self.assertEqual(news.unwanted(f"{name} visits Guntur"), "said", name)

    def test_useful_headlines_stay(self):
        for title in ("Andhra Pradesh CM Naidu lays foundation stone for ₹5,194-cr. SEIL steel plant, inaugurates ₹1,233-cr. Action TESA unit", "AP High Court Jobs: ఏపీ హైకోర్టు, జిల్లా కోర్టుల్లో ఉద్యోగాలకు నోటిఫికేషన్",
                      "Amrit Bharat station works in Nellore progressing at brisk pace, says Railway Minister", "Work Begins To Replace 117 Damaged Gates At Dowleswaram Barrage", "Tirumala: తిరుమలలో తగ్గిన భక్తుల రద్దీ",
                      "Andhra Pradesh plans quantum cybersecurity task force as India prepares for encryption threats", "కాకినాడలో గాలి నాణ్యతపై నిరంతర నిఘా!", "తిరుమల శ్రీవారి ఆలయం ముందు గజరాజుల ఘీంకారాలు..",  # real ones
                      # made up: words that only look like a party, a politician or a crime
                      "Blast furnace restarted at Visakhapatnam steel plant", "Science Congress opens in Tirupati", "New building for a local body in Guntur", "ఏపీలో మహిళలకు ఉచిత బస్సు ప్రయాణం", "విజయవాడలో బాలికల పాఠశాల ప్రారంభం",
                      "విశాఖలో జగన్నాథ రథయాత్ర", "గుంటూరులో కొత్త ఫైర్ స్టేషన్", "ప్రజలు అప్రమత్తంగా ఉండాలి: కలెక్టర్", "New road in YSR Kadapa district"):
            self.assertIsNone(news.unwanted(title), title)

    def test_a_file_that_is_not_there_yet_is_asked_for_again(self):
        last = dt.datetime(2026, 12, 23, 15, 30, tzinfo=dt.timezone.utc)
        def read(stamp, telugu):
            if stamp == "20261223153000": raise common.FeedError("http 404")
            return 5, []
        with mock.patch.object(news, "newest", lambda n: last), mock.patch.object(news, "read", read):
            f = news.run({"news": {"items": [], "read": {"en": "2026-12-23T15:00:00Z", "te": "2026-12-23T15:15:00Z"}}})
        self.assertEqual((f["read"], f["found"]), ({"en": "2026-12-23T15:15:00Z", "te": "2026-12-23T15:15:00Z"}, 5))

    def test_headlines_of_a_paper_are_not_about_the_state(self):
        def row(title, telugu=True): return ["1", "20261231060000", "", "example.org", "https://example.org/story/1", *[""] * 20, "srclc:tel" if telugu else "", f"<PAGE_TITLE>{title}</PAGE_TITLE>"]
        for title in ("Netanyahu-Residence-Dispute: నెతన్యాహు తిష్ట..! Andhra Prabha Top Story", "Woolworths-Loss-5400-Crore: వూల్వర్త్స్ గుల్ల..! Andhra Prabha Crime Story",
                      "Iran-Energy-Crisis: ఇరాన్ ఇంధన సంక్షోభం Andhra Prabha Top Story"):
            self.assertIsNone(news.entry(row(title), True), title)
        self.assertIsNone(news.entry(row("Crime rate declined in Guntur district by 5.34% in 2026", False), False))
        self.assertIsNotNone(news.entry(row("Vizag's Kailasagiri set for new 1.25-km ropeway by 2028", False), False))
        dwaraka = news.entry(row("రేపటి నుంచి ద్వారకా తిరుమల ఆలయంలో దర్శనానికి డ్రెస్ కోడ్"), True); self.assertIsNotNone(dwaraka); self.assertNotIn("at", dwaraka)

    def test_notice_of_the_coast_ends(self):
        def answer(end):
            t = common.now().astimezone(common.IST); row = {"STATE": "ANDHRA PRADESH", "District": "KRISHNA", "Alert": "SWELL SURGE WATCH", "Color": "Yellow", "Issue Date": t.strftime("%d-%m-%Y"),
                "Message": f"Swell waves are forecasted during  17:30 hours on 01-12-2026 to {(t + end).strftime('%H:%M hours on %d-%m-%Y')}. It"}
            return json.dumps({"HWAJson": "[]", "SSAJson": json.dumps([row])}).encode()
        import datetime as dt
        with mock.patch.object(sea, "fetch", lambda *a, **k: answer(dt.timedelta(hours=5))): (i,) = sea.alerts()
        self.assertGreater(i["until"], common.iso(common.now())); self.assertIn("ముందస్తు సూచన", i["title"]["te"])
        with mock.patch.object(sea, "fetch", lambda *a, **k: answer(dt.timedelta(hours=-1))): self.assertEqual(sea.alerts(), [])

    def test_air_index(self):
        self.assertEqual([air.sub_index(v, air.PM25) for v in (30, 60, 90, 120, 250, 999)], [50, 100, 200, 300, 400, 500])

    def test_effects(self):
        self.assertEqual(weather.effects(0, [0, 0, 0], 0, 24000, 10, 0), {"wet": 0.0, "rain": 0.0, "haze": 0.0, "cloud": 0.0, "wind": 0.0})
        self.assertGreater(weather.effects(2, [4, 0, 0], 100, 1000, 10, 60)["wet"], 0.95)

    def test_telugu_endings(self):
        self.assertEqual(common.to_te("విజయనగరం"), "విజయనగరానికి"); self.assertEqual(common.to_te("ఢిల్లీ"), "ఢిల్లీకి"); self.assertEqual(common.to_te("గుంటూరు"), "గుంటూరుకు")

    def test_lists(self):
        self.assertEqual((len(PLACES), sum(p[6] for p in PLACES), len({p[0] for p in PLACES}), len({p[5] for p in PLACES if p[6]})), (40, 28, 40, 28))


UTC = dt.timezone.utc


class Wind(unittest.TestCase):
    def answer(self, change=lambda n, d: d):
        hours = [(dt.datetime(2026, 12, 31, 6) + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(25)]
        return [change(n, {"longitude": x + 0.02, "latitude": y - 0.01, "hourly": {"time": hours, "wind_speed_10m": [float(n)] * 25, "wind_direction_10m": [270] * 25}}) for n, (x, y) in enumerate(wind.points())]

    def fetched(self, data):
        with mock.patch.object(wind, "fetch_json", lambda url, **k: data), mock.patch.object(common, "now", lambda: dt.datetime(2026, 12, 31, 6, 20, tzinfo=UTC)): return wind.run({})

    def test_signs(self):
        for comes_from, want in ((270, (10, 0)), (180, (0, 10)), (90, (-10, 0)), (0, (0, -10)), (225, (7.1, 7.1))): self.assertEqual(wind.parts(10, comes_from), want)

    def test_order_form_and_size(self):
        f = self.fetched(self.answer())
        self.assertEqual((len(f["times"]), len(f["u"]), len(f["u"][0]), f["times"][0], f["times"][-1]), (9, 9, 108, "2026-12-31T06:00:00Z", "2027-01-01T06:00:00Z"))
        self.assertEqual(wind.points()[0], (76, 12)); self.assertEqual(wind.points()[2 * 12 + 5], (81, 14)); self.assertEqual(f["u"][0][2 * 12 + 5], 29.0)  # the point sent as number 29
        self.assertEqual(f["valid_until"], "2026-12-31T13:20:00Z"); self.assertEqual(list(run.SCHEMA.iter_errors(f)), []); self.assertLess(len(json.dumps(f, separators=(",", ":"))), 30_000)

    def test_refused(self):
        def holes(k):
            def change(n, d):
                if n < k: d["hourly"]["wind_speed_10m"] = [None] * 25
                return d
            return change
        self.assertIsNone(self.fetched(self.answer(holes(5)))["u"][0][0])  # 4.6 % are missing: marked, not filled
        for bad in (self.answer(holes(6)), self.answer()[:-1], self.answer()[::-1], {"error": True}, [{}] * 108):
            with self.assertRaises(common.FeedError): self.fetched(bad)


class Tides(unittest.TestCase):
    start = dt.datetime(2026, 12, 30, tzinfo=UTC)

    def rows(self, height, n=120):
        return [(self.start + dt.timedelta(hours=h), round(height(h), 2)) for h in range(n)]

    def test_made_up_tide(self):
        period = 12.42
        for shift in (0.0, 0.13, 0.5, 0.77):
            found = tides.turns(self.rows(lambda h: 0.5 * math.cos(2 * math.pi * (h - shift) / period)))
            for t, kind, _ in found:
                n = ((t - self.start).total_seconds() / 3600 - shift) / period - (0.5 if kind == "low" else 0)
                self.assertLess(abs(n - round(n)) * period * 60, 5)
                self.assertLess(abs((tides.ten_minutes(t) - t).total_seconds()), 301)
            self.assertGreater(len(found), 17); self.assertTrue(all(a[1] != b[1] for a, b in zip(found, found[1:])))

    def test_small_turns_are_left_out(self):
        self.assertEqual(tides.turns(self.rows(lambda h: 0.03 * math.cos(2 * math.pi * h / 12.42))), [])
        dent = self.rows(lambda h: 0.5 * math.cos(2 * math.pi * h / 12.42)); dent[13] = (dent[13][0], dent[13][1] - 0.05)  # a dent of an hour on top of the tide
        found = tides.turns(dent)
        self.assertTrue(all(b[0] - a[0] >= tides.NEAREST and a[1] != b[1] for a, b in zip(found, found[1:])))

    def test_empty_point_is_missing(self):
        times = [t.strftime("%Y-%m-%dT%H:%M") for t, _ in self.rows(lambda h: 0)]; level = [h for _, h in self.rows(lambda h: 0.5 * math.cos(2 * math.pi * h / 12.42))]
        data = [{"hourly": {"time": times, "sea_level_height_msl": [None] * 120 if n == 3 else level}} for n in range(10)]; at = lambda: dt.datetime(2026, 12, 31, 6, 20, tzinfo=UTC)
        with mock.patch.object(tides, "fetch_json", lambda url, **k: data), mock.patch.object(common, "now", at), mock.patch.object(tides, "now", at): f = tides.run({})
        self.assertEqual((len(f["items"]), len(f["missing"]), f["valid_until"]), (9, 1, "2027-01-01T12:20:00Z")); self.assertEqual(list(run.SCHEMA.iter_errors(f)), [])
        self.assertTrue(all("2026-12-30T18:30:00Z" <= t["time"] < "2027-01-02T18:30:00Z" and t["time"][15] == "0" for i in f["items"] for t in i["turns"]))
        self.assertNotIn("height", json.dumps(f["items"][0]))
        with mock.patch.object(tides, "fetch_json", lambda url, **k: [data[3]] * 10), self.assertRaises(common.FeedError): tides.run({})

    def test_a_missing_hour_joins_nothing(self):
        t = [self.start + dt.timedelta(hours=h) for h in range(9)]
        self.assertEqual([len(s) for s in tides.stretches(t, [1, 2, 3, None, 5, 6, 7, 8, None])], [3, 4])

    def test_names(self):
        for p in sea.POINTS: self.assertTrue(name_ok(f"High and low water {p[1]}") and name_ok(f"{p[2]}: ఆటుపోట్ల సమయాలు"))


class Gate(unittest.TestCase):
    at = dt.datetime(2026, 12, 31, 12, tzinfo=UTC)

    def go(self, run_ago, warnings_ago, event="push", raw=None):
        ago = lambda m: common.iso(self.at - dt.timedelta(minutes=m))
        with tempfile.TemporaryDirectory() as t:
            if raw != "": (Path(t) / "health.json").write_text(raw or json.dumps({"run_at": ago(run_ago), "feeds": {"alerts": {"last_good": ago(warnings_ago) if warnings_ago is not None else None}}}), "utf-8")
            return gate.decide(Path(t), event, self.at)[0]

    def test_cases(self):
        self.assertFalse(self.go(12, 12)); self.assertFalse(self.go(24, 24)); self.assertTrue(self.go(26, 26))
        self.assertTrue(self.go(12, 90))   # the run was green, the warnings were not read
        self.assertFalse(self.go(5, 90))   # just tried
        self.assertTrue(self.go(12, None)) # never read
        for raw in ("", "{", "[]", "{}", '{"run_at": 5, "feeds": null}'): self.assertTrue(self.go(0, 0, raw=raw))
        self.assertTrue(self.go(-30, -30)); self.assertFalse(self.go(-1, -1))  # a time in the future is a broken file; a clock may be a minute off
        for event in ("schedule", "workflow_dispatch"): self.assertTrue(self.go(1, 1, event))
        self.assertFalse(self.go(1, 1, "workflow_run"))


class WholeRun(unittest.TestCase):
    """run.py with feeds that answer nothing, except one."""

    def go(self, folder, *args):
        def fail(old): raise common.FeedError("no internet here")
        good = common.feed("quakes", "src:usgs-quakes", "x", [], 6)
        with mock.patch.object(sys, "argv", ["run", str(folder), *args]):
            patches = [mock.patch.object(m, "run", (lambda old: good) if m.NAME == "quakes" else fail) for m in run.FIRST + run.SECOND]
            for p in patches: p.start()
            try:
                with contextlib.redirect_stdout(io.StringIO()): code = run.main()
            finally:
                for p in patches: p.stop()
        return code, json.loads((folder / "health.json").read_text("utf-8"))

    def test_rhythm_and_day_in_health(self):
        with tempfile.TemporaryDirectory() as t:
            code, h = self.go(Path(t)); self.assertEqual(code, 0)
        self.assertEqual({n: r["every"] for n, r in h["feeds"].items()}, {m.NAME: m.EVERY for m in run.FIRST + run.SECOND} | {"day": 1440})
        self.assertEqual((h["history"]["status"], h["feeds"]["wind"]["status"], h["feeds"]["quakes"]["status"]), ("ok", "failed", "ok")); self.assertIn("next", h["feeds"]["day"])

    def test_damaged_history_stays_and_is_named(self):
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t); (folder / "history").mkdir(); file = folder / f"history/daily-{history.local(common.iso(common.now()))[:7]}.json"; file.write_text('{"fires": {"2026', "utf-8")
            code, h = self.go(folder)
            self.assertEqual((code, file.read_text("utf-8")), (0, '{"fires": {"2026')); self.assertTrue((folder / "quakes.json").exists())
        self.assertEqual(h["history"]["status"], "failed"); self.assertIn("damaged", h["history"]["why"])

    def test_an_error_in_day_stops_nothing(self):
        def broken(*a, **k): raise RuntimeError("test")
        with tempfile.TemporaryDirectory() as t, mock.patch.object(run.day, "make", broken), mock.patch.object(run.traceback, "print_exc"):
            code, h = self.go(Path(t)); self.go(Path(t)); again = self.go(Path(t))[1]
        self.assertEqual((code, h["feeds"]["day"]["status"], h["feeds"]["quakes"]["status"], again["feeds"]["day"]["failed_in_a_row"]), (0, "failed", "ok", 3))


if __name__ == "__main__":
    unittest.main()

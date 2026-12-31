"""python -m unittest pipelines.live.test_day      (no internet needed; made-up days)"""
import copy, datetime as dt, json, tempfile, unittest
from pathlib import Path
from . import day, history, run
from .common import IST, iso, units
from .no_label import name_ok
from .places import PLACES


def at(hour: float, date: int = 10) -> dt.datetime:
    return dt.datetime(2026, 12, 1, tzinfo=IST) + dt.timedelta(days=date - 1, hours=hour)


def warning(n: int, start: float, end: float, date: int = 10, event: str = "Lightning", level: int = 2, sent: dt.datetime | None = None, unit: str = "d:515") -> dict:
    te = {"Lightning": "పిడుగులు", "Heavy Rain": "భారీ వర్షం"}[event]
    return {"id": f"sachet:{n}", "event": event, "title": {"en": f"{event}: Sangam Mandal", "te": f"{te}: సంగం మండలం"}, "units": [unit], "time": iso(sent or at(start, date)),
            "from": iso(at(start, date)), "until": iso(at(end, date)), "level": level}


class Day(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.folder = Path(tmp.name)

    def feeds(self, t: dt.datetime, items=(), ended=(), **more) -> dict:
        return {"alerts": {"fetched_at": iso(t), "source": "src:sachet", "items": list(items), "ended": list(ended)}} | more

    def read(self, hours, date: int = 10, items=(), **more) -> None:
        for h in hours: self.assertNotIn("errors", history.remember(self.folder, self.feeds(at(h, date), items, **more), iso(at(h, date))))

    def make(self, t: dt.datetime, old: dict | None = None) -> dict | None:
        f = day.make(self.folder, old, t)
        if f:
            self.assertEqual([e.message for e in run.SCHEMA.iter_errors(f)], []); self.assertLessEqual(len(f["items"]), 5)
            for i in f["items"]: self.assertTrue(name_ok(i["text"]["en"]) and name_ok(i["text"]["te"]))
        return f

    def kinds(self, f): return [i["kind"] for i in f["items"]]

    def weather(self, t, rain=0.0, high=33.1):
        items = [{"id": f"w:{p[0]}", "title": {"en": p[1], "te": p[2]}, "time": iso(t), "now": {"t": 20.0 + n / 10}, "days": [{"date": t.astimezone(IST).date().isoformat(), "rain": rain if p[0] == "nellore" else 0.0,
                  "max": high if p[0] == "kurnool" else 28.0, "min": 12.4 if p[0] == "paderu" else 18.0}]} for n, p in enumerate(PLACES)]
        return {"fetched_at": iso(t), "source": "src:open-meteo", "items": items}

    def test_quiet_day(self):
        self.read(range(0, 20, 2)); f = self.make(at(19.2))
        self.assertEqual(self.kinds(f), ["warnings"]); i = f["items"][0]
        self.assertNotIn("gap", i); self.assertEqual(i["text"]["en"], "The official warning service SACHET showed no warning for Andhra Pradesh on 10 December, up to 18:00.")
        self.assertEqual((f["date"], f["valid_until"], f["made_at"]), ("2026-12-10", iso(at(12, 11)), iso(at(19.2))))

    def test_gap_in_the_middle(self):
        self.read([0, 2, 4, 8, 10, 13, 16, 19]); i = self.make(at(19.2))["items"][0]
        self.assertTrue(i["gap"]); self.assertEqual(i["text"]["en"], "We saw no official warning on 10 December, but we could read the warnings only from 00:00 to 04:00 and from 08:00 to 19:00.")

    def test_gap_at_the_start_and_only_once(self):
        self.read([12]); i = self.make(at(19.2))["items"][0]
        self.assertTrue(i["gap"]); self.assertIn("only once, at 12:00", i["text"]["en"]); self.assertIn("12:00కి ఒక్కసారి", i["text"]["te"])

    def test_gap_over_midnight(self):
        self.read([19], 9); self.read(range(1, 20, 2)); self.assertTrue(self.make(at(19.2))["items"][0]["gap"])  # 19:00 to 01:00

    def test_exactly_three_hours_is_no_gap(self):
        self.read([0, 3, 6, 9, 12, 15, 18]); self.assertNotIn("gap", self.make(at(19.2))["items"][0])

    def test_a_reading_with_missing_warnings_does_not_count(self):
        f = self.feeds(at(12)); f["alerts"]["missing"] = ["1: http 500"]; history.remember(self.folder, f, iso(at(12)))
        i = self.make(at(19.2))["items"][0]; self.assertTrue(i["gap"]); self.assertIn("could not be read", i["text"]["en"])

    def test_running_warning_comes_first(self):
        w = [warning(1, 18, 21.5), warning(2, 9, 11, event="Heavy Rain", level=3), warning(3, 18.5, 26)]; self.read(range(0, 20, 2), items=w); f = self.make(at(19.2))
        self.assertEqual(self.kinds(f), ["in_force", "warnings"]); a, b = f["items"]
        self.assertEqual(a["text"]["en"], "In force at 19:12: Lightning: Sangam Mandal, until 21:30. 1 more in force."); self.assertEqual(a["until"], iso(at(2, 11)))
        self.assertIn("3 official warnings on 10 December, up to 18:00: lightning 2, heavy rain 1", b["text"]["en"]); self.assertEqual((b["level"], b["count"]), (3, 3))
        self.assertIn("పిడుగులు 2, భారీ వర్షం 1", b["text"]["te"])
        if units().rows: self.assertIn("district: Sri Potti Sriramulu Nellore.", b["text"]["en"])

    def test_begins_later_is_not_in_force(self):
        self.read(range(0, 20, 2), items=[warning(1, 6, 9, 11, sent=at(17))]); f = self.make(at(19.2))
        self.assertEqual(self.kinds(f), ["soon", "warnings"]); self.assertIn("begins at 06:00 on 11 December", f["items"][0]["text"]["en"])
        self.assertIn("1 official warning on", f["items"][1]["text"]["en"])  # issued on the day: "none" would be wrong

    def test_warning_over_midnight_belongs_to_both_days(self):
        w = warning(1, 22, 26, 9); self.read([23], 9, [w]); self.read([1], 10, [w]); r = history.load_month(self.folder, "2026-12")["day"]
        self.assertEqual([list(r[d]["warnings"]) for d in ("2026-12-09", "2026-12-10")], [["sachet:1"]] * 2)
        self.read([1], 10, [warning(2, 22, 24, 9)]); self.assertNotIn("sachet:2", history.load_month(self.folder, "2026-12")["day"]["2026-12-10"]["warnings"])  # ended at 24:00

    def test_midnight(self):
        self.read(range(0, 24, 2)); f = self.make(at(22.2)); saved = copy.deepcopy(history.load_month(self.folder, "2026-12")["day"]["2026-12-10"])
        for h in (0.5, 6, 11.9, 12, 18.9): self.assertIsNone(self.make(at(h, 11), f))
        self.read([0.5, 6], 11); self.assertEqual(history.load_month(self.folder, "2026-12")["day"]["2026-12-10"], saved)
        self.assertEqual(self.make(at(19, 11), f)["date"], "2026-12-11")

    def test_late(self):
        self.read([0, 2, 5, 8, 11, 14, 16]); self.read([7], 11); old = {"date": "2026-12-09"}
        f = self.make(at(7, 11), old); self.assertEqual((f["date"], f["late"], f["valid_until"]), ("2026-12-10", True, iso(at(12, 11))))
        self.assertIn("only from 00:00 to 16:00", f["items"][0]["text"]["en"]); self.assertEqual((f["read"]["from"], f["read"]["to"], f["read"]["runs"]), (iso(at(0)), iso(at(16)), 7))
        self.assertIsNone(self.make(at(12, 11), old)); self.assertIsNone(self.make(at(8, 11), f))

    def test_late_over_the_end_of_the_month(self):
        self.read([10], 31); self.read([7], 32); f = self.make(at(7, 32)); self.assertEqual(f["date"], "2026-12-31")
        self.assertEqual(sorted(p.name for p in (self.folder / "history").glob("*")), ["daily-2026-12.json", "daily-2027-01.json"])

    def test_nothing_recorded(self):
        self.assertIsNone(self.make(at(7, 11)))
        with self.assertRaises(day.FeedError): self.make(at(20, 11))

    def full(self) -> dict:
        t = at(18.5); unit = "d:506"
        return {"weather": self.weather(t, 45.2), "cyclones": {"fetched_at": iso(t), "source": "src:jtwc", "items": [{"id": "tc:1", "title": {"en": "Testname: cyclonic storm", "te": "Testname: తుఫాను"}, "time": iso(at(11.5)), "level": 2, "at": [86.0, 13.0]}]},
                "sea": {"fetched_at": iso(t), "source": "src:open-meteo", "items": [{"id": "incois:x", "kind": "alert", "title": {"en": "Swell surge watch: coast of Nellore", "te": "నెల్లూరు తీరం: అలల ఉధృతి"}, "time": "2026-12-09", "level": 1,
                        "text": {"en": "forecasted during  17:30 hours on 09-12-2026 to 23:30 hours on 11-12-2026."}}, {"id": "sea:a", "kind": "model", "title": {"en": "Sea off Mypadu", "te": "మైపాడు తీరం"}, "time": iso(t), "level": 2, "height": 2.7}]},
                "quakes": {"fetched_at": iso(t), "source": "src:usgs-quakes", "items": [{"id": "q:1", "mag": 3.4, "text": {"en": "about 20 km south of Ongole", "te": "ఒంగోలుకు సుమారు 20 కి.మీ. దక్షిణాన"}, "time": iso(at(10.3)), "level": 1, "units": [unit], "ap": True}]},
                "tirumala": {"fetched_at": iso(t), "source": "src:ttd", "items": [{"id": "ttd", "day": "2026-12-09", "pilgrims": 71234, "wait_h": [18, 20], "time": iso(at(8)), "level": 1}]},
                "fires": {"fetched_at": iso(t), "source": "src:firms", "items": [{"time": iso(at(13)), "units": [unit]}, {"time": iso(at(13)), "units": [unit]}, {"time": iso(at(2)), "units": ["d:510"]}]}}

    def test_five_lines_in_order(self):
        self.read(range(0, 20, 2), items=[warning(1, 18, 21.5)], **self.full()); f = self.make(at(19.2))
        self.assertEqual(self.kinds(f), ["in_force", "warnings", "cyclone", "sea", "rain"])

    def test_every_line(self):
        self.read(range(0, 20, 2), **self.full()); r = history.load_month(self.folder, "2026-12"); d = "2026-12-10"; x = r["day"][d]
        self.assertEqual(day.quake(x, d)["text"]["en"], "Earthquake of magnitude 3.4 on 10 December at 10:18, about 20 km south of Ongole (USGS).")
        self.assertEqual(day.tirumala(x, d)["text"]["te"], "తిరుమల: డిసెంబర్ 9న 71,234 మంది భక్తులు; టోకెన్ లేని సర్వదర్శనానికి సుమారు 18–20 గంటలు (టీటీడీ, డిసెంబర్ 10 ప్రకటన).")
        self.assertIn("Most rain on 10 December among 40 places of the atlas: 45.2 mm in Nellore", day.weather(x, d)["text"]["en"]); self.assertIn("నెల్లూరులో: 45.2 మి.మీ.", day.weather(x, d)["text"]["te"])
        self.assertIn("until 23:30 on 11 December (INCOIS)", day.sea(x, d)["text"]["en"]); self.assertIn("నెల్లూరు తీరంలో అలల ఉధృతి, డిసెంబర్ 11, 23:30 వరకు", day.sea(x, d)["text"]["te"])
        self.assertIn("2.7 m off Mypadu", day.sea({k: v for k, v in x.items() if k != "notices"}, d)["text"]["en"])
        self.assertRegex(day.cyclone(x, d)["text"]["en"], r"Centre about \d+ km from \w+ at 11:30 \(JTWC\)")
        h = day.heat_points(x, r["fires"][d], d)["text"]; self.assertTrue(h["en"].startswith("3 heat points seen by satellite on 10 December in 2 districts")); self.assertIn("Not every one is a fire.", h["en"]); self.assertIn("మంటలు కాకపోవచ్చు", h["te"])
        dry = x | {"rain": {"time": iso(at(18.5)), "places": {"w:nellore": 1.0}}}; self.assertIn("33.1 °C in Kurnool; lowest: 12.4 °C in Paderu", day.weather(dry, d)["text"]["en"]); self.assertIn("కర్నూలులో 33.1 °C; అత్యల్పం పాడేరులో 12.4 °C", day.weather(dry, d)["text"]["te"])
        self.assertIsNone(day.weather(x | {k: x[k] | {"time": iso(at(9))} for k in ("rain", "high", "low")}, d))  # read in the morning: still a forecast

    def test_a_quake_outside_the_state_is_no_line(self):
        self.assertIsNone(day.quake({"quakes": {"q": {"mag": 5.0, "units": [], "ap": True}}}, "2026-12-10"))

    def test_record_only_grows(self):
        self.read([14], items=[warning(1, 13, 15)], **self.full()); a = history.load_month(self.folder, "2026-12")
        cool = self.weather(at(17), 0.0, 25.0)
        for i in cool["items"]: i["now"]["t"] = 21.0
        self.read([17], weather=cool, fires={"fetched_at": iso(at(17)), "source": "src:firms", "items": [{"time": iso(at(13)), "units": ["d:506"]}]}); b = history.load_month(self.folder, "2026-12")
        d = "2026-12-10"; self.assertEqual(b["fires"][d], a["fires"][d]); x, y = a["day"][d], b["day"][d]
        self.assertLessEqual(set(x), set(y)); self.assertEqual((x["now_high"], x["now_low"], x["warnings"], x["quakes"]), (y["now_high"], y["now_low"], y["warnings"], y["quakes"])); self.assertLess(set(x["read"]), set(y["read"]))

    def test_old_file_without_records(self):
        file = self.folder / "history/daily-2026-12.json"; file.parent.mkdir(); old = {"month": "2026-12", "sources": {}, "fires": {"2026-12-01": {"d:1": 3}}, "rivers": {"2026-12-01": {"r:1": 5.0}}}
        file.write_text(json.dumps(old), "utf-8"); self.read([12]); new = json.loads(file.read_text("utf-8")); self.assertEqual({k: new[k] for k in old}, old); self.assertIn("2026-12-10", new["day"])

    def test_one_odd_feed_spoils_nothing_else(self):
        added = history.remember(self.folder, self.feeds(at(12), cyclones={"fetched_at": iso(at(12)), "source": "x", "items": [{"id": "odd"}]}) | {"weather": self.weather(at(12))}, iso(at(12)))
        self.assertEqual(len(added["errors"]), 1); self.assertIn("rain", history.load_month(self.folder, "2026-12")["day"]["2026-12-10"])


if __name__ == "__main__":
    unittest.main()

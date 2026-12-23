"""python -m unittest pipelines.ask.test_near      Rules on invented names, then the published files themselves."""
import csv, json, unittest
from pathlib import Path
from pipelines.ask import alias, near
from pipelines.common.no_label import NoLabel

ROOT = Path(__file__).resolve().parents[2]
NEAR = ROOT / "out/ask/near"
read = lambda p: json.loads(p.read_text(encoding="utf-8"))


def rows(what):
    cells = read(NEAR / "index.json")[what]["cells"]
    return [r for f in ([NEAR / f"{what}.json"] if cells is None else [NEAR / what / f"{c}.json" for c in cells]) for r in read(f)["rows"]]


def nearest(what, at): return min(rows(what), key=lambda r: near.km(r, at))


class Rules(unittest.TestCase):
    def test_fits(self):
        yes = [("temple", "Sri Rama Temple", {}), ("temple", "ఆంజనేయ స్వామి ఆలయం", {}), ("temple", "Lord Shiva Temple", {}), ("temple", "Jonnawada", {"religion": "hindu"}), ("school", "ZPHS Example", {}),
               ("bank", "Example Bank Main Branch & ATM", {}), ("post", "Post Office", {}), ("shop", "Example Kirana", {}), ("park", "Gandhi Park", {}), ("college", "Industrial Training Institute", {})]
        no = [("temple", "St. Example Church", {}), ("temple", "Jamia Masjid", {}), ("temple", "Calvary Temple", {}), ("temple", "Yesu Krupa Mandiram", {}), ("temple", "Example Temple", {"religion": "christian"}),
              ("temple", "Temple", {}), ("school", "School", {}), ("school", "Example Driving School", {}), ("bank", "Example Bank ATM", {}), ("bank", "Example Bank", {"amenity": "atm"}), ("shop", "Ramesh Kumar", {}),
              ("hotel", "Example Boys Hostel", {}), ("beach", "Example Beach Resort", {}), ("airport", "Example Airstrip", {}), ("port", "Example Fishing Harbour", {}), ("park", "Example Mango Garden", {}), ("museum", "Example Canteen", {})]
        for what, name, tags in yes + no:
            te = name if not name.isascii() else ""
            with self.subTest(what=what, name=name): self.assertEqual(near.fits(what, "" if te else name, te, "o:n1", tags), (what, name, tags) in yes)

    def test_same_place_once(self):
        a = {"id": "ov:1", "r": 5, "en": "Gandhi Park", "te": "", "at": (80.0, 16.0)}
        got = near.once([a, {**a, "id": "o:n1", "at": (80.001, 16.0)}, {**a, "id": "o:n2", "at": (80.1, 16.0)}], "park")
        self.assertEqual([r["id"] for r in got], ["o:n1", "o:n2"])


class Files(unittest.TestCase):
    def test_form(self):
        index, rules = read(NEAR / "index.json"), NoLabel()
        with (ROOT / "sources.csv").open(encoding="utf-8", newline="") as f: sources = {r["id"] for r in csv.DictReader(f)}
        self.assertEqual(set(index), set(near.KIND.values()))
        for what, head in index.items():
            got = rows(what)
            self.assertEqual(len(got), head["count"]); self.assertEqual(len({r[4] for r in got}), len(got))
            self.assertLessEqual({head["source"], *head.get("sources", [])}, sources)
            for lon, lat, en, te, oid in got:
                self.assertTrue(75 < lon < 86 and 12 < lat < 20 and (en or te) and oid.startswith(("o:", "ov:", "wd:")))
                self.assertTrue(rules.name_ok(en) and rules.name_ok(te), f"a name in {what} is refused")
            for c in head["cells"] or []: self.assertTrue(all(near.cell(r) == c for r in read(NEAR / what / f"{c}.json")["rows"]))
        sizes = [f.stat().st_size for f in (ROOT / "out/ask").rglob("*.json")]
        self.assertLess(sum(sizes), 4_000_000); self.assertLessEqual(max(sizes), near.MAX_FILE)

    def test_places(self):
        self.assertIn("Suryalanka", nearest("beach", (80.467, 15.905))[2])       # Bapatla
        self.assertIn("Vijayawada", nearest("airport", (80.4365, 16.3067))[2])   # Guntur
        self.assertIn("Alluri", nearest("airport", (83.2185, 17.6868))[2])       # Visakhapatnam
        self.assertIn("Krishnapatnam", nearest("port", (79.9865, 14.4426))[2])   # Nellore
        self.assertLess(near.km(nearest("temple", (79.3459, 13.6827)), (79.3459, 13.6827)), 1)   # Tirumala

    def test_alias(self):
        names, found, villages = alias.known(); got = read(ROOT / "out/ask/alias.json")["rows"]
        self.assertEqual(len({a.casefold() for a, _ in got}), len(got))
        self.assertTrue(all(i in names for _, i in got) and not any(alias.fold(a) in found for a, _ in got))
        self.assertEqual(dict(got)["Gannavaram airport"], "o:r20949062")
        with self.assertRaises(SystemExit): alias.select("d:1|X|Y", names, found, villages, NoLabel())


if __name__ == "__main__":
    unittest.main()

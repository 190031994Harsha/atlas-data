"""python -m unittest pipelines.travel.test_clean"""
import json, unittest
from pathlib import Path
from pipelines.travel.clean import ROOT, fine


class Clean(unittest.TestCase):
    def test_published_rows(self):
        bad = 0
        for p in (ROOT / "out/travel/along").glob("*.json"):
            d = json.loads(p.read_text("utf-8")); bad += sum(not fine(d["kind"], *[x for x in r if isinstance(x, str)]) for r in d["items"])
        self.assertEqual(bad, 0)  # the number only, never a name

    def test_plain_names_stay(self):
        self.assertTrue(fine("police", "Town Police Station", "పోలీస్ స్టేషన్"))
        self.assertFalse(fine("hospital", "Clinic, call 91234 56789"))


if __name__ == "__main__":
    unittest.main()

"""Leave out rows of out/travel/along/*.json whose name may not be published (rules/no_label.yaml, names that contradict the outline, contact data, persons' offices).

python pipelines/travel/clean.py          cleans the published files; prints file and number only, never a name
`along.py` calls `fine()` for every row before it writes, so a new build is clean by itself.
"""
import json, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import check_common as cc  # noqa: E402
from pipelines.common.no_label import BORDER, CONTACT, NoLabel  # noqa: E402

TAGS = {"fuel": {"amenity": "fuel"}, "station": {"railway": "station"}}
RULES, LABELS = NoLabel(), cc.Labels()


def fine(kind: str, *texts: str) -> bool:
    tags = TAGS.get(kind, {})
    for x in filter(None, texts):
        hit = LABELS.hit(x, {"kind": kind})
        if hit and not cc.forgiven(hit, "", {"kind": next(iter(tags.values()), "")} | tags): return False
        if not RULES.name_ok(x, k=kind, **tags) or cc.BORDER_NAMES.search(x) or BORDER.search(x) or CONTACT.search(x) or cc.personal(x): return False
    return True


def main() -> int:
    left = Counter()
    for p in sorted((ROOT / "out/travel/along").glob("*.json")):
        d = json.loads(p.read_text("utf-8")); a, b = d["fields"].index("en"), d["fields"].index("te")
        keep = [r for r in d["items"] if fine(d["kind"], *[str(x) for x in r[a:] if isinstance(x, str)])]
        left[p.name] = len(d["items"]) - len(keep)
        if left[p.name]:
            d["items"] = keep; p.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print("rows left out:", dict(+left) or "none")
    return 0


if __name__ == "__main__":
    sys.exit(main())

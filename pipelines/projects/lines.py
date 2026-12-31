"""Telugu by the exact English text: data/te_lines.json {en: te}. fill(items) is called by build.py after opened.apply and telugu.apply.

It adds "te" to every {"en": ...} that has none, wherever it stands in an entry (dates, facts, problems, sides that disagree, pins). A Telugu text written
beside the English in own.py, opened.py or build.py always wins. Names of projects belong to telugu.py. When an English text changes, its line here no
longer fits and the text stands in English again; `python pipelines/projects/lines.py` lists what is missing on the cards, flagship projects first,
`python pipelines/projects/lines.py fill` puts the lines into out/projects without a build.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
TE = {}      # te_lines.json, then te_lines_<date>.json: a later file wins
for _f in sorted((HERE / "data").glob("te_lines*.json")):
    TE |= json.loads(_f.read_text("utf-8"))


def fill(o, key=None):
    """Changes `o` in place and gives back how many texts got their Telugu."""
    if isinstance(o, list):
        return sum(fill(v, key) for v in o)
    if not isinstance(o, dict):
        return 0
    n = 0
    if key != "name" and not o.get("te") and isinstance(o.get("en"), str) and o["en"] in TE:
        rest = {k: v for k, v in o.items() if k not in ("en", "te")}
        en = o["en"]
        o.clear()
        o.update({"en": en, "te": TE[en], **rest})
        n = 1
    return n + sum(fill(v, k) for k, v in o.items())


def missing(o, key=None):
    if isinstance(o, list):
        return [t for v in o for t in missing(v, key)]
    if not isinstance(o, dict):
        return []
    return ([o["en"]] if key != "name" and isinstance(o.get("en"), str) and not o.get("te") else []) + [t for k, v in o.items() for t in missing(v, k)]


if __name__ == "__main__":
    out = HERE.parents[1] / "out/projects"
    if sys.argv[1:] == ["fill"]:      # puts the lines into the published cards, without a build
        n = 0
        for f in (out / "item").glob("*.json"):
            item = json.loads(f.read_text("utf-8")); k = fill(item); n += k
            if k:
                f.write_text(json.dumps(item, ensure_ascii=False, separators=(",", ":")), "utf-8")
        sys.exit(print(n, "texts of project cards got their Telugu"))
    for r in sorted(json.loads((out / "index.json").read_text("utf-8")), key=lambda r: not r.get("flag")):
        for t in missing(json.loads((out / "item" / (r["id"][2:] + ".json")).read_text("utf-8"))):
            print("flag" if r.get("flag") else "    ", r["id"], "|", t)

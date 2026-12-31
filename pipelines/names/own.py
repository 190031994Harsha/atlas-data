"""out/names/own.json: Telugu for villages that have none in the sources, written by us from the English spelling. A sourced name always wins.

  node pipelines/names/train.mjs measure   # about 10 minutes, writes pipelines/names/measure.json
  node pipelines/names/train.mjs table     # the table of the app
  python pipelines/names/own.py
Never copy these names into a field `te`: they belong only into the card, with the note that they are ours.
"""
from __future__ import annotations
import datetime, json, re, subprocess, sys
from collections import Counter, defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipelines.common.no_label import NoLabel  # noqa: E402

key = lambda en: re.sub(r"[^a-z]", "", en.lower())
units = [u for f in sorted((ROOT / "out/units/villages").glob("*.json")) for u in json.loads(f.read_text(encoding="utf-8"))["units"]]
rules = NoLabel()
measured = json.loads((ROOT / "pipelines/names/measure.json").read_text(encoding="utf-8"))["model"]
known = measured["names"] + measured["left_out"]

# The same English name, written in one and the same way in at least three sourced villages, and in three of five or more of all of them.
same: dict[str, Counter] = defaultdict(Counter)
for u in units:
    if u["name"].get("te"): same[key(u["name"]["en"])][u["name"]["te"].replace("\u200c", "")] += 1
habit = {k: c.most_common(1)[0][0] for k, c in same.items() if c.most_common(1)[0][1] >= 3 and c.most_common(1)[0][1] >= 0.6 * sum(c.values())}

todo = [u for u in units if not u["name"].get("te")]
allowed = [u for u in todo if rules.name_ok(u["name"]["en"]) and not re.search(r"\bforest\b", u["name"]["en"], re.I)]
run = subprocess.run(["node", str(ROOT / "pipelines/names/train.mjs"), "spell"], input=json.dumps([u["name"]["en"] for u in allowed]), text=True, capture_output=True, check=True, timeout=300)
names, how = {}, Counter()
for u, spelled in zip(allowed, json.loads(run.stdout), strict=True):
    te = habit.get(key(u["name"]["en"])) or spelled
    if not te: how["none"] += 1; continue
    if not rules.name_ok(te): how["filter"] += 1; continue
    names[u["id"]] = te
    how["same_name" if key(u["name"]["en"]) in habit else "model"] += 1

percent = lambda x: round(100 * x)
out = {
    "as_of": datetime.date.today().isoformat(), "source": "src:lgd", "kind": "estimated",
    "method": {
        "en": f"Written by us from the English spelling, because no source has the Telugu name. Learned from {known:,} villages with a sourced name; "
              f"tested on villages it had not seen, {percent(measured['left_out'] / known)} of 100 got no name because the spelling or the result is not like Telugu names; "
              f"of the others {percent(measured['exact'])} of 100 came out exactly as in the source, {percent(measured['exact_but_length_and_retroflex'])} of 100 "
              "if long and short vowels, similar letters (ట/త, డ/ద, ణ/న, ళ/ల) and the endings పల్లె and పల్లి are not told apart.",
        "te": f"ఏ ఆధారంలోనూ తెలుగు పేరు లేనందున, ఇంగ్లిష్ స్పెల్లింగ్‌ను బట్టి మేము రాసిన పేరు. తెలుగు పేరు తెలిసిన {known:,} గ్రామాల నుంచి ఈ పద్ధతి తయారైంది. పరీక్షలో 100లో {percent(measured['left_out'] / known)} పేర్లు తెలుగు పేర్లలా లేనందున వాటిని రాయలేదు; మిగిలిన 100 పేర్లలో "
              f"{percent(measured['exact'])} ఆధారంలో ఉన్నట్టే వచ్చాయి; హ్రస్వ, దీర్ఘ తేడాలు, ట/త, డ/ద, ణ/న, ళ/ల తేడాలు, పల్లె/పల్లి తేడా లెక్కించకపోతే {percent(measured['exact_but_length_and_retroflex'])} సరిపోయాయి.",
    },
    "accuracy": measured,
    "from": {"same_name": how["same_name"], "model": how["model"], "left_out": len(todo) - len(names)},
    "names": dict(sorted(names.items())),
}
target = ROOT / "out/names/own.json"
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
(ROOT / "out/catalog.d/names.json").write_text(json.dumps([{
    "id": "names-own", "type": "json", "path": "data/names/own.json", "bytes": target.stat().st_size, "attribution": "Written by Bharat Atlas from names of the Local Government Directory",
    "sources": ["src:lgd"], "built_at": out["as_of"]}], ensure_ascii=False, indent=1), encoding="utf-8")
print(len(todo), "villages without a sourced name;", out["from"])

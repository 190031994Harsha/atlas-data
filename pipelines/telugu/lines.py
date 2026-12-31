"""Corrections [{en, was, te, why}] of the lines in pipelines/projects/data/te_lines.json: changed there and in every card of out/projects.

    python -m pipelines.telugu.lines pipelines/telugu/fixes/lines-3.json
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]; FILE = ROOT / "pipelines/projects/data/te_lines.json"
quote = lambda s: json.dumps(s, ensure_ascii=False)
lines, done, refused = json.loads(FILE.read_text(encoding="utf-8")), {}, []
source = FILE.read_text(encoding="utf-8")
for f in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")):
    if lines.get(f["en"]) == f["te"]: done[f["was"]] = f["te"]; continue
    if lines.get(f["en"]) != f["was"] or source.count(quote(f["en"]) + ": " + quote(f["was"])) != 1: refused.append(f["en"][:80]); continue
    source = source.replace(quote(f["en"]) + ": " + quote(f["was"]), quote(f["en"]) + ": " + quote(f["te"])); done[f["was"]] = f["te"]
FILE.write_text(source, encoding="utf-8")
places = 0
for p in sorted((ROOT / "out/projects").rglob("*.json")):
    s = old = p.read_text(encoding="utf-8")
    for a, b in done.items(): places += s.count(quote(a)); s = s.replace(quote(a), quote(b))
    if s != old: p.write_text(s, encoding="utf-8")
print(len(done), "lines,", places, "places in out/projects, refused:", refused)

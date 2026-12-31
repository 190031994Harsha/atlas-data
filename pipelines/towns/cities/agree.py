"""Compares the places of a town with what dossier.py wrote from the open map: for the helper who checks a town of somebody else.

    python pipelines/towns/cities/agree.py DOSSIER_FOLDER slug ...
Prints each place with its name on the map and the distance in metres. "NOT IN THE DOSSIER" needs a page that prints coordinates (ids `c:`), a sight (`wd:`) or a model (`l:`).
"""
import json, math, re, sys
from pathlib import Path

HERE, folder = Path(__file__).resolve().parent, Path(sys.argv[1])
row = re.compile(r"^- (?:-?\d+ \| |[a-z_]+ \| )?(.*?) \| (.*?) \| (?:[a-z_]+ \| )?([\d.]+), ([\d.]+) \| ((?:o|ov):[\w-]+)")
for slug in sys.argv[2:]:
    known = {m[5]: m for m in map(row.match, (folder / f"{slug}.md").read_text("utf-8").splitlines()) if m}
    d = json.loads((HERE / f"{slug}.json").read_text("utf-8"))
    off = lambda p, m: math.hypot((p[0] - float(m[3])) * math.cos(math.radians(p[1])), p[1] - float(m[4])) * 111195  # noqa: E731
    print(f"# {slug}")
    for p in d.get("places", []):
        m = known.get(p["id"])
        print(f"  {p['id']} | {p['en']} | {p.get('te', '-')} | {p['k']} | " + (f"map: {m[1]} | {m[2] or '-'} | {off(p['at'], m):.0f} m" if m else "NOT IN THE DOSSIER"))
    for q in d.get("quarters", []):
        near = min(known.values(), key=lambda m: off(q["at"], m), default=None)
        print(f"  quarter | {q['en']} | {q.get('te', '-')} | " + (f"nearest entry of the map: {near[1]} | {near[2] or '-'} | {off(q['at'], near):.0f} m" if near else "nothing near"))

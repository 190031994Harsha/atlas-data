"""Faults of the general program that were seen while going through the towns, sorted by the part that can repair them.   python pipelines/towns/cities/faults.py > ../atlas/docs/council/cities/_faults.md"""
import json
from collections import defaultdict
from pathlib import Path

HERE, by = Path(__file__).resolve().parent, defaultdict(list)
for slug in json.loads((HERE / "towns.json").read_text()):
    f = HERE / f"{slug}.json"
    for m in json.loads(f.read_text("utf-8")).get("mistakes", []) if f.exists() else []:
        by[m["for"]].append(f"- **{slug}** {', '.join(str(round(x, 5)) for x in m['at']) if m.get('at') else ''}: {m['what']}")
print("# Faults seen in the 27 towns, by owner\n\nWritten by `atlas-data/pipelines/towns/cities/faults.py` from the files of the towns; seen by the helpers in pictures of this round, not all proved twice. Position: lon, lat.")
for owner, rows in sorted(by.items(), key=lambda r: -len(r[1])): print(f"\n## {owner} ({len(rows)})\n" + "\n".join(rows))

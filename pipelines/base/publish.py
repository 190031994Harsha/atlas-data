"""Moves entries from catalog_pending.json to the catalogue once the file is in the release. python -m pipelines.base.publish ID [ID ...]"""
import json, sys
from pathlib import Path
here = Path(__file__).parent; live = here.parents[1] / "out/catalog.d/base.json"; wait = here / "catalog_pending.json"
a, b = json.loads(live.read_text(encoding="utf-8")), json.loads(wait.read_text(encoding="utf-8"))
a += [x for x in b if x["id"] in sys.argv[1:]]; b = [x for x in b if x["id"] not in sys.argv[1:]]
live.write_text("[\n " + ",\n ".join(json.dumps(x, ensure_ascii=False) for x in a) + "\n]\n", encoding="utf-8")
wait.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")

"""Join out/catalog.d/*.json (one list per builder) into out/catalog.json."""
import datetime, json
from pathlib import Path
OUT = Path(__file__).resolve().parents[1] / "out"
files, seen = [], set()
for p in sorted((OUT / "catalog.d").glob("*.json")):
    for item in json.loads(p.read_text(encoding="utf-8")):
        if item["id"] in seen:
            raise SystemExit(f"two builders use the id {item['id']}")
        seen.add(item["id"]); item["builder"] = p.stem; files.append(item)
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
(OUT / "catalog.json").write_text(json.dumps({"built_at": now, "files": files}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(files), "entries")

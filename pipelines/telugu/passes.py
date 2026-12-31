"""Third pass over the texts of the data: a back-translation by somebody who sees only the Telugu (rules: tools/telugu/PASSES.md of the app).

    python -m pipelines.telugu.passes blind NAME GROUP...    work/<NAME>.blind.json from work/<GROUP>.json with the corrections in fixes/ (GROUP-1, GROUP-2 ...)
    python -m pipelines.telugu.passes join NAME              work/<NAME>.compare.txt from work/<NAME>.back.json
"""
import hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).parent; WORK = HERE / "work"
read = lambda p: json.loads(p.read_text(encoding="utf-8"))


def now(group: str) -> list[dict]:
    rows = read(WORK / f"{group}.json")
    for f in sorted((HERE / "fixes").glob(f"{group}*.json")):
        if f.stem != group and not f.stem[len(group) + 1:].isdigit(): continue
        fix = {x["id"]: x for x in read(f)}
        for r in rows:
            if r["id"] in fix and fix[r["id"]]["was"] == r["te"]: r["te"] = fix[r["id"]]["te"]
    return rows


if __name__ == "__main__":
    cmd, name, *groups = sys.argv[1:]
    if cmd == "blind":
        rows = sorted((r for g in groups for r in now(g) if r.get("en")), key=lambda r: hashlib.md5(r["id"].encode()).hexdigest())
        (WORK / f"{name}.key.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        (WORK / f"{name}.blind.json").write_text(json.dumps([{"n": n, "te": r["te"]} for n, r in enumerate(rows)], ensure_ascii=False, indent=1), encoding="utf-8")
        print(len(rows))
    else:
        back = {b["n"]: b for b in read(WORK / f"{name}.back.json")}; rows = read(WORK / f"{name}.key.json")
        (WORK / f"{name}.compare.txt").write_text("\n".join(f"{r['id']}\n  en   {r['en']}\n  te   {r['te']}\n  back {back.get(n, {}).get('en', 'MISSING')}" + (f" [{back[n]['note']}]" if back.get(n, {}).get("note") else "") for n, r in enumerate(rows)), encoding="utf-8")
        print(len(rows), "missing", sum(n not in back for n in range(len(rows))))

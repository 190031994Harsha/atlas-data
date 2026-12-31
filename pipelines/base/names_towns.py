"""Telugu names from the lists of the towns (pipelines/towns/cities/*.json) for the map: names_te.json, entries by map number.

    python -m pipelines.base.names_towns work/ap.osm.pbf        (extract of the release; then `rebuild.yml -f what=base,places,units -f fresh=no`)

A place of a list carries the number of its map object. A quarter has only a point: it takes the settlement of the map with the same sound (fold) within
1.5 km, and only if there is exactly one. Objects that have a Telugu name keep it. Safe to run again: entries of before stay, also when the extract already carries them.
A name that the no-label rules refuse together with the other tags of its object is taken out here, also an entry of before; only their number is printed.
"""
import json, math, sys
from pathlib import Path
import osmium, osmium.filter
from pipelines.common.no_label import NoLabel
from pipelines.base.osm_telugu import ALL_TELUGU, TELUGU, SETTLED, english, key

HERE, CITIES, SOURCE = Path(__file__).parent, Path(__file__).resolve().parents[1] / "towns/cities", "list of the town"


def lists() -> tuple[dict[str, str], list[tuple[str, str, float, float]]]:
    by_id, quarters = {}, []
    for f in sorted(CITIES.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not isinstance(d, dict): continue
        for p in d.get("places") or []:
            if isinstance(p, dict) and str(p.get("id", "")).startswith("o:") and p.get("te"): by_id[p["id"][2:]] = p["te"]
        for q in d.get("quarters") or []:
            if isinstance(q, dict) and q.get("te") and q.get("at"): quarters.append((q["en"], q["te"], *q["at"]))
    return by_id, quarters


def main(extract: str) -> None:
    by_id, quarters = lists()
    found, near, rules, refused = {}, {}, NoLabel(), set()
    before = {k: v[0] for k, v in json.loads((HERE / "names_te.json").read_text(encoding="utf-8")).items() if isinstance(v, list)}
    refuse = lambda tags, te: (v := rules.verdict({**tags, "name:te": te})).drop or v.strip   # as leaks() in osm_filter.py
    for o in osmium.FileProcessor(extract).with_locations().with_filter(osmium.filter.KeyFilter("name", "name:en")):
        tags, i = {t.k: t.v for t in o.tags}, f"{o.type_str()}{o.id}"
        if (te := by_id.get(i) or before.get(i)) and refuse(tags, te): refused.add(i); continue
        if TELUGU.search(tags.get("name:te", "")) and "name:te:by" not in tags or TELUGU.search(tags.get("name", "")): continue
        names = english(tags)
        if i in by_id: found[i] = by_id[i]
        elif o.is_node() and tags.get("place") in SETTLED and names:
            for n, (en, te, x, y) in enumerate(quarters):
                km = 111 * math.hypot((o.lon - x) * math.cos(math.radians(y)), o.lat - y)
                if km < 1.5 and key(en) in {key(a) for a in names}: near.setdefault(n, []).append(i)
    for n, ids in near.items():
        if len(ids) == 1: found[ids[0]] = quarters[n][1]
    keep = {i: te for i, te in found.items() if ALL_TELUGU.fullmatch(te)}
    path = HERE / "names_te.json"
    table = json.loads(path.read_text(encoding="utf-8"))   # entries of before stay: an extract that was named with them is skipped above
    for i in refused: table.pop(i, None); keep.pop(i, None)
    lines = [f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in (table | {i: [keep[i], SOURCE] for i in sorted(keep)}).items()]
    path.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")
    print(f"places with a map number {len(by_id)}, quarters {len(quarters)}; new Telugu names: {len(keep)}, of them quarters {sum(len(v) == 1 for v in near.values())}; {len(found) - len(keep)} with other letters left out, {len(refused)} refused")


if __name__ == "__main__": main(sys.argv[1])

"""Puts names.json into the published files, and into the map extract from which the tiles are built.

    python -m pipelines.names.apply                        out/units/villages, out/search, out/travel/places.json, out/reach
    python -m pipelines.names.apply osm IN.pbf OUT.pbf     name:te of the features (before the base tiles and the places are built)

Safe to run again: the result is the same.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
from pipelines.base.telugu_names import shard_keys
from pipelines.common.no_label import NoLabel

ROOT, DATA = Path(__file__).resolve().parents[2], Path(__file__).with_name("names.json")
read = lambda f: json.loads(f.read_text(encoding="utf-8"))
write = lambda f, x: f.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def names() -> tuple[dict[str, str], set[str]]:
    d = read(DATA)
    return {k: v[0] for k, v in d["names"].items()}, set(d["drop"])


def published() -> None:
    te, drop = names()
    te = {k: v[0] for k, v in read(ROOT / "pipelines/base/telugu_villages.json")["names"].items()} | te      # the double names of Wikidata, too
    want = lambda i, now: te.get(i) or ("" if i in drop else now)
    n = {"villages": 0, "search": 0, "travel": 0, "reach": 0}
    for f in sorted((ROOT / "out/units/villages").glob("*.json")):
        d = read(f)
        for u in d["units"]:
            now = u["name"].get("te", "")
            if (new := want(u["id"], now)) != now:
                n["villages"] += 1
                if new: u["name"]["te"] = new
                else: del u["name"]["te"]
            te[u["id"]] = u["name"].get("te", ""); drop |= {u["id"]} if not te[u["id"]] else set()      # the search shows the name of the card
        write(f, d)
    search, changed, full, point = ROOT / "out/search", {}, {}, {}
    for f in sorted((search / "id").glob("*.json")):
        d = read(f)
        for r in d["rows"]:
            if (new := want(r[0], r[2])) != r[2]: r[2] = new; changed[r[0]] = r
            if r[2]: point[r[1], round(r[3], 3), round(r[4], 3)] = r[2]
        write(f, {**d, "rows": sorted(d["rows"])})
    shards = {f.stem: [r for r in read(f)["rows"] if r[0] not in changed] for f in search.glob("??.json")}
    for r in changed.values():
        for k in shard_keys(r): shards.setdefault(k, []).append(r)
    for k, rows in shards.items(): write(search / f"{k}.json", {"rows": sorted(rows, key=lambda x: (x[5], x[1]))})
    top = read(search / "top.json")
    for r in top["rows"]: r[2] = want(r[0], r[2])
    write(search / "top.json", top)
    n["search"] = len(changed)
    f = ROOT / "out/travel/places.json"
    d = read(f)
    for r in d["items"]:
        if (new := want(r[5], r[3])) != r[3]: r[3] = new; n["travel"] += 1
    write(f, d)
    # the lists of stations, hospitals ... carry no id: the same English name at the same point (100 m) as in the search
    for f in sorted((ROOT / "out/reach").glob("places-*.json")):
        d = read(f)
        for rows in d["kinds"].values():
            for r in rows:
                if r[2] and not r[3] and (new := point.get((r[2], round(r[0], 3), round(r[1], 3)))): r[3] = new; n["reach"] += 1
        write(f, d)
    print("changed", n)


def extract(src: str, dst: str) -> None:
    import osmium
    (named, drop), rules, n, gone = names(), NoLabel(), 0, 0
    te, drop = {k[2:]: v for k, v in named.items() if k.startswith("o:")}, {k[2:] for k in drop if k.startswith("o:")}
    with osmium.SimpleWriter(dst, overwrite=True) as w:
        for o in osmium.FileProcessor(src):
            i = f"{o.type_str()}{o.id}"
            if i in drop and "name:te" in o.tags:      # the name of another place
                w.add(o.replace(tags={x.k: x.v for x in o.tags if not x.k.startswith("name:te")})); gone += 1
                continue
            if i in te:
                t = {x.k: x.v for x in o.tags}
                if "name:te" not in t and ("name" in t or "name:en" in t) and not rules.verdict({**t, "name:te": te[i]}).drop:
                    w.add(o.replace(tags={**t, "name:te": te[i]})); n += 1
                    continue
            w.add(o)
    print("name:te added to", n, "of", len(te), "taken off", gone)


if __name__ == "__main__": extract(*sys.argv[2:4]) if sys.argv[1:2] == ["osm"] else published()

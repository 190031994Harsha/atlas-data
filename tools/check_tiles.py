"""Opens every PMTiles file and tests it against the contract and the law. Trusts no builder's report.

    python tools/check_tiles.py FOLDER_WITH_PMTILES [--full] [--sample 400] [--out REPORT_FOLDER]

--full reads the names of ALL tiles (needed before anything goes public); without it a sample of every zoom is read.
Tested: readable, zooms, layers, attributes, sizes, forbidden names and kinds, border features, names outside India,
codes and ranges of buildings, sum of the people dots, personal data in names and in the file header.
Nothing that breaks the law is ever printed, not even its tile: only file, layer, group and count.
"""
from __future__ import annotations
import argparse, json, random, re, sys, zlib
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_common as cc
import check_pmtiles as pm

BUDGET = 850_000_000
PLACE_K = set("food shop health school college worship sight museum park beach viewpoint hotel fuel charger bank police post office factory power water rail bus "
              "airport port toll sport market other".split())
SPEC = {  # layers with their attributes, lowest and highest zoom (CONTRACT.md, section 5)
    "base.pmtiles": (None, 0, 14), "india.pmtiles": (None, 0, 9),
    "units.pmtiles": ({x: {"id", "en"} for x in ("district", "mandal", "village", "town")}, 4, 13),
    "buildings.pmtiles": ({"b": {"h", "a", "t"}}, 13, 14), "places.pmtiles": ({"p": {"id", "k", "en", "r"}}, 5, 14),
    "people.pmtiles": ({"d": {"n"}}, 3, 12), "trees.pmtiles": ({"t": {"h"}}, 13, 14),
}
BIG_TILE = 500_000
LABELS: cc.Labels | None = None
INDIA = None


def begin(outline: str | None) -> None:
    global LABELS, INDIA
    LABELS = cc.Labels()
    if outline:
        import shapely
        from shapely.geometry import shape
        g = json.loads(Path(outline).read_text("utf-8"))
        INDIA = shapely.union_all([shape(f["geometry"]) for f in g["features"]]).buffer(0.05)
        shapely.prepare(INDIA)


TEXT = re.compile(rb'(?="((?:[^"\\\x00-\x1f]|\\.){3,200})")')      # from every quotation mark on: a single one among numbers must not shift the pairs


def texts(raw: bytes) -> set[str]:
    """The quoted texts in a tile that is no vector tile; the numbers around them are left alone."""
    out = set()
    for m in TEXT.findall(raw):
        try:
            out.add(json.loads(b'"' + m + b'"'))
        except ValueError:          # bytes of a number that only look like a text
            continue
    return out


def look(job: tuple) -> tuple[Counter, Counter, dict]:
    """One bundle of tiles: findings, measures, attributes per layer."""
    path, bundle, deep = job
    a, name = pm.Archive(path), Path(path).name
    bad, num, keys = Counter(), Counter(), defaultdict(set)
    for tid, run, n, at in bundle:
        z, x, y = pm.tile_xyz(tid)
        try:
            raw = a.tile(at, n)
            if a.type == 0:         # own formats (streets, cover): every text inside is tested, whatever the rest means
                num["tiles read"] += 1
                for v in texts(raw):
                    num["texts"] += 1
                    if g := LABELS.hit(v):
                        bad[("stop", f"text of an own format: group {g}")] += 1
                    if cc.personal(v):
                        bad[("stop", "text of an own format: personal data")] += 1
            if a.type != 1:
                continue
            ls = pm.layers(raw)
        except (ValueError, IndexError, OSError, EOFError, zlib.error):
            bad[("stop", f"zoom {z}: tile cannot be read")] += 1
            continue
        num["tiles read"] += 1
        num[f"tiles zoom {z}"] += 1
        for l in ls:
            keys[l.name] |= set(l.keys)
            num[f"features {l.name}"] += len(l)
            words = [v for v in l.values if isinstance(v, str)]
            hits = {v: g for v in words if (g := LABELS.hit(v))}
            by_kind = {v for v in words if v not in hits and LABELS.depends(v)}
            border = any(cc.BORDER_NAMES.search(v) for v in words)
            kinds = any(v.lower() in cc.BAD_KIND for v in words) and set(l.keys) & cc.KIND_KEYS or set(l.keys) & cc.BAD_KEYS
            edge = l.name in {"boundaries", "boundary", "admin", "border"} or set(l.keys) & cc.BORDER_KEYS
            private = {v for v in words if cc.personal(v)}
            if private:
                bad[("stop", f"layer {l.name}: personal data in an attribute")] += len(private)
            if l.name not in {"roads", "places", "district", "mandal", "village", "town"}:
                for what, rx in (("small", cc.HOME), ("small", cc.DOCTOR)):
                    if n_ := sum(bool(rx.search(v)) for v in words):
                        bad[(what, f"layer {l.name}: {'home' if rx is cc.HOME else 'practice'} with the name of a person?")] += n_
            outside = INDIA is not None and name == "india.pmtiles"
            sums = name == "people.pmtiles" and z == a.maxzoom
            ranges = name in {"buildings.pmtiles", "places.pmtiles", "trees.pmtiles"} and deep
            if not (hits or by_kind or border or kinds or edge or outside or sums or ranges):
                continue
            for tags, kind, shape in l.features(shape=bool(outside or sums or ranges)):
                for v in tags.values():
                    if v in by_kind and (g := LABELS.hit(v, tags)):
                        bad[("stop", f"layer {l.name}: name of the forbidden group {g}")] += 1
                    if v in hits and not cc.forgiven(hits[v], l.name, tags):
                        bad[("stop", f"layer {l.name}: name of the forbidden group {hits[v]}")] += 1
                    if isinstance(v, str) and border and cc.BORDER_NAMES.search(v):
                        bad[("stop", f"layer {l.name}: a name contradicts the official outline")] += 1
                for k, v in tags.items():
                    if (k in cc.KIND_KEYS and str(v).lower() in cc.BAD_KIND) or (k in cc.BAD_KEYS and v not in ("no", "", None, False)):
                        bad[("stop", f"layer {l.name}: a feature of a forbidden kind (key {k})")] += 1
                if edge:
                    level = str(tags.get("admin_level", tags.get("kind_detail", "")))
                    country = tags.get("kind") in {"country", "disputed", "unrecognized_country"} or level == "2" or any(tags.get(k) for k in ("disputed", "disputed_by", "claimed_by"))
                    if l.name not in {"district", "mandal", "village", "town"}:
                        bad[("stop", f"layer {l.name}: border of a country that is not the official outline") if country and kind != 1 else
                            ("soon", f"layer {l.name}: feature with a border tag")] += 1
                if outside and kind == 1 and any(k == "name" or k.startswith("name:") or k in ("en", "te") for k in tags):
                    import shapely
                    if not shapely.contains_xy(INDIA, *pm.lonlat(z, x, y, *shape[0][0], l.extent)):
                        bad[("soon", f"layer {l.name}: name outside India")] += 1
                if sums:
                    for p in shape:
                        for px, py in p:
                            if 0 <= px < l.extent and 0 <= py < l.extent:
                                num["people in dots"] += int(tags.get("n") or 0) * run
                if ranges:
                    odd = {"buildings.pmtiles": lambda t: not 0 <= (t.get("h") or 0) <= 1500 or t.get("t", 0) not in range(12) or t.get("y", 2016) not in range(2016, 2024) or (t.get("a") or 1) <= 0,
                           "places.pmtiles": lambda t: t.get("k") not in PLACE_K or t.get("r", 0) not in range(10) or not str(t.get("id", "")).startswith(("o:", "ov:")),
                           "trees.pmtiles": lambda t: not 0 < (t.get("h") or 0) <= 600}[name]
                    num["ranges checked"] += 1
                    if odd(tags):
                        bad[("soon", f"layer {l.name}: value outside the contract")] += 1
    return bad, num, dict(keys)


def outline_path() -> str | None:
    for p in (cc.ROOT / "rules/india_outline.geojson", cc.ROOT.parent / "atlas/rules/india_outline.geojson", cc.ROOT / "out/units/india.geojson"):
        if p.is_file():
            return str(p)
    return None


def check(folder: Path, full: bool, sample: int, r: cc.Report, workers: int = 4, people: float | None = None) -> None:
    files = sorted(folder.rglob("*.pmtiles"))
    r.note("files", len(files))
    if not files:
        r.add("small", folder.name, "no PMTiles file here: nothing was tested")
        return
    known = [f for f in files if f.name in SPEC]
    total = sum(f.stat().st_size for f in files)
    r.note("all files, MB", round(total / 1e6, 1))
    if total > BUDGET:
        r.add("stop", "all tile files", f"{total / 1e6:.0f} MB, the preview takes {BUDGET / 1e6:.0f} MB")
    for name in sorted(set(SPEC) - {f.name for f in known}):
        r.add("small", name, "not built yet")
    outline = outline_path()
    if not outline:
        r.add("small", "outline of India", "not found: names outside India were not tested")
    with ProcessPoolExecutor(workers, initializer=begin, initargs=(outline,)) as pool:
        for f in files:
            try:
                a = pm.Archive(f); index = a.index(); meta = a.meta()
            except Exception as e:  # noqa: BLE001
                r.add("stop", f.name, f"cannot be opened ({type(e).__name__})")
                continue
            for kind, n in cc.personal(json.dumps(meta, ensure_ascii=False)).items():
                r.add("stop", f.name, f"{kind} in the file header", n)
            if not meta.get("attribution"):
                r.add("small", f.name, "no attribution in the file header")
            want, lo, hi = SPEC.get(f.name, (None, None, None))
            if f.name not in SPEC:
                r.add("small", f.name, "file is not in the contract (section 5): needs an entry under Additions")
            elif (a.minzoom, a.maxzoom) != (lo, hi):
                r.add("small", f.name, f"zoom {a.minzoom} to {a.maxzoom}, contract says {lo} to {hi}")
            seen, unique = set(), []
            for e in index:
                if e[3] not in seen:
                    seen.add(e[3]); unique.append(e)
            by_zoom = defaultdict(list)
            for e in unique:
                by_zoom[pm.tile_xyz(e[0])[0]].append(e)
            for z in range(a.minzoom, a.maxzoom + 1):
                if not by_zoom[z] and a.type == 1:
                    r.add("soon", f.name, f"zoom {z} has no tiles")
            big = sum(e[2] > BIG_TILE for e in unique)
            if big:
                r.add("soon", f.name, f"tiles over {BIG_TILE // 1000} kB (slow on phones); largest {max(e[2] for e in unique) // 1000} kB", big)
            rnd = random.Random(7)
            need_all = f.name == "people.pmtiles"      # the sum needs every tile of the last zoom
            pick = [e for z, es in by_zoom.items() for e in (es if full or (need_all and z == a.maxzoom) else rnd.sample(es, min(len(es), sample)))]
            # Several places can share one stored tile (runs); dots are counted per place, everything else once.
            if need_all:
                pick = [e for e in index if pm.tile_xyz(e[0])[0] == a.maxzoom] + [e for e in pick if pm.tile_xyz(e[0])[0] != a.maxzoom]
            jobs = [(str(f), pick[i:i + 200], not full or i % 4000 == 0) for i in range(0, len(pick), 200)]
            num, keys = Counter(), defaultdict(set)
            for bad, n, k in pool.map(look, jobs):
                num += n
                for (level, what), c in bad.items():
                    r.add(level, f.name, what, c)
                for l, ks in k.items():
                    keys[l] |= ks
            r.note(f.name, f"{a.bytes / 1e6:.1f} MB, zoom {a.minzoom}-{a.maxzoom}, {len(unique)} tiles, {num['tiles read']} read, " + (f"{num['texts']} texts" if a.type == 0 else f"layers {', '.join(sorted(keys)) or '-'}"))
            if want is not None:
                for l, ks in want.items():
                    if l not in keys:
                        r.add("soon", f.name, f"layer {l} is missing")
                    elif ks - keys[l]:
                        r.add("soon", f.name, f"layer {l}: attribute {', '.join(sorted(ks - keys[l]))} is missing")
            if f.name == "people.pmtiles":
                r.note("people in dots, zoom %d" % a.maxzoom, num["people in dots"])
                if people and abs(num["people in dots"] / people - 1) > 0.01:
                    r.add("soon", f.name, f"dots add up to {num['people in dots']}, the districts to {people:.0f}")


def official_people() -> float | None:
    """Sum of the district projections, if the numbers builder has published them for every district."""
    m = cc.read_json(cc.ROOT / "out/stats/matrix/district.json")
    for key in ("population", "population_projected", "population_projection", "pop") if m else ():
        if (v := cc.matrix(m).get(key)) and None not in v.values():
            return sum(v.values())
    return None


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("folder", type=Path); p.add_argument("--full", action="store_true")
    p.add_argument("--sample", type=int, default=400); p.add_argument("--out"); p.add_argument("--workers", type=int, default=4)
    o = p.parse_args(); rep = cc.Report("tiles")
    check(o.folder, o.full, o.sample, rep, o.workers, official_people())
    sys.exit(rep.finish(o.out))

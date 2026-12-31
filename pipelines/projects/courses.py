"""Courses of the 241 roads, railways, canals and metros on the ground.

    python -m pipelines.projects.courses_osm work/ap.osm.pbf work/net.pkl.gz     once: the ways of the open map
    python -m pipelines.projects.courses probe NET SPEC.json [slug ...]          tries entries: length on the ground against the paper
    python -m pipelines.projects.courses find NET "Muddanur"                     stations, places, waters and ways of a name with their position
    python -m pipelines.projects.courses build NET                               writes out/projects/lines.geojson, lines-far.geojson, data/line_marks.json, data/line_list.tsv

Entries: pipelines/projects/data/lines/*.json, {slug: entry}. An entry:
    result   course    along ways of the open map
             straight  no paper publishes the course: a thin dashed line between the two named ends
             point     one place (station, bridge, junction): only the mark, `at`
             out       nothing is drawn, `reason` says why
    net      road | rail | water            refs    ["NH544G"]   road numbers      names  ["HNSS Main Canal"]  part of the name of the way
    legs     [[stop, stop, ...], ...]       a leg runs through its stops in this order; stop = {"at": [lon, lat], "en": "Muddanur", "osm": "node/1"}
    all      true: every way with one of these `names` in its name, or named exactly as one of `refs`; `box` [w, s, e, n] limits it
    plan     {"file", "feature", "parts"}: the course as an authority published it, already in out/ (then no net, no legs)
    cut      [from_km, to_km]               only this part of the leg, counted from its first stop, scaled to `chain_km` (length of the leg in the paper)
    length_km, length_from                  length in the paper and where it stands; checked, more than 15 % apart stops the build unless `why_length` explains it
    by, checked_by, reason, note
Nothing here is drawn by hand: stops only choose the way, the corners come from the map.
"""
from __future__ import annotations
import gzip, json, math, pickle, re, sys
from collections import defaultdict
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA, OUT = ROOT / "pipelines/projects/data", ROOT / "out/projects"
KINDS = {"road", "rail", "canal", "metro"}
OFF = {"road": 4.0, "rail": 1.0, "water": 6.0}     # price of a kilometre that does not carry the wanted number or name
LIMIT = 0.15


def norm(ref: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", ref.upper())


def metres(a, b) -> float:
    k = math.cos(math.radians((a[1] + b[1]) / 2e6))
    return math.hypot((a[0] - b[0]) * k, a[1] - b[1]) * 0.111195


def length(line) -> float:
    return sum(metres(a, b) for a, b in zip(line, line[1:]))


class Net:
    def __init__(self, path):
        self.raw = pickle.load(gzip.open(path)); self.cache = Path(str(path) + ".graph2"); self.made, self.ends, self.boxes = {}, {}, {}
        if self.cache.exists() and self.cache.stat().st_mtime > Path(path).stat().st_mtime: self.made, self.ends, self.boxes = pickle.loads(self.cache.read_bytes())

    def warm(self):
        """Keeps the cut ways for the next start."""
        for s in ("road", "rail", "water"): self.graph(s)
        self.cache.write_bytes(pickle.dumps((self.made, self.ends, self.boxes), 5))

    def graph(self, sort):
        """Ways cut at every shared corner."""
        if sort in self.made:
            return self.made[sort]
        ways = [w for w in self.raw["ways"] if w[1] == sort]
        seen = defaultdict(int)
        for w in ways:
            for p in set(w[3]):
                seen[p] += 1
            seen[w[3][0]] += 1; seen[w[3][-1]] += 1
        node, edges = {}, []
        for w in ways:
            start = 0
            for i in range(1, len(w[3])):
                if seen[w[3][i]] > 1 or i == len(w[3]) - 1:
                    a, b = (node.setdefault(p, len(node)) for p in (w[3][start], w[3][i]))
                    edges.append((a, b, w, w[3][start:i + 1])); start = i
        self.boxes[sort] = np.array([[min(p[0] for p in e[3]), min(p[1] for p in e[3]), max(p[0] for p in e[3]), max(p[1] for p in e[3])] for e in edges])
        got = self.made[sort] = (node, edges, np.array([length(e[3]) for e in edges])); self.ends[sort] = tuple(np.array([e[3][i] for e in edges]) for i in (0, -1))
        return got

    def wanted(self, sort, refs, names, near):
        """1 for ways that carry the number or name, else the price of leaving it."""
        refs, names = {norm(r) for r in refs or []}, [n.lower() for n in names or []]
        memo, price, edges = {}, {}, self.graph(sort)[1]
        for n in near:
            w = edges[n][2]
            if w[0] not in memo:
                t = w[2]
                have = {norm(x) for k in ("ref", "name", "old_ref", "alt_name", "official_name") for x in re.split(r"[;,/]", t.get(k, "")) if x}
                said = " ".join(t.get(k, "") for k in ("name", "name:en", "alt_name", "official_name")).lower()
                hit = bool(refs & have) or any(x in said for x in names)
                p = 1.0 if hit or not (refs or names) else OFF[sort]
                h = t.get("highway", "")
                if not hit and h in ("unclassified", "tertiary"): p *= 1.6
                if h.endswith("_link"): p *= 1.3
                if t.get("service") in ("yard", "siding", "spur", "crossover"): p *= 3
                if t.get("waterway") in ("river", "stream", "drain", "ditch") and not hit: p *= 3
                memo[w[0]] = (p, hit)
            price[n] = memo[w[0]][0]
        return price, memo

    def route(self, sort, stops, refs=None, names=None, reach=4000.0):
        """The cheapest way through the stops. Returns corners, share on the wanted ways, metres from each stop to the way."""
        from scipy.sparse import csr_matrix
        from scipy.sparse.csgraph import dijkstra
        node, edges, long = self.graph(sort)
        x, y = [s[0] for s in stops], [s[1] for s in stops]; room = max(0.25, 0.35 * max(max(x) - min(x), max(y) - min(y)))
        a, b = self.ends[sort]; inside = lambda q: (q[:, 0] > (min(x) - room) * 1e6) & (q[:, 0] < (max(x) + room) * 1e6) & (q[:, 1] > (min(y) - room) * 1e6) & (q[:, 1] < (max(y) + room) * 1e6)  # noqa: E731
        near = np.flatnonzero(inside(a) | inside(b)).tolist()
        price, memo = self.wanted(sort, refs, names, near); any_hit = any(h for _, h in memo.values())
        extra, count, snapped, off = [], len(node), [], []
        for s in stops:
            p = (round(s[0] * 1e6), round(s[1] * 1e6)); best = None
            dx, dy = reach / 0.111195 / math.cos(math.radians(s[1])), reach / 0.111195
            q = self.boxes[sort][near]; close = (q[:, 0] < p[0] + dx) & (q[:, 2] > p[0] - dx) & (q[:, 1] < p[1] + dy) & (q[:, 3] > p[1] - dy)
            for n in np.array(near)[close].tolist():
                e = edges[n]; hit = memo[e[2][0]][1] or not any_hit
                for i, q in enumerate(e[3]):
                    if abs(q[0] - p[0]) > dx or abs(q[1] - p[1]) > dy: continue
                    m = metres(p, q); v = m * (1 if hit else 6)
                    if best is None or v < best[0]: best = (v, n, i, m)
            if best is None:
                raise ValueError(f"no way within {reach / 1000:.0f} km of {s}")
            snapped.append(best[1:3]); off.append(round(best[3]))
        cost, piece = {}, {}

        def add(a, b, c, line):
            for x, y, l in ((a, b, line), (b, a, line[::-1])):
                if (x, y) not in cost or c < cost[x, y]: cost[x, y], piece[x, y] = c, l
        by_edge = defaultdict(list)
        for k, (n, i) in enumerate(snapped): by_edge[n].append((i, count + k))
        for n in near:
            e = edges[n]
            if n in by_edge:
                last, at = e[0], 0
                for i, v in sorted(by_edge[n]):
                    add(last, v, length(e[3][at:i + 1]) * price[n] + 1e-3, e[3][at:i + 1]); last, at = v, i
                add(last, e[1], length(e[3][at:]) * price[n] + 1e-3, e[3][at:])
            else:
                way = e[2][2].get("oneway")
                f = 1.15 if way == "yes" else 1.0
                c = long[n] * price[n] + 1e-3
                for x, y, l, z in ((e[0], e[1], e[3], c * (f if way == "-1" else 1)), (e[1], e[0], e[3][::-1], c * f)):
                    if (x, y) not in cost or z < cost[x, y]: cost[x, y], piece[x, y] = z, l
        keys = list(cost); total = count + len(stops)
        m = csr_matrix((np.fromiter(cost.values(), float, len(keys)), ([k[0] for k in keys], [k[1] for k in keys])), shape=(total, total))
        line, off_way = [], 0.0
        for k in range(len(stops) - 1):
            d, prev = dijkstra(m, indices=count + k, return_predecessors=True); v = count + k + 1
            if not math.isfinite(d[v]): raise ValueError(f"stops {k} and {k + 1} are not joined in the map")
            hops = []
            while v != count + k: hops.append((prev[v], v)); v = prev[v]
            for h in reversed(hops):
                part = piece[h]; line += part if not line else part[1:]
                if cost[h] > 1.31 * length(part) + 1: off_way += length(part)
        return line, 1 - off_way / max(length(line), 1), off

    def named(self, sort, names, box=None, refs=None):
        names, refs, out = [n.lower() for n in names or []], {norm(x) for x in refs or []}, []
        for _, s, t, p in self.raw["ways"]:
            said = " ".join(t.get(k, "") for k in ("name", "name:en", "alt_name", "official_name")).lower()
            if s == sort and (any(n in said for n in names) or norm(t.get("name", "")) in refs) and (not box or box[0] * 1e6 < p[0][0] < box[2] * 1e6 and box[1] * 1e6 < p[0][1] < box[3] * 1e6): out.append(p)
        return out


def part_of(line, a_km, b_km):
    out, at = [], 0.0
    for p, q in zip(line, line[1:]):
        m = metres(p, q); lo, hi = max(a_km * 1000 - at, 0), min(b_km * 1000 - at, m)
        if hi > lo and m:
            mix = lambda f: (round(p[0] + (q[0] - p[0]) * f), round(p[1] + (q[1] - p[1]) * f))  # noqa: E731
            if not out: out.append(mix(lo / m))
            out.append(mix(hi / m))
        at += m
    return out


def course(net: Net, e: dict) -> dict:
    """{lines, km, share, off}"""
    if e["result"] == "straight":
        lines = [[tuple(round(c * 1e6) for c in s["at"]) for s in leg] for leg in e["legs"]]
        return {"lines": lines, "km": sum(map(length, lines)) / 1000, "share": 1.0, "off": []}
    if e.get("plan"):
        g = json.loads((ROOT / e["plan"]["file"]).read_text("utf-8"))["features"][e["plan"]["feature"]]["geometry"]; got = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
        lines = [[(round(x * 1e6), round(y * 1e6)) for x, y in got[i]] for i in e["plan"].get("parts", range(len(got)))]
        return {"lines": lines, "km": sum(map(length, lines)) / 1000, "share": 1.0, "off": []}
    lines, shares, offs = [], [], []
    if e.get("all"): lines = net.named(e["net"], e.get("names"), e.get("box"), e.get("refs")); shares = [1.0]
    for leg in e.get("legs", []):
        line, share, off = net.route(e["net"], [s["at"] for s in leg], e.get("refs"), e.get("names"), e.get("reach_m", 4000))
        if e.get("cut"):
            f = length(line) / 1000 / e.get("chain_km", length(line) / 1000); line = part_of(line, e["cut"][0] * f, e["cut"][1] * f)
        lines.append(line); shares.append(share); offs.append(off)
    if not lines: raise ValueError("no way found")
    return {"lines": lines, "km": sum(map(length, lines)) / 1000, "share": min(shares), "off": offs}


def one(e: dict):
    try: return course(NET, e)
    except ValueError as x: return str(x)


def courses(net: Net, todo: dict, keep: Path) -> dict:
    """All courses, four at a time; an entry that has not changed is not worked out again (as long as this file and the map are the same)."""
    global NET
    import hashlib, multiprocessing
    NET = net; sign = lambda e: hashlib.sha1((json.dumps([e.get(k) for k in ("result", "net", "refs", "names", "legs", "all", "box", "cut", "chain_km", "reach_m", "plan")]) + Path(__file__).read_text("utf-8").split("def one(")[0]).encode()).hexdigest()  # noqa: E731
    known = pickle.loads(keep.read_bytes()) if keep.exists() else {}
    keys = {k: sign(e) for k, e in todo.items() if e["result"] in ("course", "straight")}
    new = [k for k, h in keys.items() if h not in known]
    for s in ("road", "rail", "water"): net.graph(s)
    with multiprocessing.get_context("fork").Pool(3) as pool: known.update(zip([keys[k] for k in new], pool.map(one, [todo[k] for k in new], 1)))
    keep.write_bytes(pickle.dumps(known, 5))
    return {k: known[h] for k, h in keys.items()}


def entries() -> dict:
    out = {}
    for f in sorted((DATA / "lines").glob("*.json")):
        for k, v in json.loads(f.read_text("utf-8")).items():
            if k in out: raise SystemExit(f"{k} stands in two files")
            out[k] = v
    return out


def verdict(e, c) -> str:
    want = e.get("length_km")
    d = "" if not want else f"{(c['km'] / want - 1) * 100:+.0f} %"
    bad = want and abs(c["km"] / want - 1) > LIMIT and not e.get("why_length") and e["result"] == "course"
    return f"{c['km']:.1f} km, paper {want}, {d}, on the wanted way {c['share']:.0%}, stops off by {c['off']} m" + (" <<< LENGTH" if bad else "") + (" <<< STRAY" if c["share"] < 0.7 else "")


def simple(line, tol_m):
    """Douglas-Peucker in metres."""
    if len(line) < 3: return line
    k = math.cos(math.radians(line[0][1] / 1e6)); p = np.array(line, float) * [k * 0.111195, 0.111195]
    keep = np.zeros(len(p), bool); keep[[0, -1]] = True; todo = [(0, len(p) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2: continue
        d = p[b] - p[a]; n = math.hypot(*d); q = p[a + 1:b] - p[a]
        if n: t = np.clip(q @ d / n ** 2, 0, 1); dist = np.hypot(*(q - t[:, None] * d).T)
        else: dist = np.hypot(*q.T)
        i = int(dist.argmax())
        if dist[i] > tol_m: keep[a + 1 + i] = True; todo += [(a, a + 1 + i), (a + 1 + i, b)]
    return [x for x, y in zip(line, keep) if y]


def middle(lines):
    line = max(lines, key=length); half = length(line) / 2000
    return part_of(line, 0, half)[-1]


def build(net: Net, loose: bool = False) -> None:
    rows = {r["id"][2:]: r for r in json.loads((OUT / "index.json").read_text("utf-8")) if r["kind"] in KINDS}
    todo, near, far, marks, listed, stop = entries(), [], [], {}, [], []
    done = courses(net, todo, net.cache.with_suffix(".courses"))
    for slug in sorted(rows):
        e = todo.get(slug)
        if not e: stop.append(f"{slug}: no entry"); continue
        result, km = e["result"], None
        if result in ("course", "straight"):
            c = done[slug]
            if isinstance(c, str): stop.append(f"{slug}: {c}"); continue
            if "<<<" in verdict(e, c) and not e.get("why_length"): stop.append(f"{slug}: {verdict(e, c)}")
            km = round(c["km"], 1)
            for tol, to, digits in ((2.5, near, 5), (250, far, 3)):
                shape = [[[round(x / 1e6, digits), round(y / 1e6, digits)] for x, y in simple(l, tol)] for l in c["lines"]]
                shape = [[p for i, p in enumerate(l) if not i or p != l[i - 1]] for l in shape]; shape = [l for l in shape if len(l) > 1]
                props = {"id": "p:" + slug, "km": km}
                if result == "straight": props["dash"] = 1
                if e.get("plan"): props["plan"] = 1
                if e.get("cut"): props["cut"] = 1
                if result == "course" and e.get("length_km") and km < 0.85 * e["length_km"]: props["of"] = e["length_km"]
                if shape: to.append({"type": "Feature", "properties": props, "geometry": {"type": "MultiLineString", "coordinates": shape} if len(shape) > 1 else {"type": "LineString", "coordinates": shape[0]}})
            if result == "course":
                m = middle(c["lines"]); marks["p:" + slug] = {"at": [round(m[0] / 1e6, 5), round(m[1] / 1e6, 5)], "how": "course", "km": km}
        elif result == "point" and e.get("at"):
            marks["p:" + slug] = {"at": [round(c, 5) for c in e["at"]], "how": "point", "osm": e.get("osm"), "exact": bool(e.get("exact")), **({"pin": {"en": e["place"]}, "pin_source": "src:osm"} if e.get("place") else {})}
        listed.append([slug, rows[slug]["name"]["en"], result, "" if km is None else str(km), str(e.get("length_km") or ""), e.get("why_length") or e.get("reason") or "", e.get("by") or "", e.get("checked_by") or ""])
    for s in stop: print("STOP", s)
    dump = lambda f, x: f.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")  # noqa: E731
    dump(OUT / "lines.geojson", {"type": "FeatureCollection", "features": near}); dump(OUT / "lines-far.geojson", {"type": "FeatureCollection", "features": far})
    (DATA / "line_marks.json").write_text(json.dumps(marks, ensure_ascii=False, indent=0) + "\n", "utf-8")
    (DATA / "line_list.tsv").write_text("\n".join("\t".join(r) for r in [["project", "name", "result", "km on the ground", "km in the paper", "reason", "by", "checked by"], *listed]) + "\n", "utf-8")
    size = {f: len(gzip.compress((OUT / f).read_bytes())) // 1024 for f in ("lines.geojson", "lines-far.geojson")}
    count = defaultdict(int)
    for r in listed: count[r[2]] += 1
    print(dict(count), "of", len(rows), "packed KB", size, len(stop), "to repair")
    if stop and not loose: raise SystemExit(1)


def find(net: Net, word: str) -> None:
    w, seen = word.lower(), set()
    said = lambda t: " / ".join(dict.fromkeys(v for k, v in t.items() if k.startswith(("name", "alt_name", "official_name")) and v.isascii()))  # noqa: E731
    for i, (x, y), t in net.raw["points"] + net.raw["areas"]:
        if w in said(t).lower(): print(f"{x / 1e6:.5f}, {y / 1e6:.5f}  {i}  {said(t)}  {[f'{k}={v}' for k, v in t.items() if not k.startswith('name')]}")
    for i, s, t, p in net.raw["ways"]:
        n = said(t)
        if (w in n.lower() or norm(word) in [norm(r) for r in t.get('ref', '').split(';')]) and (n, t.get("highway")) not in seen and len(seen) < 40:
            seen.add((n, t.get("highway"))); q = p[len(p) // 2]; print(f"way {s} {q[0] / 1e6:.5f}, {q[1] / 1e6:.5f}  {i}  {n}  {[f'{k}={v}' for k, v in t.items() if not k.startswith('name')]}")


if __name__ == "__main__":
    cmd, net = sys.argv[1], Net(sys.argv[2])
    if cmd == "warm": net.warm()
    elif cmd == "build": build(net, "--loose" in sys.argv)
    elif cmd == "find":
        for word in sys.argv[3:]: print("==", word); find(net, word)
    else:
        for slug, e in json.loads(Path(sys.argv[3]).read_text("utf-8")).items():
            if len(sys.argv) > 4 and slug not in sys.argv[4:]: continue
            if e["result"] not in ("course", "straight"): print(f"{slug}: {e['result']} {e.get('reason', '')}"); continue
            try: print(f"{slug}: {verdict(e, course(net, e))}")
            except ValueError as x: print(f"{slug}: FAIL {x}")

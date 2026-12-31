"""All small streets beside the main-road graph, in pieces by region, for exact navigation to the door.

    python pipelines/travel/streets.py work/osm work out/travel work/streets.pmtiles

Runs graph.py first (roads-core.bin and roads-shape-NN.bin come from the same run) and then hangs the small streets on it.
Reads besides: work/osm/search.osm.pbf (places and house numbers) and marks.osm.pbf (landmarks, speed breakers, rivers and canals), both already through the no-label filter.
Format of the file: pipelines/travel/STREETS.md.  Prints totals only, never a name.
"""
from __future__ import annotations
import gzip, json, math, re, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
import osmium
import shapely
from pipelines.common.no_label import CONTACT, NoLabel, without_contacts
from pipelines.travel import graph as g
from pipelines.travel.graph import varint

SMALL = {"unclassified": 5, "residential": 6, "living_street": 6, "road": 6, "service": 7, "pedestrian": 7}
NOT_SERVICE = {"driveway", "parking_aisle", "emergency_access", "drive-through"}
FOOT_ONLY = 6                                           # kind in the limits: no vehicle at all
Z_GRAPH, Z_MARKS, Z_SEARCH = 12, 11, 10
TOL = 0.00003                                           # simplification, degrees (3 m)
CITIES = {"Vijayawada": (80.55, 16.45, 80.75, 16.58), "Visakhapatnam": (83.08, 17.58, 83.44, 17.92), "Tirupati": (79.35, 13.58, 79.50, 13.70), "Kurnool": (77.94, 15.72, 78.10, 15.88)}

# A street name that is really the house of somebody, or the way to it. Public houses (guest house, light house) are no homes.
PUBLIC_HOUSE = re.compile(r"\b(?:guest|light|power|rest|ware|round|custom|customs|court|club|pump|opera|slaughter|state|town|traveller'?s|inspection|clearing|old age|green|boat)[\s-]*(?:house|home)\b", re.I)
HOME = re.compile(r"\b(?:house|houses|home|homes|residence|residency|niwas|nivas|nivasam|nilayam|nilayamu|illu|gruham|gruha|kutir|kuteer|farm\s?house|villa|villas|private|family|farm|own)\b|\b[sdwc]/o\b|\b(?:my|our|mr(?! ?(?:palli|nagar))|mrs|shri\.? ?mr)\b|\bgaru\b|'s (?:place|house|home|street to)|ఇల్లు|ఇంటి|నిలయం|నివాస|గృహ|గారి", re.I)
# On maps a short street often carries the name of the person or the house at its end. So a name counts only if it says that it is a street or a quarter.
STREET = re.compile(r"\b(?:roads?|raod|raods|roafd|rode|rd|rds|streets?|sreet|steet|streat|stret|st|lanes?|ln|lines?|marga?|margam?|ve+dh?i|ve+th?i|ve+dhu?lu|bee?dh?i|sandu|sandhu|galli|gali|rasta|raasta|dari|daari|baata|bata|theru|salai|sale|oni|"
                    r"\w*nagar|nagara|nagaram|colony|colon[iy]e?s?|\w*ba[jz]+a+r|by[\s-]?pass|high\s?way|expressway|main|cross|crossroads?|x roads?|bund|katta|karakatta|ghat|layout|lay out|avenue|ave|boulevard|way|walkway|drive|path|circle|chowk|centre|center|junction|jn|flyover|"
                    r"fly over|over ?bridge|under ?bridge|underpass|bridge|causeway|ring|link|approach|service|loop|ramp|agraharam|village|town|township|thanda|area|sector|block|phase|ward|extension|enclave|gardens?|peta|pet|palem|pathway|corridor|brts|parking)\b"
                    r"|^\d+ ?(?:st|nd|rd|th)$|^(?:NH|SH|MDR|AH)[\s-]?\d+\w?$"
                    r"|రోడ్|వీధి|వీధు|నగర్|నగరం|కాలనీ|కాలని|బజార్|బజారు|మార్గ|దారి|రహదారి|సందు|లైన్|లేన్|బైపాస్|వంతెన|ఫ్లై\s?ఓవర్|హైవే|ఎక్స్\s?ప్రెస్|క్రాస్|మెయిన్|స్ట్రీట్|గ్రామం|అగ్రహారం|సర్కిల్|సెంటర్|కూడలి|కట్ట|బాట", re.I)
NUMBER = re.compile(r"(?=.*\d)[0-9A-Za-z/\\\-.,# &]{1,20}")


def private(name: str) -> bool:
    return bool(HOME.search(PUBLIC_HOUSE.sub(" ", name)) or CONTACT.search(name))


class Names:
    """Which names may be shown: no-label rules as for any plain name, no contacts, no homes of persons."""
    def __init__(self): self.rules, self.seen, self.dropped, self.kept, self.plain = NoLabel(), {}, 0, set(), set()
    def ok(self, n: str) -> bool:
        if n not in self.seen:
            self.seen[n] = not n or (self.rules.name_ok(n) and not private(n)); self.dropped += not self.seen[n]
        return self.seen[n]
    def clean(self, name: tuple[str, str, str]) -> tuple[str, str, str]:
        ref = name[0] if self.ok(name[0]) else ""
        if not all(self.ok(n) for n in name): return ref, "", ""
        for n in name[1:]:
            if n: (self.kept if STREET.search(n) else self.plain).add(n)
        return ref, *(n if STREET.search(n) else "" for n in name[1:])


def tile_of(x: int, y: int, z: int) -> tuple[int, int]:
    """Web Mercator tile of a point in degrees x 1e5."""
    n = 1 << z; s = math.sin(math.radians(y / 1e5))
    return int((x / 1e5 + 180) / 360 * n), int((0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n)


# ---------------------------------------------------------------- one tile of the graph

def encode(nodes: list, edges: list, bans: list, limits: list, names: list) -> bytes:
    """nodes (x, y, kind, number, part); edges (a, b, len, cls, flags, name, climb, [(x, y), ...] inner points); bans (from, node, to); limits (edge, kind, value)"""
    js = json.dumps(names, ensure_ascii=False, separators=(",", ":")).encode()
    x, y = nodes[0][:2] if nodes else (0, 0)
    out = [varint([1, x, y, len(js)]), js, varint([len(nodes)])]
    v, last = [], [0, 0, 0]
    for nx, ny, kind, no, part in nodes:
        v += [nx - x, ny - y, kind]; x, y = nx, ny
        if kind: v.append(no - last[kind]); last[kind] = no
        if kind == 2: v.append(part)
    v.append(len(edges)); out.append(varint(v))
    for a, b, length, cls, flags, name, climb, inner in edges:
        v = [name, climb, len(inner)]; x, y = nodes[a][:2]
        for px, py in inner: v += [px - x, py - y]; x, y = px, py
        out += [varint([a, b - a, length]), bytes((cls, flags)), varint(v)]
    out.append(varint([len(bans)] + [k for t in bans for k in t] + [len(limits)] + [k for t in limits for k in t]))
    return b"".join(out)


def tidy(nodes: list, edges: list, bans: list, limits: list) -> tuple[list, list, list, list]:
    """Neighbours in space become neighbours in the file: 2 % smaller."""
    no = sorted(range(len(nodes)), key=lambda i: g.hilbert((nodes[i][0] - 7_000_000) & 0x1fffff, (nodes[i][1] - 1_000_000) & 0x1fffff, 1 << 21)); new = {i: k for k, i in enumerate(no)}
    edges = [(new[a], new[b], *r) for a, b, *r in edges]; eo = sorted(range(len(edges)), key=lambda i: edges[i][:2]); en = {i: k for k, i in enumerate(eo)}
    turn = lambda k: k if k & 1 else en[k >> 1] * 2
    return [nodes[i] for i in no], [edges[i] for i in eo], sorted((turn(f), new[n], turn(t)) for f, n, t in bans), sorted((en[e], k, v) for e, k, v in limits)


def decode(b: bytes) -> tuple[list, list, list, list, list]:
    """The other way round; the same five lists as encode() takes. Bytes after them are ignored."""
    i = 0
    def one() -> int:
        nonlocal i
        x = s = 0
        while True:
            c = b[i]; i += 1; x |= (c & 127) << s; s += 7
            if c < 128: return (x >> 1) ^ -(x & 1)
    if one() != 1: raise ValueError("unknown version")
    x, y, n = one(), one(), one(); names = json.loads(b[i:i + n]); i += n
    nodes, edges, last = [], [], [0, 0, 0]
    for _ in range(one()):
        x += one(); y += one(); kind = one(); no = part = 0
        if kind: last[kind] += one(); no = last[kind]
        if kind == 2: part = one()
        nodes.append((x, y, kind, no, part))
    for _ in range(one()):
        a = one(); to = a + one(); length = one(); cls, flags = b[i], b[i + 1]; i += 2; name, climb = one(), one(); x, y = nodes[a][:2]; inner = []
        for _ in range(one()): x += one(); y += one(); inner.append((x, y))
        edges.append((a, to, length, cls, flags, name, climb, inner))
    bans = [(one(), one(), one()) for _ in range(one())]; limits = [(one(), one(), one()) for _ in range(one())]
    return nodes, edges, bans, limits, names


# ---------------------------------------------------------------- reading

def read_streets(path: Path, near, names: Names) -> tuple[list, dict]:
    """Ways as (refs, attributes, way, way); attributes as in graph.py: (class, one-way, flags, lanes, name, speed, limits)."""
    ways, where = [], {}
    for o in osmium.FileProcessor(str(path), osmium.osm.NODE | osmium.osm.WAY).with_locations().with_filter(osmium.filter.KeyFilter("highway")):
        if o.type_str() != "w": continue
        t = {x.k: x.v for x in o.tags}; hw = t.get("highway")
        if hw not in SMALL or t.get("service") in NOT_SERVICE or t.get("construction") == "yes" or t.get("impassable") == "yes" or t.get("area") == "yes": continue
        foot = hw == "pedestrian"
        if t.get("access") in g.CLOSED or t.get("foot") in ("no", "private") if foot else g.closed(t): continue
        nodes = [(n.ref, n.lon, n.lat) for n in o.nodes if n.location.valid()]
        if len(nodes) < 2: continue
        m = nodes[len(nodes) // 2]
        if not shapely.contains_xy(near, m[1], m[2]): continue
        for r, x, y in nodes: where[r] = (x, y)
        d = 0 if foot else g.oneway(t); refs = [r for i, (r, _, _) in enumerate(nodes) if not i or r != nodes[i - 1][0]]
        if len(refs) < 2: continue
        if d < 0: refs.reverse()
        limits = g.limits_of(t) + (((FOOT_ONLY, 1),) if foot else ())
        ways.append((refs, (SMALL[hw], abs(d), g.flags_of(t) | (g.F_NOBIKE if foot else 0), g.lanes_of(t), names.clean(g.name_of(t)), 0, limits), o.id, o.id))
    return ways, where


# ---------------------------------------------------------------- the second pass

def cut_and_join(ways: list, where: dict, core_points: set, restrict: list, blocked: set) -> list:
    """Edges between points where something can change. A closed gate or a bollard ends the street on both sides, but the houses before it stay reachable."""
    use, new = defaultdict(int), -1
    for refs, *_ in ways:
        for i, r in enumerate(refs): use[r] += 2 if 0 < i < len(refs) - 1 else 1
    must = {r for r, n in use.items() if n > 2 or r in core_points or r in blocked} | {v for _, _, v, _ in restrict if v in use}
    pieces = []
    for refs, at, wa, wb in ways:
        s, seen = 0, {refs[0]}
        for i in range(1, len(refs)):
            r = refs[i]
            if i < len(refs) - 1 and r not in must and r not in seen: seen.add(r); continue
            part = refs[s:i + 1]; s = i; seen = {r}
            for e in (0, -1):
                if part[e] in blocked:
                    where[new] = where[part[e]]; part = [new] + part[1:] if e == 0 else part[:-1] + [new]; new -= 1
            if part[0] == part[-1]:                                         # a loop gets a point in its middle, so that no edge begins and ends at the same point
                h = len(part) // 2
                if h: pieces += [(part[:h + 1], at, wa, wb), (part[h:], at, wa, wb)]
            else: pieces.append((part, at, wa, wb))
    return g.joined(pieces, must)


def connected(pieces: list, core_points: set) -> np.ndarray:
    """Which edges belong to the part from which one gets everywhere and back. The core is one point here: it is connected in itself, and so is every point on it."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    ids = {}
    num = lambda r: 0 if r in core_points else ids.setdefault(r, len(ids) + 1)
    a = np.array([num(p[0][0]) for p in pieces], int); b = np.array([num(p[0][-1]) for p in pieces], int)
    one = np.array([p[1][1] for p in pieces], int); foot = np.array([any(k == FOOT_ONLY for k, _ in p[1][6]) for p in pieces], bool); n = len(ids) + 1
    f, t = np.r_[a[~foot], b[~foot & (one == 0)]], np.r_[b[~foot], a[~foot & (one == 0)]]
    lab = connected_components(coo_matrix((np.ones(len(f)), (f, t)), shape=(n, n)), directed=True, connection="strong")[1]
    good = lab == lab[0]; keep = good[a] & good[b] & ~foot
    # foot streets: any that touch the rest, also over one another
    f, t = np.where(good[a], 0, a), np.where(good[b], 0, b)
    lab = connected_components(coo_matrix((np.ones(int(foot.sum())), (f[foot], t[foot])), shape=(n, n)), directed=False)[1]
    return keep | foot & (lab[f] == lab[0]) & (lab[t] == lab[0]) if foot.any() else keep


def lay_points(core, attached: dict, refs: list, where: dict) -> dict:
    """Coordinates in degrees x 1e5; two different points never share one (a free point then moves by 1 m)."""
    at, taken = {}, set()
    for r, n in core.nid.items(): at[r] = (int(core.q[n][0]), int(core.q[n][1])); taken.add(at[r])
    ring = sorted(((dx, dy) for dx in range(-6, 7) for dy in range(-6, 7)), key=lambda d: d[0] ** 2 + d[1] ** 2)
    for r in sorted((r for r in refs if r not in core.nid), key=lambda r: r not in attached):
        x, y = round(where[r][0] * 1e5), round(where[r][1] * 1e5)
        at[r] = next((x + dx, y + dy) for dx, dy in ring if (x + dx, y + dy) not in taken); taken.add(at[r])
    return at


def heights(core, attached: dict, refs: list, where: dict, pieces: list, length: np.ndarray) -> dict:
    """Core points keep the height of the core. Elsewhere the low middle of nine places 30 m apart (trees and houses stick out of the surface model), then half of the mean of the neighbours within 200 m."""
    h = {r: core.nh[r] for r in refs if r in core.nid}
    for r in refs:
        if r in attached and r not in h:
            e, part = attached[r]; s = core.smooth[e]; p = core.pieces[e][0]
            line = s + np.linspace(core.nh[p[0]] - s[0], core.nh[p[-1]] - s[-1], len(s)); h[r] = float(np.interp(part * (len(s) - 1), np.arange(len(s)), line))
    free = [r for r in refs if r not in h]
    if not free: return h
    xy = np.array([where[r] for r in free]); d = np.array([-1, 0, 1]) * 0.00028
    H = core.dem.at((xy[:, 0, None] + np.repeat(d, 3)).ravel(), (xy[:, 1, None] + np.tile(d, 3)).ravel()).reshape(-1, 9); H.sort(axis=1)
    raw = dict(zip(free, H[:, 3:5].mean(1).tolist())); raw.update(h)
    total, count = defaultdict(float), defaultdict(int)
    for p, l in zip(pieces, length):
        if l < 200:
            a, b = p[0][0], p[0][-1]; total[a] += raw[b]; count[a] += 1; total[b] += raw[a]; count[b] += 1
    for r in free: h[r] = (raw[r] + total[r] / count[r]) / 2 if count[r] else raw[r]
    return h


def build(core, ways: list, where: dict) -> tuple[dict, dict, list]:
    """Tiles {(x, y): bytes before packing}, numbers for the report, and the streets that were kept."""
    for r, c in core.where.items(): where.setdefault(r, c)                  # `where` grows: the ends of streets at gates come to it as well
    attached = {}                                                           # point inside a core edge -> (edge, share of its length from a to b)
    want = {r for refs, *_ in ways for r in refs}
    for e, (refs, *_r) in enumerate(core.pieces):
        if any(r in want for r in refs[1:-1]):
            xy = np.array([where[r] for r in refs]); c = np.r_[0, np.cumsum(g.metres(xy[:-1, 0], xy[:-1, 1], xy[1:, 0], xy[1:, 1]))]
            for r, d in zip(refs[1:-1], c[1:-1]):
                if r in want: attached[r] = (e, float(d / max(c[-1], 0.1)))
    points = set(core.nid) | set(attached)
    pieces = cut_and_join(ways, where, points, core.restrict, core.blocked)
    keep = connected(pieces, points)

    def lengths(ps):
        off = np.cumsum([0] + [len(p[0]) for p in ps]); xy = np.array([where[r] for p in ps for r in p[0]], float).reshape(-1, 2)
        d = np.r_[g.metres(xy[:-1, 0], xy[:-1, 1], xy[1:, 0], xy[1:, 1]), 0]; d[off[1:] - 1] = 0
        return xy, off, np.add.reduceat(d, off[:-1])
    xy, off, length = lengths(pieces); cls = np.array([p[1][0] for p in pieces])
    km = {"all": {}, "kept": {}}
    for c in range(8):
        if (cls == c).any(): km["all"][c], km["kept"][c] = round(length[cls == c].sum() / 1000), round(length[(cls == c) & keep].sum() / 1000)
    pieces = [p for p, k in zip(pieces, keep) if k]

    # a forbidden turn can only be written when its streets lie in one tile: streets that may be used both ways begin at the point of the turn
    turn = {v for _, _, v, _ in core.restrict}
    pieces = [(p[0][::-1], p[1], p[3], p[2]) if p[0][-1] in turn and p[0][0] not in turn and not p[1][1] else p for p in pieces]
    refs_ = list(dict.fromkeys(r for p in pieces for r in (p[0][0], p[0][-1])))
    at = lay_points(core, attached, refs_, where)
    order = lambda r: g.hilbert((at[r][0] - 7_000_000) >> 4, (at[r][1] - 1_000_000) >> 4)
    pieces.sort(key=lambda p: order(p[0][0]))
    xy, off, length = lengths(pieces); high = heights(core, attached, refs_, where, pieces, length)
    dual = g.divided(pieces, where) if any(p[1][1] for p in pieces) else np.zeros(len(pieces), bool)
    lines = shapely.linestrings(xy, indices=np.repeat(np.arange(len(pieces)), np.diff(off))); lines = shapely.simplify(lines, TOL, preserve_topology=False)
    sxy, own = shapely.get_coordinates(lines, return_index=True); soff = np.r_[0, np.cumsum(np.bincount(own, minlength=len(pieces)))]; sxy = np.round(sxy * 1e5).astype(int).tolist()

    tiles, place, tile = defaultdict(lambda: SimpleTile()), [], []
    for i, (refs, (c, one, fl, lanes, name, _s, limits), *_w) in enumerate(pieces):
        a, b = refs[0], refs[-1]; key = tile_of(*at[a], Z_GRAPH); t = tiles[key]
        inner, last = [], at[a]
        for q in sxy[soff[i] + 1:soff[i + 1] - 1]:
            q = tuple(q)
            if q != last: inner.append(q); last = q
        if inner and inner[-1] == at[b]: inner.pop()
        k = len(t.edges); tile.append(key); place.append(k)
        t.edges.append((t.node(a, core, attached, at), t.node(b, core, attached, at), max(1, round(length[i])), c | one << 3 | min(lanes, 8) << 4, fl | (g.F_DUAL if dual[i] else 0),
                        t.names.setdefault(name, len(t.names)), round(high[b] - high[a]), inner))
        for kind, v in limits: t.limits.append((k, kind, v))

    # forbidden turns with at least one small street; those between two main roads are in roads-core.bin
    ends, core_ends = defaultdict(list), defaultdict(list)
    for i, p in enumerate(pieces):
        if p[0][0] in turn: ends[p[0][0]].append((i, p[2]))
        if p[0][-1] in turn: ends[p[0][-1]].append((i, p[3]))
    for i, p in enumerate(core.pieces):
        if p[0][0] in turn: core_ends[p[0][0]].append((i, p[2]))
        if p[0][-1] in turn: core_ends[p[0][-1]].append((i, p[3]))
    written, two_tiles = set(), 0
    for kind, f, via, to in core.restrict:
        if via not in ends: continue
        arms = [(0, i, w) for i, w in ends[via]] + [(1, i, w) for i, w in core_ends[via]]
        A, Z = [x[:2] for x in arms if x[2] == f], [x[:2] for x in arms if x[2] == to]
        if len(A) != 1 or len(Z) != 1: continue
        if kind.startswith("no_"): pairs = [(A[0], Z[0])]
        elif kind.startswith("only_"): pairs = [(A[0], x[:2]) for x in arms if x[:2] not in (A[0], Z[0])]
        else: continue
        for x, z in pairs:
            home = {tile[i] for c, i in (x, z) if not c}
            if not home: continue
            if len(home) > 1: two_tiles += 1; continue
            key = home.pop(); t = tiles[key]; row = tuple(v for c, i in (x, z) for v in (2 * i + 1 if c else 2 * place[i],))
            row = (row[0], t.ids[via], row[1])
            if (key, row) not in written: written.add((key, row)); t.bans.append(row)
    out = {k: encode(*tidy(t.nodes, t.edges, t.bans, t.limits), [list(n) for n in t.names]) for k, t in tiles.items()}
    names = {5: "unclassified", 6: "residential", 7: "service"}; names.update(enumerate(g.CLASSES))
    info = {"km": {names[c]: v for c, v in km["kept"].items()}, "km before": {names[c]: v for c, v in km["all"].items()}, "edges": len(pieces), "nodes": len(refs_),
            "on core nodes": sum(r in core.nid for r in refs_), "on core edges": sum(r in attached and r not in core.nid for r in refs_), "points": int(sum(len(e[7]) for t in tiles.values() for e in t.edges)),
            "bans": len(written), "bans lost between two tiles": two_tiles, "limits": sum(len(t.limits) for t in tiles.values()), "named edges": sum(any(p[1][4]) for p in pieces),
            "residential share on the core": round(km["kept"].get(6, 0) / max(1, km["all"].get(6, 0)), 4)}
    return out, info, pieces


class SimpleTile:
    def __init__(self): self.nodes, self.ids, self.edges, self.bans, self.limits, self.names = [], {}, [], [], [], {("", "", ""): 0}
    def node(self, r, core, attached, at) -> int:
        if r not in self.ids:
            self.ids[r] = len(self.nodes); kind, no, part = 0, 0, 0
            if r in core.nid: kind, no = 1, core.nid[r]
            elif r in attached: kind, no, part = 2, attached[r][0], round(attached[r][1] * 100_000)
            self.nodes.append((*at[r], kind, no, part))
        return self.ids[r]


# ---------------------------------------------------------------- names and doors

RADIUS = {"neighbourhood": 1200, "quarter": 1500, "suburb": 2500, "hamlet": 1500, "village": 3000, "town": 5000, "city": 12000}   # metres round the point of a place
class Localities:
    """Name of the place a point belongs to: the area that holds it, else the point of a place that is nearest measured by its usual size. "Quarter, City" when it lies in a town."""
    def __init__(self, path: Path, names: Names):
        from scipy.spatial import cKDTree
        make = osmium.geom.WKBFactory(); self.areas = []; rows = defaultdict(list)
        for o in osmium.FileProcessor(str(path)).with_areas().with_filter(osmium.filter.KeyFilter("place")):
            k = o.tags.get("place"); n = g.name_of({x.k: x.v for x in o.tags}); label = n[1] or n[2]
            if k not in RADIUS or not label or not names.rules.name_ok(label): continue
            if o.is_node(): rows[k].append((o.lon, o.lat, label))
            elif o.is_area():
                try: s = shapely.from_wkb(make.create_multipolygon(o))
                except RuntimeError: continue
                self.areas.append((s, k, label)); m = s.representative_point(); rows[k].append((m.x, m.y, label))
        self.tree = shapely.STRtree([a[0] for a in self.areas]); self.k = np.array([math.cos(math.radians(16)), 1]) * 111_195
        self.near = {k: (cKDTree(np.array([r[:2] for r in v]) * self.k), [r[2] for r in v]) for k, v in rows.items()}
    def in_town(self, x: float, y: float) -> bool:
        return any(self.near[k][0].query(np.array([x, y]) * self.k)[0] <= RADIUS[k] for k in ("town", "city") if k in self.near)
    def of(self, x: float, y: float) -> str:
        best = {}
        for k, (tree, label) in self.near.items():
            d, i = tree.query(np.array([x, y]) * self.k)
            if d <= RADIUS[k]: best[k] = (d / RADIUS[k], label[i])
        for i in self.tree.query(shapely.points(x, y), predicate="within"): best[self.areas[i][1]] = (0, self.areas[i][2])
        small = min((v for k, v in best.items() if k not in ("town", "city")), default=None); big = min((v for k, v in best.items() if k in ("town", "city")), default=None)
        if small and big: return small[1] if small[1] == big[1] else f"{small[1]}, {big[1]}"
        return (small or big or (0, ""))[1]


def near_each_other(p: np.ndarray, dist: float = 1000) -> np.ndarray:
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    i, j = cKDTree(p).query_pairs(dist, output_type="ndarray").T
    return connected_components(coo_matrix((np.ones(len(i)), (i, j)), shape=(len(p),) * 2), directed=False)[1]


def named_streets(rows: list, places) -> list:
    """rows (name, x, y, metres): one entry a street and locality; pieces of one name within 1 km belong together."""
    total, by = defaultdict(float), defaultdict(list)
    for (_, en, te), x, y, m in rows: total[en, te] += m
    for (_, en, te), x, y, m in rows:
        if total[en, te] < 60_000 or places.in_town(x, y): by[en, te, places.of(x, y)].append((x, y, m))     # a road through half the state is an address only in towns
    out = []
    for (en, te, where), l in by.items():
        p = np.array(l); lab = near_each_other(p[:, :2] * places.k)
        for c in range(lab.max() + 1):
            q = p[lab == c]; mid = np.average(q[:, :2], axis=0, weights=q[:, 2]); x, y = q[np.hypot(*((q[:, :2] - mid) * places.k).T).argmin(), :2]   # a point on the street
            out.append((round(x * 1e5), round(y * 1e5), en, te, where))
    return out


def doors(path: Path, near, names: Names) -> list:
    out = set(); spots = {}
    for o in osmium.FileProcessor(str(path)).with_locations().with_filter(osmium.filter.KeyFilter("addr:housenumber")):
        k = o.type_str()
        if k == "r": continue
        t = without_contacts({x.k: x.v for x in o.tags}); no, street = g.text(t.get("addr:housenumber")), g.text(t.get("addr:street"))
        if not NUMBER.fullmatch(no) or re.search(r"[A-Za-z]{4}", no) or not re.search(r"[^\W\d_]{3}", street) or not STREET.search(street) or not names.ok(street) or not names.ok(no): continue
        if k == "n": x, y = o.lon, o.lat
        else:
            p = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
            if not p: continue
            x, y = np.mean(p[:-1] or p, axis=0)
        if shapely.contains_xy(near, x, y): out.add((round(x * 1e5), round(y * 1e5), no, street))
    return sorted(out)


# ---------------------------------------------------------------- landmarks and speed breakers

RAISED = {"bump", "hump", "table", "cushion", "mini_bumps", "rumble_strip", "yes"}
WORSHIP = {"hindu": "temple", "muslim": "mosque", "christian": "church"}
MARKS_MAX = 1_500_000
DOCTOR = re.compile(r"\b(?:dr|doctor)\b|డాక్టర్|డా\.", re.I)
BY_NAME = [("mosque", re.compile(r"\bma[sz]+[ij]+[dt]e?h?\b|\bmosque\b|\bdargah?\b|మసీదు|దర్గా", re.I)), ("church", re.compile(r"\bchurch\b|చర్చి", re.I)), ("temple", re.compile(r"\b(?:temple|mandir|\w*alayam|gudi|devasthanam)\b|ఆలయం|గుడి|దేవాలయం", re.I))]
MARKET = re.compile(r"\b(?:market|ba[jz]+a+r|ryth?u ?ba[jz]+a+r|santha)\b|మార్కెట్|బజార్|సంత", re.I)
BRAND = [("Indian Oil", r"indian ?oil|\bioc"), ("Bharat Petroleum", r"bharat|\bbp(?:cl)?\b"), ("HP", r"hindustan|\bhp(?:cl)?\b"), ("Reliance", r"reliance|jio"), ("Nayara", r"nayara"), ("Essar", r"essar"), ("Shell", r"\bshell\b")]
def mark_name(kind: str, t: dict) -> tuple[str, str, str]:
    """Kind and names. A pump carries its brand, not its owner; a market only a name that says market (else it is somebody's shop); a doctor's or a home's name is left empty."""
    en, te = g.name_of(t)[1:]
    if kind == "fuel":
        words = " ".join(t.get(k, "") for k in ("brand", "operator", "name")).lower(); return kind, next((b for b, w in BRAND if re.search(w, words)), ""), ""
    if kind == "worship": kind = next((k for k, w in BY_NAME if w.search(f"{en} {te}")), kind)
    if kind == "market" and (en or te) and (not MARKET.search(f"{en} {te}") or re.search(r"\bsuper\s?market|\bstore", en, re.I)): return "", "", ""
    if private(en) or private(te) or (kind == "hospital" and DOCTOR.search(f"{en} {te}")): en = te = ""
    return kind, en, te


def mark_kind(t: dict) -> str:
    a, h, r, m = t.get("amenity"), t.get("historic"), t.get("railway"), t.get("man_made")
    if a == "place_of_worship": return WORSHIP.get(t.get("religion", ""), "worship")
    if a in ("fuel", "school", "hospital", "cinema"): return a
    if a == "marketplace": return "market"
    if a == "bus_station" or t.get("highway") == "bus_stop": return "bus"
    if r == "station" and t.get("station") not in ("subway", "miniature"): return "rail"
    if r == "level_crossing": return "gate"
    if m == "water_tower": return "tank"
    if t.get("memorial") == "statue" or t.get("statue") or t.get("artwork_type") == "statue" or m == "statue" or t.get("tower:type") in ("clock", "clock_tower") or (a == "clock" and t.get("display") == "analog" and t.get("support") == "tower") or h == "statue": return "statue"
    return ""


def landmarks(path: Path, core, streets: list, where: dict, places, names: Names) -> tuple[dict, dict]:
    """Zoom 11: what one sees from the road, within 60 m of it. The kind is enough; a name is shown only if it is no person's."""
    k = places.k; roads = core.pieces + streets
    off = np.cumsum([0] + [len(p[0]) for p in roads]); xy = np.array([where[r] for p in roads for r in p[0]]) * k
    lines = shapely.linestrings(xy, indices=np.repeat(np.arange(len(roads)), np.diff(off))); tree = shapely.STRtree(lines)
    on_road = {r for p in roads for r in p[0]}; make = osmium.geom.WKBFactory(); rows, humps, water, kinds = [], set(), [], []
    for o in osmium.FileProcessor(str(path)).with_areas().with_filter(osmium.filter.EmptyTagFilter()):
        t = {x.k: x.v for x in o.tags}
        if o.is_node():
            if t.get("traffic_calming") in RAISED and o.id in on_road: humps.add((round(o.lon * 1e5), round(o.lat * 1e5)))
            x, y = o.lon, o.lat
        elif o.is_way() and t.get("waterway") in ("canal", "river") and t.get("tunnel", "no") == "no":
            p = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
            if len(p) > 1: water.append(shapely.linestrings(np.array(p) * k)); kinds.append((t["waterway"], g.name_of(t)[1:]))
            continue
        elif o.is_area() and mark_kind(t):
            try: m = shapely.from_wkb(make.create_multipolygon(o)).representative_point()
            except RuntimeError: continue
            x, y = m.x, m.y
        else: continue
        kind = mark_kind(t)
        if not kind: continue
        name = g.name_of(t)[1:]
        if not all(names.rules.name_ok(n) and names.rules.name_ok(n, k=kind) for n in name): continue
        if kind == "bus" and t.get("highway") == "bus_stop" and not (any(name) and places.in_town(x, y)): continue
        kind, *name = mark_name(kind, t)
        if kind: rows.append((x, y, kind, *name))
    if rows:
        near = np.unique(tree.query(shapely.points(np.array([r[:2] for r in rows]) * k), predicate="dwithin", distance=60)[0]); rows = [rows[i] for i in near]
    # bridges of roads over water: the middle of the bridge
    span = [i for i, p in enumerate(roads) if p[1][2] & g.F_BRIDGE and not any(a == g.TUNNEL for a, _ in p[1][6])]
    if span and water:
        i, j = shapely.STRtree(water).query([lines[i] for i in span], predicate="intersects"); seen = set()
        for a, b in sorted(zip(i.tolist(), j.tolist()), key=lambda q: (kinds[q[1]][0] != "river", not any(kinds[q[1]][1]))):     # a named river before a nameless canal
            if a in seen: continue
            seen.add(a); m = shapely.get_coordinates(shapely.line_interpolate_point(lines[span[a]], 0.5, normalized=True))[0] / k; kind, name = kinds[b]
            rows.append((*m, kind, *(name if all(names.ok(n) for n in name) else ("", ""))))
    # the same thing mapped twice, or a bridge for each direction: once within 60 m, the one with a name first
    from scipy.spatial import cKDTree
    rows = sorted(rows, key=lambda r: (r[2], not any(r[3:]), r[3:], r[:2])); by, out = defaultdict(list), []
    for r in rows: by[r[2]].append(r)
    for l in by.values():
        pairs = defaultdict(list)
        for a, b in cKDTree(np.array([r[:2] for r in l]) * k).query_pairs(60): pairs[max(a, b)].append(min(a, b))
        gone = set()
        for i, r in enumerate(l):
            if any(o not in gone and (not any(r[3:]) or l[o][3:] == r[3:]) for o in pairs[i]): gone.add(i)
            else: out.append((round(r[0] * 1e5), round(r[1] * 1e5), *r[2:]))
    less = [("school",), ("worship", "hospital", "market"), ("temple", "mosque", "church")]; dropped = []
    while True:
        tiles = defaultdict(lambda: {"l": [], "h": []})
        for r in sorted(out): tiles[tile_of(*r[:2], Z_MARKS)]["l"].append(r)
        for r in sorted(humps): tiles[tile_of(*r, Z_MARKS)]["h"].append(r)
        packed = {key: json.dumps(v, ensure_ascii=False, separators=(",", ":")).encode() for key, v in tiles.items()}
        if sum(len(gzip.compress(b)) for b in packed.values()) <= MARKS_MAX or not less: break
        weak = less.pop(0); dropped += weak; out = [r for r in out if r[2] not in weak or any(r[3:])]
    count = defaultdict(int)
    for r in out: count[r[2]] += 1; count["named"] += any(r[3:])
    return packed, {**dict(sorted(count.items())), "speed breakers": len(humps), "nameless ones dropped for size": dropped}


def pack(b: bytes) -> bytes:
    """gzip; with the package zopfli the same format, some percent smaller."""
    try:
        import zopfli.gzip
        return min(zopfli.gzip.compress(b, numiterations=5), gzip.compress(b, 9, mtime=0), key=len)
    except ImportError: return gzip.compress(b, 9, mtime=0)


def write(path: Path, graph_tiles: dict, marks: dict, search: dict, meta: dict, box: tuple) -> dict:
    from pmtiles.tile import Compression, TileType, zxy_to_tileid
    from pmtiles.writer import Writer
    packed = {zxy_to_tileid(z, *k): ((z, *k), pack(b)) for z, d in ((Z_SEARCH, search), (Z_MARKS, marks), (Z_GRAPH, graph_tiles)) for k, b in d.items()}
    with path.open("wb") as f:
        w = Writer(f)
        for i in sorted(packed): w.write_tile(i, packed[i][1])
        e = [round(v * 1e7) for v in box]
        w.finalize({"tile_type": TileType.UNKNOWN, "tile_compression": Compression.GZIP, "min_zoom": Z_SEARCH, "max_zoom": Z_GRAPH, "min_lon_e7": e[0], "min_lat_e7": e[1], "max_lon_e7": e[2], "max_lat_e7": e[3],
                    "center_zoom": Z_GRAPH, "center_lon_e7": 806_300_000, "center_lat_e7": 165_100_000}, meta)
    size = {k: len(b) for k, b in packed.values()}
    def of(b):
        (x0, y1), (x1, y0) = tile_of(round(b[0] * 1e5), round(b[1] * 1e5), Z_GRAPH), tile_of(round(b[2] * 1e5), round(b[3] * 1e5), Z_GRAPH)
        part = [n for (z, x, y), n in size.items() if z == Z_GRAPH and x0 <= x <= x1 and y0 <= y <= y1]; return {"tiles": len(part), "bytes": sum(part)}
    big = max(size, key=size.get)
    return {"bytes": path.stat().st_size, "graph tiles": len(graph_tiles), "graph bytes": sum(n for k, n in size.items() if k[0] == Z_GRAPH), "search bytes": sum(n for k, n in size.items() if k[0] == Z_SEARCH),
            "landmark bytes": sum(n for k, n in size.items() if k[0] == Z_MARKS), "biggest tile": {"tile": big, "bytes": size[big]}, "biggest search tile": max((n for k, n in size.items() if k[0] == Z_SEARCH), default=0), "towns": {k: of(b) for k, b in CITIES.items()}}


def main(src: Path, work: Path, out: Path, target: Path) -> None:
    core = g.main(src, work, out); names = Names()
    ways, where = read_streets(src / "roads.osm.pbf", core.near, names)
    print(len(ways), "small ways")
    lost = [(p, a[:4] + (names.clean(a[4]),) + a[5:], *w) for p, a, *w in core.lost if shapely.contains_xy(core.near, *core.where[p[len(p) // 2]])]
    print("main roads that hang on the core only over streets, or not at all:", len(lost))
    tiles, info, kept = build(core, ways + lost, where)
    places = Localities(src / "search.osm.pbf", names); rows = []
    ours = {r for p in core.pieces + kept for r in p[0]}
    for o in osmium.FileProcessor(str(src / "roads.osm.pbf"), osmium.osm.NODE | osmium.osm.WAY).with_locations().with_filter(osmium.filter.KeyFilter("highway")):
        if not o.is_way(): continue
        t = {x.k: x.v for x in o.tags}; hw = t.get("highway", "").removesuffix("_link")
        if hw not in SMALL and hw not in g.CLASSES: continue
        said = {names.clean(g.name_of(t))[1:]} | {names.clean(g.name_of({"name": n}))[1:] for k in ("alt_name", "old_name", "loc_name", "official_name") for n in t.get(k, "").split(";")}      # people say Eluru Road, the map says Karl Marx Road
        said = {n for n in said if any(n)}; mid = o.nodes[len(o.nodes) // 2]
        if not said or not all(n.location.valid() for n in o.nodes) or not shapely.contains_xy(core.near, mid.lon, mid.lat) or sum(n.ref in ours for n in o.nodes) * 2 < len(o.nodes): continue
        xy = np.array([(n.lon, n.lat) for n in o.nodes]); long = float(g.metres(xy[:-1, 0], xy[:-1, 1], xy[1:, 0], xy[1:, 1]).sum())
        rows += [(("", *n), mid.lon, mid.lat, long) for n in sorted(said)]
    s, d = named_streets(rows, places), doors(src / "search.osm.pbf", core.near, names); search = defaultdict(lambda: {"s": [], "d": []})
    for r in sorted(s, key=lambda r: r[2:]): search[tile_of(r[0], r[1], Z_SEARCH)]["s"].append(r)
    for r in d: search[tile_of(r[0], r[1], Z_SEARCH)]["d"].append(r)
    search = {k: json.dumps(v, ensure_ascii=False, separators=(",", ":")).encode() for k, v in search.items()}
    marks, count = landmarks(src / "marks.osm.pbf", core, kept, where, places, names)
    size = write(target, tiles, marks, search, {"name": "streets", "core": core.stamp, "osm": core.osm, "license": "ODbL", "attribution": "OpenStreetMap contributors (ODbL 1.0)"}, g.BOX)
    info = {"core": core.stamp, **info, "named streets": len(s), "doors": len(d), "landmarks": count, "different names": {"rules or home": names.dropped, "no street word": len(names.plain), "kept": len(names.kept)}, **size}
    print(json.dumps(info, indent=1)); target.with_suffix(".json").write_text(json.dumps(info, indent=1))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:5]))

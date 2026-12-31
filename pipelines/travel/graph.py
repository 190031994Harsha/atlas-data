"""Main-road graph for the route planner in the browser.

    python pipelines/travel/graph.py work/osm work out/travel

Reads  work/osm/roads.osm.pbf, adm.osm.pbf (already without anything on rules/no_label.yaml),
       work/dem/*.tif (Copernicus GLO-30), work/wc/*.tif (ESA WorldCover 2021)
Writes out/travel/roads-core.bin and roads-shape-NN.bin, all gzip.  Format: pipelines/travel/README.md
"""
from __future__ import annotations
import gzip, json, math, re, struct, sys
from collections import defaultdict
from types import SimpleNamespace
from pathlib import Path
import numpy as np
import osmium
import shapely
from shapely import wkb
from pipelines.common.no_label import NoLabel

CLASSES = ["motorway", "trunk", "primary", "secondary", "tertiary"]
FAR = {"motorway", "trunk", "primary"}                  # outside the state plus 30 km only these
BOX = (76.4, 12.3, 85.2, 19.7)
STEP = 100.0                                            # metres between two heights
F_DUAL, F_TOLL, F_ROUND, F_LINK, F_BRIDGE, F_UNPAVED, F_NOBIKE, F_NOFOOT = (1 << i for i in range(8))
SHAPE_FILES = 16


def metres(lon1, lat1, lon2, lat2):
    k = np.cos(np.radians((lat1 + lat2) / 2))
    return np.hypot((lon2 - lon1) * k, lat2 - lat1) * 111_195.0


def state_area(path: Path):
    make = osmium.geom.WKBFactory()
    for a in osmium.FileProcessor(str(path)).with_areas():
        if a.is_area() and a.tags.get("admin_level") == "4" and a.tags.get("ISO3166-2") == "IN-AP":
            g = wkb.loads(make.create_multipolygon(a), hex=True)
            return g
    raise SystemExit("no outline of the state")


class Dem:
    """Copernicus GLO-30, one tile at a time."""
    def __init__(self, folder: Path):
        self.folder, self.cache = folder, {}

    def tile(self, la, lo):
        if (la, lo) not in self.cache:
            import rasterio
            f = self.folder / f"Copernicus_DSM_COG_10_N{la:02d}_00_E{lo:03d}_00_DEM.tif"
            self.cache[la, lo] = rasterio.open(f).read(1).astype(np.float32) if f.exists() else None
        return self.cache[la, lo]

    def at(self, lon, lat):
        out = np.zeros(len(lon), np.float32)
        la, lo = np.floor(lat).astype(int), np.floor(lon).astype(int)
        for a, o in {*zip(la.tolist(), lo.tolist())}:
            t = self.tile(a, o); m = (la == a) & (lo == o)
            if t is None:
                continue
            h, w = t.shape
            y = np.clip((a + 1 - lat[m]) * h - 0.5, 0, h - 1.001); x = np.clip((lon[m] - o) * w - 0.5, 0, w - 1.001)
            i, j = y.astype(int), x.astype(int); fy, fx = y - i, x - j
            out[m] = (t[i, j] * (1 - fy) + t[i + 1, j] * fy) * (1 - fx) + (t[i, j + 1] * (1 - fy) + t[i + 1, j + 1] * fy) * fx
        return out


def built_up(folder: Path) -> tuple[np.ndarray, float, float]:
    """Share of built-up land in cells of 1/1200 degree (about 90 m), averaged over 3 x 3 cells."""
    cache = folder.parent / "built.npy"
    x0, y1 = 75.0, 21.0
    if not cache.exists():
        import rasterio
        from rasterio.windows import Window
        from scipy.ndimage import uniform_filter
        big = np.zeros((int((21 - 12) * 1200), int((87 - 75) * 1200)), np.float32)
        for f in sorted(folder.glob("*.tif")):
            la, lo = int(f.stem[1:3]), int(f.stem[4:7])
            with rasterio.open(f) as r:
                for row in range(0, 36000, 1500):
                    a = (r.read(1, window=Window(0, row, 36000, 1500)) == 50)
                    m = a.reshape(150, 10, 3600, 10).mean((1, 3), dtype=np.float32)
                    y, x = int((y1 - la - 3) * 1200) + row // 10, int((lo - x0) * 1200)
                    big[y:y + 150, x:x + 3600] = m
        np.save(cache, uniform_filter(big, 3))
    return np.load(cache, mmap_mode="r"), x0, y1


def text(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "").strip()[:60]


def ref_of(s: str | None) -> str:
    """NH16;AH45 stays readable: at most two numbers, one spelling."""
    parts = [re.sub(r"^(NH|SH|AH|NE|ME)[\s-]*(\w+)$", r"\1 \2", p.strip().upper()) for p in re.split(r"[;,/]", s or "") if p.strip()]
    return " / ".join(dict.fromkeys(p for p in parts if not p.startswith("AH") and len(p) < 12))[:24]


def lanes_of(t: dict) -> int:
    m = re.match(r"\d+", t.get("lanes", ""))
    return min(int(m.group()), 8) if m else 0


def oneway(t: dict) -> int:
    v = t.get("oneway")
    if v in ("yes", "true", "1"): return 1
    if v == "-1": return -1
    if v in ("no", "false", "0"): return 0
    return 1 if t.get("highway") == "motorway" or t.get("junction") in ("roundabout", "circular") else 0


CLOSED = {"no", "private", "customers", "permit", "agricultural", "forestry", "delivery", "military", "emergency", "residents", "destination"}
def closed(t: dict) -> bool:
    for k in ("motorcar", "motor_vehicle", "vehicle", "access"):       # the most special word wins
        if k in t:
            return t[k] in CLOSED
    return False


def kmh(s: str | None) -> int:
    """Speed limit as mapped: a plain number, or one with its unit. Words such as "signals" or "IN:urban" count as not mapped."""
    m = re.fullmatch(r"(\d{1,3})\s*(km/?h|kph|mph)?", (s or "").strip().lower())
    v = round(int(m.group(1)) * (1.609 if m.group(2) == "mph" else 1)) if m else 0
    return v if 5 <= v <= 130 else 0


def amount(s: str | None, low: float, high: float) -> int:
    """Height or width in centimetres, weight in 10 kg; 0 = not mapped or not readable. Other units than metres and tonnes are left out."""
    m = re.fullmatch(r"(\d{1,3}(?:\.\d+)?)\s*(?:m|t)?", (s or "").strip().lower())
    v = float(m.group(1)) if m else 0
    return round(v * 100) if low <= v <= high else 0


HEIGHT, WEIGHT, WIDTH, NOLORRY, NOBUS, TUNNEL = range(6)               # kinds in the column `limits`
NOT_THROUGH = {"no", "private", "destination", "delivery", "permit"}
def limits_of(t: dict) -> tuple:
    out = [(HEIGHT, amount(t.get("maxheight") or t.get("maxheight:physical"), 1.5, 9)), (WEIGHT, amount(t.get("maxweight"), 0.5, 100)),
           (WIDTH, amount(t.get("maxwidth") or t.get("maxwidth:physical"), 1, 10)), (NOLORRY, int(t.get("hgv") in NOT_THROUGH or t.get("goods") == "no")),
           (NOBUS, int(any(t.get(k) in NOT_THROUGH for k in ("bus", "psv", "tourist_bus", "coach")))), (TUNNEL, int(t.get("tunnel", "no") not in ("no", "culvert")))]
    return tuple(x for x in out if x[1])


def allowed(rules: NoLabel, n: str, k: str | None = None) -> bool:
    """The no-label rules, also for names in other capitals than the rule file writes them (some of its patterns look at capitals)."""
    if any(re.search(r.pattern, n, re.I) for q in rules.groups for r in q.regex): return False
    return all(rules.name_ok(x) and (k is None or rules.name_ok(x, k=k)) for x in {n, n.upper()})


def signs(s: str | None, rules: NoLabel) -> str:
    """`destination` of a road as on the sign: Latin names only, at most three. It is no name key of the no-label filter, so every part is checked here."""
    parts = [text(p) for p in re.split(r"[;|]", s or "")]
    parts = [p for p in dict.fromkeys(parts) if p and not re.search(r"[^\x00-\u024f]", p) and not re.search(r"\d{6}|@", p)]
    return " / ".join(parts[:3]) if all(rules.name_ok(p) for p in parts) and rules.name_ok(s) else ""


ARROWS = {"left", "slight_left", "sharp_left", "through", "right", "slight_right", "sharp_right", "reverse", "merge_to_left", "merge_to_right", "none", ""}
def arrows(s: str | None) -> str:
    lanes = [";".join(a for a in l.strip().split(";")) for l in (s or "").split("|")]
    ok = 1 < len(lanes) < 9 and all(a in ARROWS for l in lanes for a in l.split(";")) and any(l not in ("", "none") for l in lanes)
    return "|".join("" if l == "none" else l for l in lanes) if ok else ""


def divided(pieces, where) -> np.ndarray:
    """One-way pieces that have a one-way road in the opposite direction within 45 m beside them, at two of three places."""
    idx = [i for i, p in enumerate(pieces) if p[1][1] and not p[1][2] & (F_ROUND | F_LINK)]
    k = np.array([math.cos(math.radians(16)), 1]) * 111_195.0
    lines = [shapely.linestrings(np.array([where[r] for r in pieces[i][0]]) * k) for i in idx]
    tree = shapely.STRtree(lines); out = np.zeros(len(pieces), bool)
    def way(l, d):
        a, b = shapely.get_coordinates(shapely.line_interpolate_point(l, [max(0, d - 10), min(l.length, d + 10)])); return b - a
    for n, l in enumerate(lines):
        hit = 0
        for f in (0.25, 0.5, 0.75):
            pt = shapely.line_interpolate_point(l, f, normalized=True); u = way(l, l.length * f)
            for m in tree.query(pt, predicate="dwithin", distance=45):
                if m != n:
                    v = way(lines[m], shapely.line_locate_point(lines[m], pt))
                    if u @ v < -0.8 * np.hypot(*u) * np.hypot(*v): hit += 1; break
        out[idx[n]] = hit > 1
    return out


SMALL = {"unclassified", "residential", "living_street", "service", "road"}
def small_exit(t: dict) -> bool:
    """A small road that counts as an exit of a roundabout; it is not in the graph itself."""
    return t.get("highway") in SMALL and not closed(t) and t.get("service") not in ("driveway", "parking_aisle", "emergency_access")


def bends_of(xy: np.ndarray) -> tuple[int, int]:
    """Bends (60 degrees within 120 m) and hairpins (130 degrees) of a line, as countBends in the app does."""
    k = np.array([math.cos(math.radians(xy[0, 1])), 1]) * 111_195.0; l = shapely.linestrings(xy * k)
    if l.length < 60: return 0, 0
    p = shapely.get_coordinates(shapely.line_interpolate_point(l, np.arange(0, l.length, 20))); d = np.diff(p, axis=0)
    a = np.degrees(np.arctan2(d[:, 0], d[:, 1])); t = (np.diff(a) + 540) % 360 - 180
    bends = pins = i = 0
    while i < len(t):
        c = np.cumsum(t[i:i + 7]); j = int(np.abs(c).argmax()); best = c[j]
        if abs(best) < 60: i += 1; continue
        bends += 1; e = i + j; q = e + 1; more = best
        while q < len(t) and q < e + 5 and np.sign(t[q]) == np.sign(best) and abs(t[q]) > 6: more += t[q]; q += 1
        pins += abs(more) >= 130; i = q
    return bends, int(pins)


def simplify(xy: np.ndarray, tol: float) -> np.ndarray:
    return shapely.get_coordinates(shapely.simplify(shapely.linestrings(xy), tol, preserve_topology=False))


def varint(values) -> bytes:
    out = bytearray()
    for v in values:
        v = int(v); v = (v << 1) ^ (v >> 63)                             # zigzag
        while v > 127: out.append(v & 127 | 128); v >>= 7
        out.append(v)
    return bytes(out)


def hilbert(x, y, n=1 << 16):
    d = 0; s = n // 2
    while s:
        rx = 1 if x & s else 0; ry = 1 if y & s else 0
        d += s * s * ((3 * rx) ^ ry)
        if not ry:
            if rx: x, y = n - 1 - x, n - 1 - y
            x, y = y, x
        s //= 2
    return d


def flags_of(t: dict) -> int:
    hw = t.get("highway", "")
    return (F_TOLL if t.get("toll") == "yes" else 0) | (F_ROUND if t.get("junction") in ("roundabout", "circular") else 0) | (F_LINK if hw.endswith("_link") else 0) \
        | (F_BRIDGE if t.get("bridge", "no") != "no" or t.get("tunnel", "no") != "no" else 0) \
        | (F_UNPAVED if t.get("surface") in ("unpaved", "gravel", "dirt", "earth", "ground", "compacted", "sand", "mud", "fine_gravel") else 0) \
        | (F_NOBIKE if t.get("motorcycle") == "no" or hw.startswith("motorway") else 0) | (F_NOFOOT if t.get("foot") == "no" or hw.startswith("motorway") else 0)


def name_of(t: dict) -> tuple[str, str, str]:
    """Number, English, Telugu."""
    name = (ref_of(t.get("ref")), text(t.get("name:en") or t.get("name")), text(t.get("name:te")))
    if re.search(r"[\u0c00-\u0c7f]", name[1]): name = (name[0], "", name[2] or name[1])
    elif re.search(r"[^\x00-\u024f]", name[1]): name = (name[0], "", name[2])
    return name


def joined(pieces: list, must: set) -> list:
    """Pieces of the same kind that meet at a point where nothing else happens become one."""
    at = defaultdict(list)
    for i, p in enumerate(pieces): at[p[0][0]].append(i); at[p[0][-1]].append(i)
    alive = [True] * len(pieces)
    for r in [r for r, l in at.items() if len(l) == 2 and r not in must]:
        i, j = at[r]
        if i == j or not (alive[i] and alive[j]): continue
        p, q = pieces[i], pieces[j]
        # bridges may join: the flag then only marks the part, heights are bridged before
        if p[1] != q[1]: continue
        one = p[1][1]
        a, b = p[0], q[0]; wa, wb = (p[2], p[3]), (q[2], q[3])
        if a[-1] != r: a = a[::-1]; wa = wa[::-1]; fa = True
        else: fa = False
        if b[0] != r: b = b[::-1]; wb = wb[::-1]; fb = True
        else: fb = False
        if one:
            if fa and fb: a, b = b[::-1], a[::-1]; wa, wb = wb[::-1], wa[::-1]
            elif fa or fb: continue
        if a[0] == b[-1]: continue
        alive[j] = False; pieces[i] = (a + b[1:], p[1], wa[0], wb[1])
        for e in {a[0], b[-1]}: at[e] = [i if x == j else x for x in at[e]]
    return [p for p, l in zip(pieces, alive) if l]


def main(src: Path, work: Path, out: Path) -> SimpleNamespace:
    state = state_area(src / "adm.osm.pbf"); near = state.buffer(0.27)     # about 30 km
    shapely.prepare(near)
    where, blocked, gate = {}, set(), set()
    ways, restrict = [], []
    small = set()                                                           # points from which a small road can be entered
    rules, posts, lane_at, sign_at = NoLabel(), {}, {}, {}                  # posts: point -> (kind, value); the other two: directed (point, point) -> text
    stamp = osmium.io.Reader(str(src / "roads.osm.pbf")).header().get("osmosis_replication_timestamp") or ((src / "time.txt").read_text().strip() if (src / "time.txt").exists() else "")
    for o in osmium.FileProcessor(str(src / "roads.osm.pbf")).with_locations():
        k = o.type_str()
        if k == "n":
            t = o.tags
            b = t.get("barrier")
            if t.get("railway") == "level_crossing": posts[o.id] = (0, 0)
            elif b == "height_restrictor" or t.get("maxheight"):
                if v := amount(t.get("maxheight"), 1.5, 9): posts[o.id] = (1, v)
            elif t.get("maxwidth") and b:
                if v := amount(t.get("maxwidth"), 1, 10): posts[o.id] = (2, v)
            if b in ("bollard", "block", "jersey_barrier", "debris", "chain", "log") and t.get("motor_vehicle") != "yes" and t.get("access") != "yes": blocked.add(o.id)
            elif b in ("gate", "lift_gate", "swing_gate") and closed({x.k: x.v for x in t}): blocked.add(o.id)
        elif k == "w":
            t = {x.k: x.v for x in o.tags}; hw = t.get("highway", ""); c = hw.removesuffix("_link")
            if small_exit(t):
                d, refs = oneway(t), [n.ref for n in o.nodes]
                small.update(refs[:-1] if d > 0 else refs[1:] if d < 0 else refs); continue
            if c not in CLASSES or closed(t) or t.get("construction") in ("yes",) or t.get("impassable") == "yes" or t.get("area") == "yes": continue
            nodes = [(n.ref, n.lon, n.lat) for n in o.nodes if n.location.valid()]
            if len(nodes) < 2: continue
            if c not in FAR:
                m = nodes[len(nodes) // 2]
                if not shapely.contains_xy(near, m[1], m[2]): continue
            for r, x, y in nodes: where[r] = (x, y)
            d = oneway(t); refs = [r for r, _, _ in nodes]
            if d < 0: refs.reverse()
            fl, name = flags_of(t), name_of(t)
            if not all(allowed(rules, n) for n in name[1:]): name = (name[0], "", "")     # the road stays, such a name goes
            limits = limits_of(t)
            speed = kmh(t.get("maxspeed") or (t.get("maxspeed:forward") if d else None))
            ways.append((o.id, refs, CLASSES.index(c), abs(d), fl, lanes_of(t), name, speed, limits))
            for tag, make, into in (("turn:lanes", arrows, lane_at), ("destination", lambda v: signs(v, rules), sign_at)):
                go = make(t.get(tag + ":forward") or (t.get(tag) if d else None)); back = make(t.get(tag + ":backward")) if not d else ""
                for u, v in zip(refs, refs[1:]):
                    if go: into[u, v] = go
                    if back: into[v, u] = back
        else:
            t = o.tags
            kind = t.get("restriction") or t.get("restriction:motorcar") or ""
            m = {x.role: (x.type, x.ref) for x in o.members}
            if kind and m.get("via", ("w",))[0] == "n" and "from" in m and "to" in m and "motorcar" not in (t.get("except") or ""):
                restrict.append((kind, m["from"][1], m["via"][1], m["to"][1]))
    print(len(ways), "ways", len(where), "points")

    # an edge = one piece of road between two points where something can change
    use = defaultdict(int)
    for _, refs, *_ in ways:
        for i, r in enumerate(refs): use[r] += 2 if 0 < i < len(refs) - 1 else 1          # number of road arms at the point
    # a point is joined through when exactly two pieces of the same kind meet there
    ends = defaultdict(list)
    for wi, (_, refs, *_a) in enumerate(ways): ends[refs[0]].append((wi, 0)); ends[refs[-1]].append((wi, 1))
    must = {r for r, n in use.items() if n > 2} | {v for _, _, v, _ in restrict} | blocked
    pieces = []                                                             # (refs, cls, one, flags, lanes, name, way ids at both ends)
    for wid, refs, *a in ways:
        s = 0
        for i in range(1, len(refs)):
            if i == len(refs) - 1 or refs[i] in must or refs[i] in refs[s:i]:
                pieces.append((refs[s:i + 1], tuple(a), wid, wid)); s = i
    pieces = joined(pieces, must); shut = [p for p in pieces if {p[0][0], p[0][-1]} & blocked]; pieces = [p for p in pieces if not ({p[0][0], p[0][-1]} & blocked)]
    print(len(pieces), "pieces")

    # keep what can be reached from everywhere (largest strongly connected part)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    ids = {r: i for i, r in enumerate({x for p in pieces for x in (p[0][0], p[0][-1])})}
    a = np.array([ids[p[0][0]] for p in pieces]); b = np.array([ids[p[0][-1]] for p in pieces]); one = np.array([p[1][1] for p in pieces])
    row, col = np.r_[a, b[one == 0]], np.r_[b, a[one == 0]]
    _, lab = connected_components(coo_matrix((np.ones(len(row)), (row, col)), shape=(len(ids),) * 2), directed=True, connection="strong")
    main_ = np.bincount(lab).argmax(); keep = (lab[a] == main_) & (lab[b] == main_)
    print("kept", int(keep.sum()), "of", len(pieces)); lost = shut + [p for p, k in zip(pieces, keep) if not k]; pieces = [p for p, k in zip(pieces, keep) if k]

    # order along a space-filling curve, so that one file of shapes covers one region
    def key(p):
        x, y = where[p[0][len(p[0]) // 2]]
        return hilbert(int((x - BOX[0]) / (BOX[2] - BOX[0]) * 65000) & 65535, int((y - BOX[1]) / (BOX[3] - BOX[1]) * 65000) & 65535)
    pieces.sort(key=key)
    dual = divided(pieces, where)

    dem = Dem(work / "dem"); built, bx, by = built_up(work / "wc")
    E = len(pieces); info = []; spl, sph, own = [], [], []
    for i, (refs, at_, *_r) in enumerate(pieces):
        xy = np.array([where[r] for r in refs]); d = metres(xy[:-1, 0], xy[:-1, 1], xy[1:, 0], xy[1:, 1]); L = float(d.sum())
        n = max(1, round(L / STEP)); c = np.r_[0, np.cumsum(d)]; s = np.linspace(0, L, n * 4 + 1)   # every 25 m for smoothing
        spl.append(np.interp(s, c, xy[:, 0])); sph.append(np.interp(s, c, xy[:, 1])); own.append(len(s)); info.append((xy, L, n))
    lon, lat = np.concatenate(spl), np.concatenate(sph); H = dem.at(lon, lat); dem.cache.clear()
    iy, ix = ((by - lat) * 1200).astype(int), ((lon - bx) * 1200).astype(int); B = np.asarray(built)[np.clip(iy, 0, built.shape[0] - 1), np.clip(ix, 0, built.shape[1] - 1)]
    off = np.r_[0, np.cumsum(own)]
    from scipy.ndimage import gaussian_filter1d, percentile_filter
    smooth, urban = [], []
    for i in range(E):
        h = H[off[i]:off[i + 1]].astype(float); _, L, n = info[i]
        if pieces[i][1][2] & F_BRIDGE: h = np.linspace(h[0], h[-1], len(h))
        else:
            # surface model: trees and houses stick out, so take a low middle value over 200 m, then a soft curve
            h = percentile_filter(h, 40, size=9, mode="nearest"); h = gaussian_filter1d(h, 5, mode="nearest")
        smooth.append(h); urban.append(float(B[off[i]:off[i + 1]].mean()))
    nid = {}
    for p in pieces:
        for r in (p[0][0], p[0][-1]): nid.setdefault(r, len(nid))
    nh = defaultdict(list)
    for p, h in zip(pieces, smooth): nh[p[0][0]].append(h[0]); nh[p[0][-1]].append(h[-1])
    nh = {r: float(np.mean(v)) for r, v in nh.items()}

    names, core, shapes, km = {}, defaultdict(list), [], defaultdict(float)
    turns, towards, last, found = {}, {}, defaultdict(int), defaultdict(int)
    def sparse(k, number, *v):
        core[k] += [number - last[k], *v]; last[k] = number; found[k] += 1
    prev = (0, 0); xy_nodes = np.array([where[r] for r in nid])
    q = np.round(xy_nodes * 1e5).astype(int)
    points = 0
    for i, (p, h) in enumerate(zip(pieces, smooth)):
        refs, (cls, one, fl, lanes, name, speed, limits), *_ = p; fl |= F_DUAL if dual[i] else 0; xy, L, n = info[i]
        a_, b_ = nh[refs[0]], nh[refs[-1]]
        h = (h + np.linspace(a_ - h[0], b_ - h[-1], len(h)))[::4] if n > 1 else np.array([a_, b_])
        g = np.round(h * 5).astype(int); dg = np.diff(g) / 5
        for k, v in (("a", nid[refs[0]]), ("b", nid[refs[-1]]), ("len", round(L)), ("cls", cls | one << 3 | min(lanes, 8) << 4), ("flags", fl), ("urban", round(urban[i] * 100)),
                     ("up", round(dg[dg > 0].sum())), ("down", round(-dg[dg < 0].sum())), ("name", names.setdefault(name, len(names)))): core[k].append(v)
        core["speed"].append(speed)
        for kind, v in limits: sparse("limits", i, kind, v); found["limit", kind] += 1
        curl = bends_of(xy)
        if sum(curl) and not fl & F_ROUND: sparse("bends", i, *curl)
        along = np.r_[0, np.cumsum(metres(xy[:-1, 0], xy[:-1, 1], xy[1:, 0], xy[1:, 1]))]
        for n_, r in enumerate(refs):                                       # position in thousandths from a to b
            if r in posts: sparse("posts", i, round(along[n_] / max(L, 0.1) * 1000), *posts[r]); found["post", posts[r][0]] += 1
            if fl & F_ROUND and r in small and 0 < n_ < len(refs) - 1: sparse("posts", i, round(along[n_] / max(L, 0.1) * 1000), 3, 0); found["post", 3] += 1
        for way, (enter, leave) in enumerate((((refs[0], refs[1]), (refs[-2], refs[-1])), ((refs[-1], refs[-2]), (refs[1], refs[0])))):
            if way and one: continue
            if leave in lane_at: sparse("turns", i * 2 + way, turns.setdefault(lane_at[leave], len(turns)))
            if enter in sign_at: sparse("signs", i * 2 + way, towards.setdefault(sign_at[enter], len(towards)))
        s = simplify(xy, 0.00005); points += len(s)
        c = np.round(s * 1e5).astype(int); c[0], c[-1] = q[nid[refs[0]]], q[nid[refs[-1]]]
        dd = np.diff(c, axis=0)
        shapes.append(varint([len(c)]) + varint(dd[:-1].ravel()) + varint([g[0]]) + varint(np.diff(g)))
        km[CLASSES[cls]] += L / 1000
    # forbidden turns: (edge, node, edge)
    byway = defaultdict(list)
    for i, p in enumerate(pieces):
        byway[p[2], p[0][0]].append(i); byway[p[3], p[0][-1]].append(i)
    ban = []
    for kind, f, via, to in restrict:
        if via not in nid: continue
        A, Z = byway.get((f, via), []), byway.get((to, via), [])
        if len(A) != 1 or len(Z) != 1: continue
        if kind.startswith("no_"): ban.append((A[0], nid[via], Z[0]))
        elif kind.startswith("only_"):
            ban += [(A[0], nid[via], e) for e in {x for (w, n_), l in byway.items() if n_ == via for x in l} if e not in (Z[0], A[0])]
    core["ban"] = [x for t in ban for x in t]
    dq = np.diff(np.vstack([[0, 0], q]), axis=0)
    files = [int(round(E * k / SHAPE_FILES)) for k in range(SHAPE_FILES + 1)]
    cols = [("nodes", varint(dq.ravel()))]
    for k in ("a", "b"): cols.append((k, varint(np.diff(np.r_[0, core[k]]))))
    for k in ("len", "name", "up", "down", "ban"): cols.append((k, varint(core[k])))
    for k in ("limits", "posts", "turns", "signs", "bends"): cols.append((k, varint(core[k])))
    for k in ("cls", "flags", "urban", "speed"): cols.append((k, bytes(core[k])))
    head = {"v": 1, "osm": stamp, "nodes": len(nid), "edges": E, "bans": len(ban), "files": files, "step": STEP, "classes": CLASSES,
            "km": {k: round(v) for k, v in km.items()}, "names": [list(n) for n in names], "turns": list(turns), "signs": list(towards), "cols": [[k, len(b)] for k, b in cols]}
    hb = json.dumps(head, ensure_ascii=False, separators=(",", ":")).encode()
    out.mkdir(parents=True, exist_ok=True)
    z = lambda b: gzip.compress(b, 9, mtime=0)
    (out / "roads-core.bin").write_bytes(z(struct.pack("<I", len(hb)) + hb + b"".join(b for _, b in cols)))
    total = (out / "roads-core.bin").stat().st_size
    for k in range(SHAPE_FILES):
        part = shapes[files[k]:files[k + 1]]
        body = varint([len(x) for x in part]) + b"".join(part)
        f = out / f"roads-shape-{k:02d}.bin"; f.write_bytes(z(body)); total += f.stat().st_size
    print({"dual km": round(sum(info[i][1] for i in range(E) if dual[i]) / 1000), "speed km": round(sum(info[i][1] for i in range(E) if core["speed"][i]) / 1000),
           **{str(k): v for k, v in sorted(found.items(), key=str)}, "columns": {k: len(z(b)) for k, b in cols}})
    print({"nodes": len(nid), "edges": E, "bans": len(ban), "points": points, "names": len(names), "km": head["km"], "core": (out / "roads-core.bin").stat().st_size, "all bytes": total})
    # what the small streets (streets.py) need to know of the graph; `lost`: main roads that hang on it only over small streets, or not at all
    return SimpleNamespace(pieces=pieces, lost=lost, where=where, nid=nid, q=q, nh=nh, smooth=smooth, restrict=restrict, blocked=blocked, near=near, dem=dem, stamp=f"{E}-{len(nid)}-{stamp}", osm=stamp)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:4]))

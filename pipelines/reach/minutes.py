"""Minutes from every village, mandal seat and town to the nearest hospital, college, station ... over all roads.

    PYTHONPATH=.:pipelines/travel python pipelines/reach/minutes.py work/reach/graph.npz work/reach/raw.npz

Reads places.json of places.py. One search from all places of a kind at once, against the direction of travel, gives the time to the nearest one everywhere.
The way: straight line from the settlement to the road (x 1.3, at lane_to_road km/h), the roads, and the same at the goal.
"""
from __future__ import annotations
import json, re, sys, time
from difflib import SequenceMatcher
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import osmium
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
from pipelines.base.fold import fold
from pipelines.reach.graph import SPEED, arcs

ROOT = Path(__file__).resolve().parents[2]
K = np.array([111.195 * np.cos(np.radians(16.0)), 111.195]) * 1000     # metres per degree
FAR = 3000                                                             # no road within 3 km: no figure
APPROACH = 1.3 / SPEED["lane_to_road"] * 3.6                           # seconds for one metre of straight line


def part_of(cost, part):
    """Seconds for a part of a piece; standing at its end costs nothing, also where the road is one-way (infinite)."""
    return np.where(part <= 0, 0.0, np.multiply(cost, part, out=np.zeros(len(part)), where=part > 0))


class Roads:
    def __init__(self, file):
        g = {k: v for k, v in np.load(file).items()}
        self.g, a = g, arcs(g)
        self.N = len(g["xy"]); self.fwd, self.back = a["fwd"], a["back"]
        good = g["good"][g["a"][g["probe_piece"]]] & g["good"][g["b"][g["probe_piece"]]]
        self.p_xy, self.p_piece, self.p_part = g["probe"][good], g["probe_piece"][good], g["probe_part"][good]
        self.tree = cKDTree(self.p_xy * K)
        self.apart = cKDTree(g["probe"][~good] * K)                      # roads that lead nowhere: islands, or a gap in the map
        # quickest arc between two points; reversed: from the goal outwards
        o = np.lexsort((a["sec"], a["frm"], a["to"])); f, t = a["frm"][o], a["to"][o]
        first = np.r_[True, (f[1:] != f[:-1]) | (t[1:] != t[:-1])]
        self.r_from, self.r_to, self.r_sec, self.r_len = t[first], f[first], a["sec"][o][first], a["len"][o][first]
        self.r_ford = g["ford"][a["piece"][o][first]]
        self.key = self.r_from.astype(np.int64) * (self.N + 200_000) + self.r_to     # sorted, because of lexsort

    def snap(self, xy):
        at = np.asarray(xy, float).reshape(-1, 2) * K
        d, i = self.tree.query(at); own, _ = self.apart.query(at)
        # Its own road is not joined to the others and those are far: an island with a boat. The straight line would swim.
        d = np.where((own < 500) & (d > own + 500), np.inf, d)
        return d, self.p_piece[i], self.p_part[i]

    def goals(self, xy):
        """Arcs from one new point per goal (N, N+1, ...) to both ends of its road."""
        d, e, f = self.snap(xy); ok = d <= FAR; g = self.g; n = self.N + np.arange(len(d))
        frm, to, sec, length = [], [], [], []
        for end, cost, part in ((g["a"][e], part_of(self.fwd[e], f), f), (g["b"][e], part_of(self.back[e], 1 - f), 1 - f)):
            m = ok & np.isfinite(cost)
            frm.append(n[m]); to.append(end[m]); sec.append(cost[m] + d[m] * APPROACH + 1); length.append(part[m] * g["len"][e[m]] + d[m] * 1.3 + 1)
        return (d, e, f, ok), [np.concatenate(x) for x in (frm, to, sec, length)]

    def spread(self, xy, limit=np.inf):
        """For every point of the graph: seconds, metres, number of the goal, ford on the way."""
        return self.search(self.ready(xy), None, limit)

    def ready(self, xy):
        snaps, (gf, gt, gs, gl) = self.goals(xy); size = self.N + len(xy)
        frm, to = np.r_[self.r_from, gf], np.r_[self.r_to, gt]
        m = csr_matrix((np.r_[self.r_sec, gs], (frm, to)), shape=(size, size))
        return snaps, m, {(a, b): l for a, b, l in zip(gf.tolist(), gt.tolist(), gl.tolist())}

    def search(self, prepared, one=None, limit=np.inf):
        """From all goals at once, or only from goal number `one`. Goals have no arcs towards them, so they do not disturb each other."""
        snaps, m, lookup = prepared; size = m.shape[0]
        dist, pred, src = dijkstra(m, indices=self.N + (np.flatnonzero(snaps[3]) if one is None else np.array([one])), min_only=True, return_predecessors=True, limit=limit)
        has = pred >= 0; w = np.zeros(size); ford = np.zeros(size, bool); idx = np.flatnonzero(has)
        near = pred[idx] >= self.N
        k = pred[idx[~near]].astype(np.int64) * (self.N + 200_000) + idx[~near]; at = np.searchsorted(self.key, k)
        assert (self.key[at] == k).all()
        w[idx[~near]] = self.r_len[at]; ford[idx[~near]] = self.r_ford[at]
        for q in idx[near]: w[q] = lookup[pred[q], q]
        p = np.where(has, pred, np.arange(size))
        for _ in range(16):                                              # add up along the way by doubling
            w = w + np.where(p != np.arange(size), w[p], 0); ford |= ford[p]; p = p[p]
        return snaps, dist, w, np.where(np.isfinite(dist), src - self.N, -1), ford

    def ask(self, start, result, goal_xy, only=None):
        """Seconds, metres, goal and ford for start points (d, piece, part of snap())."""
        (gd, ge, gf, gok), dist, met, src, ford = result; d, e, f = start; g = self.g
        a, b = g["a"][e], g["b"][e]
        ta, tb = dist[a] + part_of(self.back[e], f), dist[b] + part_of(self.fwd[e], 1 - f)
        first = ta <= tb; end = np.where(first, a, b)
        d = np.where(np.isfinite(d), d, 1e9); sec = np.where(first, ta, tb) + d * APPROACH
        length = met[end] + np.where(first, f, 1 - f) * g["len"][e] + d * 1.3; goal = src[end].copy(); wet = ford[end] | g["ford"][e]
        # both on the same piece of road: no way round over its ends
        by = defaultdict(list)
        for i in np.flatnonzero(gok): by[int(ge[i])].append(i)
        for i in range(len(e)):
            for j in by.get(int(e[i]), ()):
                if gf[j] == f[i]: move = 0.0
                else: move = self.fwd[e[i]] * (gf[j] - f[i]) if gf[j] > f[i] else self.back[e[i]] * (f[i] - gf[j])
                t = move + (gd[j] + d[i]) * APPROACH + 1
                if t < sec[i]: sec[i], length[i], goal[i], wet[i] = t, abs(gf[j] - f[i]) * g["len"][e[i]] + (gd[j] + d[i]) * 1.3, j, g["ford"][e[i]]
        bad = ~np.isfinite(sec) | (d > FAR)
        sec[bad] = length[bad] = np.nan; goal[bad] = -1
        return sec, length, goal, wet & ~bad


def alike(a, b):
    """Chintapalli and Chintapalle, Kaikaluru and Kaikalur: the same first letter and nearly the same sound."""
    a, b = a.replace(" ", ""), b.replace(" ", "")
    return SequenceMatcher(None, a, b).ratio() if a and b and a[0] == b[0] else 0


def units(settlements):
    """Start points: villages with a known position, seats of mandals, towns."""
    U = lambda n: json.loads((ROOT / "out/units" / n).read_text("utf-8"))["units"]
    mandals, towns = U("mandals.json"), U("towns.json"); district = {m["id"]: m["parent"] for m in mandals}
    rows, inside = [], defaultdict(list)
    for f in sorted((ROOT / "out/units/villages").glob("*.json")):
        for v in json.loads(f.read_text("utf-8"))["units"]:
            inside[v["parent"]].append(v)
            rows.append({"id": v["id"], "name": v["name"], "at": v["centre"], "m": v["parent"], "d": district[v["parent"]], "known": not v.get("approximate")})
    seat, how = {}, defaultdict(int)
    for m in mandals:
        base = fold(m["name"]["en"].replace("Urban", "").replace("Rural", "").replace("North", "").replace("South", "").replace("East", "").replace("West", "").replace("Central", ""))
        town = [t for t in towns if t.get("mandal") == m["id"] and fold(t["name"]["en"]) == base] or [t for t in towns if t["parent"] == m["parent"] and fold(t["name"]["en"]) == base]
        same = [v for v in inside[m["id"]] if not v.get("approximate") and fold(v["name"]["en"].split("(")[0]) == base]
        own = [t for t in towns if t.get("mandal") == m["id"]]
        if not town and not same:
            close = sorted(((alike(base, fold(v["name"]["en"].split("(")[0])), v) for v in inside[m["id"]] if not v.get("approximate")), key=lambda q: -q[0])
            same = [v for r, v in close[:1] if r >= 0.88]
        if not town and not same:                                         # the settlement in OpenStreetMap inside the mandal
            w, so, e, no = m["bbox"]; cx, cy = m["centre"]
            hits = sorted((q for q in settlements if w <= q[0] <= e and so <= q[1] <= no and alike(base, fold(q[2])) >= 0.9), key=lambda q: (q[0] - cx) ** 2 + (q[1] - cy) ** 2)
            same = [{"centre": q[:2]} for q in hits[:1]]; how["of these from OpenStreetMap"] += bool(same)
        hit, why = (town[0], "town") if town else (same[0], "village of the same name") if same else (own[0], "only town") if len(own) == 1 else (None, "not known")
        how[why] += 1
        if hit: seat[m["id"]] = hit["centre"]
        rows.append({"id": m["id"], "name": m["name"], "at": hit["centre"] if hit else m["centre"], "m": m["id"], "d": m["parent"], "known": hit is not None})
    for t in towns: rows.append({"id": t["id"], "name": t["name"], "at": t["centre"], "m": t.get("mandal"), "d": t["parent"], "known": not t.get("approximate")})
    print("seats:", dict(how))
    return rows, seat, towns


def rim_towns(pbf):
    """Towns and cities of OpenStreetMap, used only outside the state."""
    out, villages = [], []
    newest = max(o.timestamp for o in osmium.FileProcessor(pbf, osmium.osm.WAY).with_filter(osmium.filter.KeyFilter("highway")))      # the cleaned file has no date of its own
    for o in osmium.FileProcessor(pbf, osmium.osm.NODE).with_filter(osmium.filter.TagFilter(("place", "town"), ("place", "city"), ("place", "village"))):
        n = o.tags.get("name:en") or o.tags.get("name") or ""
        if n.isascii() and n: (villages if o.tags["place"] == "village" else out).append([round(o.location.lon, 5), round(o.location.lat, 5), n, o.tags.get("name:te") or "", "osm", None])
    return out, out + villages, newest.date().isoformat()


R = READY = None
def one_seat(job):
    m, k, starts = job
    return m, R.ask(R.snap(starts), R.search(READY, k, 2 * 3600), None)


def main(graph, out):
    global R, READY
    t0 = time.time(); R = Roads(graph); print("roads", round(time.time() - t0), "s")
    rim, settlements, day = rim_towns(str(ROOT / "work/ap.osm.pbf"))
    rows, seat, towns = units(settlements); xy = np.array([r["at"] for r in rows]); start = R.snap(xy); print("own road not joined, others far:", int(np.isinf(start[0]).sum()))
    kinds = json.loads((ROOT / "work/reach/places.json").read_text("utf-8"))["kinds"]
    if "government_hospital" in kinds: kinds["care"] = kinds.pop("government_hospital")
    staff = re.compile(r"railway|\besi\b|\be\.s\.i|steel plant|\bjail|prison|\bpolice\b|\bport hosp|\bntpc|dispen", re.I)       # not open to everybody
    kinds["hospital"] = [q for q in kinds["hospital"] if not staff.search(q[2] or "")]
    kinds["college_degree"] = [q for q in kinds["college_degree"] if not re.search("research scholar", q[2] or "", re.I)]
    # a health centre of the directory beside the same one in "care": one position, the checked one
    big = kinds["care"]; name = lambda q: fold((q[2] or "").split(",")[-1])
    kinds["health_centre"] = [q for q in kinds["health_centre"] if not (q[4] == "src:health-directory" and any(abs(q[0] - c[0]) < .03 and abs(q[1] - c[1]) < .03 and name(q) == name(c) for c in big))]
    from shapely.geometry import shape; import shapely
    ap = shape(json.loads((ROOT / "out/units/ap.geojson").read_text("utf-8"))["features"][0]["geometry"]).buffer(0.01)
    kinds["town"] = [[*t["centre"], t["name"]["en"], t["name"].get("te", ""), t["id"], t["parent"]] for t in towns if not t.get("approximate")] \
        + [p for p in rim if not shapely.contains_xy(ap, p[0], p[1])]
    save, names = {}, {}
    for k, places in kinds.items():
        if not places: continue
        p = np.array([q[:2] for q in places]); res = R.ask(start, R.spread(p), p)
        for n, v in zip(("sec", "len", "goal", "ford"), res): save[f"{k}.{n}"] = v
        names[k] = places
        print(f"{k:20s} {len(places):6d} places, median {np.nanmedian(res[0]) / 60:5.1f} min, none {int(np.isnan(res[0]).sum())}", round(time.time() - t0), "s", flush=True)
    # highway: every point of a national highway is a goal
    h = np.flatnonzero(R.g["highway"]); size = R.N; m = csr_matrix((R.r_sec, (R.r_from, R.r_to)), shape=(size, size))
    dist, pred, _ = dijkstra(m, indices=h, min_only=True, return_predecessors=True)
    w = np.zeros(size); ford = np.zeros(size, bool); q = np.flatnonzero(pred >= 0); at = np.searchsorted(R.key, pred[q].astype(np.int64) * (R.N + 200_000) + q); w[q] = R.r_len[at]; ford[q] = R.r_ford[at]
    p = np.where(pred >= 0, pred, np.arange(size))
    for _ in range(16): w = w + np.where(p != np.arange(size), w[p], 0); ford |= ford[p]; p = p[p]
    none = (np.zeros(0),) * 3 + (np.zeros(0, bool),)
    for n, v in zip(("sec", "len", "goal", "ford"), R.ask(start, (none, dist, w, np.full(size, -1), ford), None)): save[f"highway.{n}"] = v
    print("highway", round(np.nanmedian(save["highway.sec"]) / 60, 1), "min", round(time.time() - t0), "s", flush=True)
    # own mandal seat, not the nearest one
    n = len(rows); save |= {"seat.sec": np.full(n, np.nan), "seat.len": np.full(n, np.nan), "seat.goal": np.full(n, -1), "seat.ford": np.zeros(n, bool)}
    of = defaultdict(list)
    for i, r in enumerate(rows):
        if r["id"][0] == "v" and r["m"] in seat: of[r["m"]].append(i)
    order = list(seat); READY = R.ready(np.array([seat[k] for k in order]))
    with Pool(3) as pool:
        for mid, res in pool.imap_unordered(one_seat, [(mid, order.index(mid), xy[i]) for mid, i in of.items() if READY[0][3][order.index(mid)]], chunksize=8):
            for k, v in zip(("sec", "len"), res): save[f"seat.{k}"][of[mid]] = v
            save["seat.ford"][of[mid]] = res[3]
    print("seat", round(np.nanmedian(save["seat.sec"]) / 60, 1), "min", round(time.time() - t0), "s")
    np.savez(out, away=np.where(np.isfinite(start[0]), start[0], 1e9), **save)
    Path(out).with_suffix(".json").write_text(json.dumps({"rows": rows, "seat": seat, "kinds": names, "stamp": day}, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:3])

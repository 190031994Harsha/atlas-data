"""Road graph with village lanes, for minutes from every village.

    PYTHONPATH=. python pipelines/reach/graph.py work/ap.osm.pbf work work/reach/graph.npz

Reads the cleaned OpenStreetMap extract, heights work/dem/*.tif (Copernicus GLO-30) and built-up land work/wc/*.tif (ESA WorldCover 2021), as the route planner does.
Speeds: speeds.json. Writes nodes, arcs (from, to, seconds, metres), the class of each arc and nodes on national highways.
"""
from __future__ import annotations
import json, re, sys, time
from pathlib import Path
import numpy as np
import osmium
from scipy.ndimage import uniform_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from pipelines.travel.graph import Dem, built_up, closed, lanes_of, metres, oneway

SPEED = json.loads((Path(__file__).parent / "speeds.json").read_text("utf-8"))
MAIN = list(SPEED["main"]); KINDS = MAIN + list(SPEED["small"])
UNPAVED = {"unpaved", "gravel", "dirt", "earth", "ground", "compacted", "sand", "mud", "fine_gravel", "rock", "stone", "grass"}
NO_SERVICE = {"parking_aisle", "drive-through", "emergency_access"}
STOP = {"bollard", "block", "jersey_barrier", "debris", "chain", "log"}


class SoftDem(Dem):
    """Averaged over about 200 m: on the surface model single trees and houses would become hills."""
    def tile(self, la, lo):
        new = (la, lo) not in self.cache
        t = super().tile(la, lo)
        if new and t is not None: self.cache[la, lo] = t = uniform_filter(t, 7)
        return t


def kph(kind, wide, urban, link, unpaved, grade):
    """The formula of speeds.ts, for arrays of one kind of road."""
    main = kind in SPEED["main"]
    row = SPEED["main"][kind] if main else SPEED["small"][kind] * 2
    a, b = np.where(wide, row[2], row[0]).astype(float), np.where(wide, row[3], row[1]).astype(float)
    t = np.clip((urban * 100 - 15) / 40, 0, 1)
    v = 1 / ((1 - t) / a + t / b)
    v = np.where(link, np.minimum(v, SPEED["link_top"]), v)
    v = np.where(unpaved, np.minimum(v, SPEED["unpaved_top"] if main else SPEED["unpaved_small_top"]), v)
    return v / (1 + np.maximum(0, grade - 0.012) * 14)


def main(pbf: str, work: Path, out: Path) -> None:
    t0 = time.time()
    ways, meta, blocked, fords, use = [], [], set(), set(), {}
    where: dict[int, tuple[float, float]] = {}
    for o in osmium.FileProcessor(pbf).with_locations().with_filter(osmium.filter.KeyFilter("highway", "barrier", "ford")):
        t = o.tags
        if o.type_str() == "n":
            b = t.get("barrier")
            if t.get("ford", "no") != "no" or t.get("highway") == "ford": fords.add(o.id)
            if b in STOP and t.get("motor_vehicle") != "yes" and t.get("access") != "yes": blocked.add(o.id)
            elif b in ("gate", "lift_gate", "swing_gate") and closed({x.k: x.v for x in t}): blocked.add(o.id)
            continue
        if o.type_str() != "w": continue
        hw = t.get("highway", ""); c = hw.removesuffix("_link")
        if c not in KINDS: continue
        t = {x.k: x.v for x in t}
        if closed(t) or t.get("construction") == "yes" or t.get("impassable") == "yes" or t.get("area") == "yes" or t.get("service") in NO_SERVICE: continue
        nodes = [(n.ref, n.lon, n.lat) for n in o.nodes if n.location.valid()]
        if len(nodes) < 2: continue
        d = oneway(t)
        if d < 0: nodes.reverse()
        for i, (r, x, y) in enumerate(nodes): where[r] = (x, y); use[r] = use.get(r, 0) + (1 if 0 < i < len(nodes) - 1 else 2)
        lanes, link, roundabout = lanes_of(t), hw != c, t.get("junction") in ("roundabout", "circular")
        ways.append([n[0] for n in nodes])
        meta.append((KINDS.index(c), abs(d), lanes, link or roundabout, t.get("surface") in UNPAVED, bool(re.search(r"\bNH", t.get("ref", ""))), t.get("bridge", "no") != "no",
                     t.get("ford", "no") != "no"))
    print(len(ways), "ways", round(time.time() - t0), "s")
    ids: dict[int, int] = {}
    A, B, L, W, F, probe_e, plon, plat = [], [], [], [], [], [], [], []
    for w, refs in enumerate(ways):
        xy = np.array([where[r] for r in refs]); d = metres(xy[:-1, 0], xy[:-1, 1], xy[1:, 0], xy[1:, 1]); s = 0
        for i in range(1, len(refs)):
            if i < len(refs) - 1 and use[refs[i]] < 2 and refs[i] not in blocked: continue
            if refs[s] != refs[i] and refs[s] not in blocked and refs[i] not in blocked:
                a, b = ids.setdefault(refs[s], len(ids)), ids.setdefault(refs[i], len(ids)); l = float(d[s:i].sum())
                e = len(A); A.append(a); B.append(b); L.append(max(l, 1.0)); W.append(w); F.append(any(q in fords for q in refs[s:i + 1]))
                n = max(1, round(l / 200)); c = np.r_[0, np.cumsum(d[s:i])]; at = np.linspace(0, l, n + 1)
                probe_e += [e] * (n + 1); plon.append(np.interp(at, c, xy[s:i + 1, 0])); plat.append(np.interp(at, c, xy[s:i + 1, 1]))
            s = i
    A, B, L, W = np.array(A), np.array(B), np.array(L), np.array(W)
    M = np.array([m for m in meta], dtype=int)[W]
    lon, lat, pe = np.concatenate(plon), np.concatenate(plat), np.array(probe_e)
    print(len(A), "pieces", len(ids), "points", len(lon), "probes", round(time.time() - t0), "s")
    H = SoftDem(work / "dem").at(lon, lat)
    built, bx, by = built_up(work / "wc")
    U = np.asarray(built)[np.clip(((by - lat) * 1200).astype(int), 0, built.shape[0] - 1), np.clip(((lon - bx) * 1200).astype(int), 0, built.shape[1] - 1)]
    urban = np.bincount(pe, U, len(A)) / np.bincount(pe, minlength=len(A))
    dh = np.diff(H); same = pe[1:] == pe[:-1]
    up = np.bincount(pe[1:][same], np.maximum(dh, 0)[same], len(A)); down = np.bincount(pe[1:][same], np.maximum(-dh, 0)[same], len(A))
    # everything that does not depend on the speeds, so that speeds.json can change without reading heights again
    kind, one, lanes, link, unpaved, nh, bridge = M[:, 0], M[:, 1] == 1, M[:, 2], M[:, 3] == 1, M[:, 4] == 1, M[:, 5] == 1, M[:, 6] == 1
    up[bridge] = down[bridge] = 0
    two = ~one
    frm, to = np.r_[A, B[two]], np.r_[B, A[two]]
    # only what can be reached from everywhere and back: an unconnected lane would make a hospital disappear
    _, lab = connected_components(coo_matrix((np.ones(len(frm)), (frm, to)), shape=(len(ids),) * 2), directed=True, connection="strong")
    main_ = np.bincount(lab).argmax(); good = lab == main_
    xy = np.array([where[r] for r in ids])
    print("joined", int(good.sum()), "of", len(good), "points")
    big = nh & (kind <= KINDS.index("secondary")); hw = np.zeros(len(ids), bool); hw[A[big]] = hw[B[big]] = True
    head = osmium.io.Reader(pbf).header()
    out.parent.mkdir(parents=True, exist_ok=True)
    way = np.bincount(W, L, len(ways))[W]      # pieces are short here (every lane cuts them), so the length of the whole way tells a divided road from a slip road
    share = np.concatenate([np.linspace(0, 1, n) for n in np.bincount(pe, minlength=len(A))])
    np.savez(out, way=way, probe=np.c_[lon, lat], probe_piece=pe, probe_part=share, xy=xy, good=good, a=A, b=B, len=L, kind=kind, one=one, lanes=lanes, link=link, unpaved=unpaved, up=up, down=down, urban=urban, ford=np.array(F) | (M[:, 7] == 1),
             highway=hw & good, stamp=np.array(head.get("osmosis_replication_timestamp") or head.get("timestamp") or ""))
    print("fords", int(np.sum(F)), "done", round(time.time() - t0), "s")


def arcs(g) -> dict:
    """From, to, seconds, metres and piece of every arc between joined points, with the speeds of speeds.json."""
    A, B, L, kind, one, lanes, link, unpaved, up, down, urban = (g[k] for k in ("a", "b", "len", "kind", "one", "lanes", "link", "unpaved", "up", "down", "urban"))
    way = g["way"]
    long = np.maximum(L, 60)
    sec = np.zeros((2, len(A)))
    for k, name in enumerate(KINDS):
        m = kind == k
        wide = np.zeros(m.sum(), bool) if name not in SPEED["main"] else (name == "motorway") | np.where(one[m], (lanes[m] >= 2) | ((name != "tertiary") & ~link[m] & (way[m] > 400)), lanes[m] >= 4)
        for j, (climb, drop) in enumerate(((up, down), (down, up))):
            v = kph(name, wide, urban[m], link[m], unpaved[m], np.maximum(climb[m] / long[m], 0.8 * drop[m] / long[m]))
            sec[j, m] = L[m] / v * 3.6
        print(f"{name:14s} {m.sum():8d} pieces {L[m].sum() / 1000:9.0f} km  mean {L[m].sum() / max(1, sec[0, m].sum()) * 3.6:5.1f} km/h")
    two = ~one
    frm, to = np.r_[A, B[two]], np.r_[B, A[two]]
    s, l, e = np.r_[sec[0], sec[1, two]], np.r_[L, L[two]], np.r_[np.arange(len(A)), np.flatnonzero(two)]
    keep = g["good"][frm] & g["good"][to]
    return {"fwd": sec[0], "back": np.where(one, np.inf, sec[1]), "frm": frm[keep], "to": to[keep], "sec": s[keep], "len": l[keep], "piece": e[keep]}


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))

"""Buildings of one source part that lie in the state (or a box), without the no-label areas, with type and public name.

python pipelines/buildings/part.py IN.parquet OSM.pbf OSM.pkl OUT.parquet [--box w,s,e,n]
"""
from __future__ import annotations
import argparse, pickle, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pyarrow as pa, pyarrow.parquet as pq, shapely

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
M_LAT = 110_640.0    # metres per degree at 16 degrees north
def m_lon(lat): return 111_320.0 * np.cos(np.radians(lat))

_state = _src = None


def _init(src, state_wkb):
    global _state, _src
    _src = pq.ParquetFile(src); _state = shapely.from_wkb(state_wkb); shapely.prepare(_state)


def _group(i: int):
    w, s, e, n = _state.bounds
    b = _src.read_row_group(i, columns=["bbox"]).column(0).combine_chunks()
    x = (b.field("xmin").to_numpy(zero_copy_only=False) + b.field("xmax").to_numpy(zero_copy_only=False)) / 2
    y = (b.field("ymin").to_numpy(zero_copy_only=False) + b.field("ymax").to_numpy(zero_copy_only=False)) / 2
    ok = (x >= w) & (x <= e) & (y >= s) & (y <= n)
    if not ok.any(): return None
    ok[ok] = shapely.contains_xy(_state, x[ok], y[ok])
    idx = np.flatnonzero(ok)
    if not len(idx): return None
    t = _src.read_row_group(i, columns=["height", "confidence", "geometry"]).take(pa.array(idx))
    col = t.column("geometry").combine_chunks()
    if isinstance(col, pa.ExtensionArray): col = col.storage
    return (x[idx], y[idx], t.column("height").to_numpy(), t.column("confidence").to_numpy(),
            np.array(col.to_pylist(), dtype=object))


INST = (6, 7, 8, 9, 11)


def join(geo, x, y, area, marks):
    """Type and name per building. Weak marks first, strong ones overwrite them."""
    typ, name = np.zeros(len(geo), np.uint8), np.full(len(geo), None, object)
    tree = shapely.STRtree(geo); cx = shapely.points(x, y)
    ctree = shapely.STRtree(cx)
    def rank(m):   # shop points < areas such as school grounds < plain use of the building < institution as a point < institution as the building
        _, is_area, own, k, _n = m
        if k in INST: return 4 if own else 3 if not is_area else 1
        return 2 if own else 1 if is_area else 0
    for g, is_area, own, k, n in sorted(marks, key=lambda m: (rank(m), -m[0].area)):
        if is_area:
            hit = ctree.query(g, predicate="contains")
            if k == 5 and not own: hit = hit[area[hit] >= 100]        # houses inside an industrial area stay houses
            if own and not len(hit):                                   # small outline, centre just outside
                hit = tree.query(g.representative_point(), predicate="intersects")
            if not len(hit): continue
            if own and k not in INST: hit = hit[~np.isin(typ[hit], INST)]   # 'house' does not undo 'school'
            if not len(hit): continue
            name[hit[typ[hit] != k]] = None                                 # a name goes with its type
            typ[hit] = k
            if n: name[hit[np.argmax(area[hit])]] = n
        else:
            hit = tree.query(g, predicate="intersects")
            if not len(hit):
                far = 20 if k in INST else 8
                hit = tree.query_nearest(g, max_distance=far / M_LAT)
            if not len(hit): continue
            i = hit[0]
            if typ[i] and k in (3, 4) and typ[i] not in (3, 4): continue   # a shop inside a hospital does not make it a shop
            if k not in INST and typ[i] in INST: continue
            if typ[i] != k: name[i] = None
            typ[i] = k
            if n: name[i] = n
    return typ, name


def known_heights(geo, x, y, heights):
    """Height from OpenStreetMap tags for buildings whose middle lies in such an outline, or that cover its middle. NaN = none."""
    out = np.full(len(geo), np.nan, "f4"); ct, gt = shapely.STRtree(shapely.points(x, y)), shapely.STRtree(geo)
    for g, h in heights:
        hit = ct.query(g, predicate="contains")
        if not len(hit): hit = gt.query(g.representative_point(), predicate="intersects")
        out[hit] = h
    return out


def main():
    a = argparse.ArgumentParser(); a.add_argument("src"); a.add_argument("pbf"); a.add_argument("osm"); a.add_argument("dst"); a.add_argument("--box")
    o = a.parse_args()
    osm = pickle.load(open(o.osm, "rb"))
    state = osm["state"]
    if o.box: state = shapely.box(*map(float, o.box.split(",")))
    assert state is not None, "no state outline"
    n = pq.ParquetFile(o.src).num_row_groups
    with ProcessPoolExecutor(4, initializer=_init, initargs=(o.src, shapely.to_wkb(state))) as ex:
        got = [r for r in ex.map(_group, range(n)) if r]
    if not got: raise SystemExit("nothing of this part lies inside")
    x, y, h, conf, wkb = (np.concatenate(c) for c in zip(*got))
    geo = shapely.from_wkb(wkb); bad = ~shapely.is_valid(geo); geo[bad] = shapely.make_valid(geo[bad])
    from pipelines.common.osm_filter import cut_areas
    keep = np.ones(len(geo), bool); areas = cut_areas(o.pbf)            # in memory only; never printed or written
    if len(areas): keep[np.unique(shapely.STRtree(geo).query(areas.polygons, predicate="intersects")[1])] = False
    x, y, h, conf, geo = x[keep], y[keep], h[keep], conf[keep], geo[keep]
    area = shapely.area(geo) * M_LAT * m_lon(y)
    frame = shapely.box(x.min() - .01, y.min() - .01, x.max() + .01, y.max() + .01)
    typ, name = join(geo, x, y, area, [m for m in osm["marks"] if m[0].intersects(frame)])
    known = known_heights(geo, x, y, [q for q in osm["heights"] if q[0].intersects(frame)])
    dist = np.full(len(geo), None, object); tree = shapely.STRtree(shapely.points(x, y))
    for dn, dg in osm["districts"]: dist[tree.query(dg, predicate="contains")] = dn
    pq.write_table(pa.table({"x": x, "y": y, "h": np.nan_to_num(h).astype("f4"), "ho": known, "conf": conf.astype("f4"), "area": area.astype("f4"),
                             "t": typ, "d": pa.array(dist.tolist(), pa.string()).dictionary_encode(), "n": pa.array(name.tolist(), pa.string()), "wkb": pa.array(shapely.to_wkb(geo), pa.binary())}),
                   o.dst, compression="zstd")
    print("buildings:", len(x), "| with type:", int((typ > 0).sum()), "| with name:", int(sum(v is not None for v in name)))


if __name__ == "__main__":
    main()

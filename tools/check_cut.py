"""Tests with a fresh OpenStreetMap extract whether anything visible is left INSIDE areas that may not be shown.

    python tools/check_cut.py EXTRACT.osm.pbf FOLDER_WITH_PMTILES [--out REPORT_FOLDER]          needs: osmium, shapely, numpy

The rule file says `cut`: such areas lose every name and every building. The builders use their own filter; this program finds the
areas again with its own reading of rules/no_label.yaml and looks into the finished tiles and the files of out/.
The areas stay in memory. Nothing about them is written: the report says only "left over" for a file and layer, without a count or a place.
Files of out/ carry the names of projects, and the log is public: so only their folder is said. To find the file, run this program on your own machine with `--local`.
"""
from __future__ import annotations
import argparse, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_common as cc
import check_facts as facts
import check_pmtiles as pm


def holds(cond: dict, tags: dict) -> bool:
    for k, want in cond.items():
        want = [str(w) for w in (want if isinstance(want, list) else [want])]
        have = tags.get(k)
        no = {w[1:] for w in want if w.startswith("!")}
        yes = {w for w in want if not w.startswith("!")}
        if have is None and yes or have in no:
            return False
        if yes and "*" not in yes and not yes & set(str(have).split(";")) or have == "no":
            return False
    return True


THROUGH = {"highway", "major_road", "medium_road", "motorway", "trunk", "primary", "secondary", "tertiary", "rail"}


def areas(extract: Path) -> tuple[list, list]:
    import osmium, shapely
    from shapely import wkb
    labels = cc.Labels(); cut = {g["id"]: g for g in labels.rules["groups"] if g["action"] == "cut"}
    make, found, how = osmium.geom.WKBFactory(), [], []
    for a in osmium.FileProcessor(str(extract)).with_areas():
        if not a.is_area():
            continue
        t = {x.k: x.v for x in a.tags}
        by_tag = any(holds(c, t) for g in cut.values() for c in g.get("osm_any", []))
        name = labels.hit(t.get("name", "")) or labels.hit(t.get("name:en", ""))
        by_name = name in cut and "place" not in t and "highway" not in t and t.get("boundary") != "administrative" and t.get("railway") != "station"
        if by_tag or by_name:
            try:
                found.append(shapely.make_valid(wkb.loads(make.create_multipolygon(a), hex=True))); how.append(by_tag)
            except RuntimeError:
                pass
    return found, how


NAMES = {"name", "en", "te", "n", "name:en", "name:te"}


def run(extract: Path, folder: Path, r: cc.Report, root: Path = cc.ROOT, local: bool = False) -> None:
    import shapely
    polys, how = areas(extract)
    r.note("areas found in the extract", "some" if polys else "none (is the extract complete?)")
    if not polys:
        r.add("soon", "extract", "no area found: the test says nothing")
        return
    tree = shapely.STRtree(polys)

    def inside(lon: float, lat: float) -> str | None:
        """How the area was recognised. By its tags is certain; by its name only is weaker (a school can carry such a name)."""
        hit = tree.query(shapely.Point(lon, lat), predicate="within")
        return None if not len(hit) else "marked by its tags" if any(how[i] for i in hit) else "recognised by its name only"

    seen = Counter()
    for f in sorted(folder.rglob("*.pmtiles")):
        a = pm.Archive(f)
        if a.type != 1 or f.name in {"people.pmtiles", "units.pmtiles"}:
            continue
        for tid, run_, n, at in a.index():
            z, x, y = pm.tile_xyz(tid)
            if z < a.maxzoom - 1 or not len(tree.query(shapely.box(*pm.tile_box(z, x, y)), predicate="intersects")):
                continue
            seen[f.name] += 1
            for l in pm.layers(a.tile(at, n)):
                if l.name in {"earth", "landcover", "water", "boundaries", "places"}:
                    continue
                for tags, kind, shape in l.features():
                    building = l.name in {"buildings", "b"}
                    named = any(tags.get(k) for k in tags if k in NAMES or k.startswith("name"))
                    if not (building or named) or not shape or not shape[0]:
                        continue
                    pts = shape[0]
                    # a through road keeps its line; its name must go, too, once it runs inside
                    px, py = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)) if kind == 3 else pts[len(pts) // 2]
                    if 0 <= px <= l.extent and 0 <= py <= l.extent and (why := inside(*pm.lonlat(z, x, y, px, py, l.extent))):
                        kinds = {str(tags.get(k, "")) for k in ("kind", "kind_detail", "k")}
                        what = "building" if building else "name of a through road or railway" if l.name in {"roads", "transit"} and kinds & THROUGH else "name of a railway station" if kinds & {"station", "train_station", "rail"} else "name"
                        # The rule file lets roads and stations keep their names; the stricter reading of `cut` does not. So: read by hand.
                        r.rows[("soon" if "railway" in what else "stop", f.name, f"layer {l.name}: {what} left over inside an area {why}")] = 1
        r.note(f"{f.name}", "looked into" if seen[f.name] else "no tile touches such an area")
    for p in sorted((root / "out").rglob("*.json")):
        for _, d in facts.walk(cc.read_json(p)):
            at = d.get("at") or d.get("centre")
            if isinstance(at, list) and len(at) == 2 and all(isinstance(v, (int, float)) for v in at) and str(d.get("id", ""))[:2] not in {"s:", "d:", "m:", "v:", "t:"} and inside(*at):
                r.rows[("stop", str(p.relative_to(root)) if local else f"{p.parent.relative_to(root)}/ (file not named)", "point inside a forbidden area")] = 1


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("extract", type=Path); a.add_argument("folder", type=Path); a.add_argument("--out"); a.add_argument("--local", action="store_true"); o = a.parse_args()
    rep = cc.Report("cut"); run(o.extract, o.folder, rep, local=o.local); sys.exit(rep.finish(o.out))

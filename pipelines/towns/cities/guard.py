"""Refuses points inside or at the edge of areas that may not be shown. The rule is `rules/no_label.yaml`, read as `tools/check_cut.py` reads it.

    from guard import Guard;  g = Guard();  g.refused(lon, lat) -> bool
The areas come from the raw map (Overture, themes base/land_use, base/infrastructure and buildings are not needed: only surfaces count) because our own extract is already cleaned of them.
They are kept only in the temporary folder of this machine, never in the repository. Callers print a total at most: no place, no name, no group.
"""
import json, os, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import check_common as cc  # noqa: E402
from check_cut import holds  # noqa: E402

BOX, EDGE, ROAD = (76.6, 12.5, 84.9, 19.3), 60, 30   # Andhra Pradesh; metres around an area that count as its edge, for a name and for the line of a public street
KEEP = Path(os.environ.get("GUARD_AREAS") or Path(tempfile.gettempdir()) / "atlas-guard.wkb.json")


def fetch() -> list[str]:
    import pyarrow.compute as pc, pyarrow.dataset as ds, shapely
    from pyarrow import fs
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2")
    release = sorted(f.base_name for f in s3.get_file_info(fs.FileSelector("overturemaps-us-west-2/release/")))[-1]
    labels = cc.Labels(); cut = {g["id"]: g for g in labels.rules["groups"] if g["action"] == "cut"}
    b, found = [pc.field("bbox", k) for k in ("xmin", "ymin", "xmax", "ymax")], []
    for kind in ("land_use", "infrastructure"):
        d = ds.dataset(f"overturemaps-us-west-2/release/{release}/theme=base/type={kind}/", filesystem=s3)
        t = d.to_table(columns=["geometry", "names", "source_tags", "subtype", "class"], filter=(b[0] < BOX[2]) & (b[2] > BOX[0]) & (b[1] < BOX[3]) & (b[3] > BOX[1]))
        for r in t.to_pylist():
            tags = dict(r["source_tags"] or [])
            names = [n for n in [(r["names"] or {}).get("primary"), *dict((r["names"] or {}).get("common") or []).values()] if n]
            if r["subtype"] == "military": tags.setdefault("landuse", "military")
            by_tag = any(holds(c, tags) for g in cut.values() for c in g.get("osm_any", []))
            by_name = any(labels.hit(n) in cut for n in names) and not {"place", "highway"} & set(tags)
            if not (by_tag or by_name): continue
            g = shapely.make_valid(shapely.from_wkb(r["geometry"]))
            found.append(shapely.to_wkb(g, hex=True))
    return found


class Guard:
    def __init__(self):
        import shapely
        if not KEEP.exists(): KEEP.write_text(json.dumps(fetch())); KEEP.chmod(0o600)
        self.s = shapely
        shapes = [shapely.from_wkb(x) for x in json.loads(KEEP.read_text())]
        if not shapes: raise SystemExit("guard: no area found; the test would say nothing")
        self.tree = shapely.STRtree(shapes); self.n = 0

    def refused(self, lon, lat, edge=None) -> bool:
        hit = len(self.tree.query(self.s.Point(lon, lat), predicate="dwithin", distance=(EDGE if edge is None else edge) / 111195)) > 0
        self.n += hit
        return hit


if __name__ == "__main__":
    Guard(); print("guard: areas are ready")

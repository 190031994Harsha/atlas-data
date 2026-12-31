"""Looks at the positions of the puzzle, beside the names.   python pipelines/play/cleared.py [RAW.osm.pbf] [--apply]

The areas of pipelines/common/osm_filter.py are made in memory and never written or printed. With a raw OpenStreetMap extract they are those of the other builders, without
one the shapes of Overture (open bucket) are taken. Part of the routine after every change of the pool, together with places.py and rounds.py. Run it on your own machine, not in a public
workflow. Needs: shapely, pyyaml; osmium for an extract, pyarrow without one."""
from __future__ import annotations
import json, os, re, sys
from pathlib import Path
import shapely
from shapely.geometry import Point

HERE, ROOT = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipelines.common.no_label import NoLabel  # noqa: E402
from pipelines.common.osm_filter import BUFFER_M, DEFAULT_BUFFER_M, Areas, cut_areas  # noqa: E402

BOX = (76.6, 12.4, 84.9, 19.3)
MARGIN_M = 250.0          # around the point and the middle of the picture
RELEASE = os.environ.get("OVERTURE", "2026-12-16.0")


def overture() -> Areas:
    import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs
    proxy, ca = os.environ.get("HTTPS_PROXY"), os.environ.get("SSL_CERT_FILE")
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2", **({"proxy_options": proxy} if proxy else {}), **({"tls_ca_file_path": ca} if ca else {}))
    rules, found, w, (s, e, n) = NoLabel(), [], BOX[0], BOX[1:]
    f = (pc.field("bbox", "xmin") < e) & (pc.field("bbox", "xmax") > w) & (pc.field("bbox", "ymin") < n) & (pc.field("bbox", "ymax") > s)
    for kind in ("land_use", "infrastructure", "land"):
        d = ds.dataset(f"overturemaps-us-west-2/release/{RELEASE}/theme=base/type={kind}/", filesystem=s3, format="parquet")
        for r in d.to_table(columns=["geometry", "names", "source_tags", "subtype", "class"], filter=f).to_pylist():
            tags = {k: v for k, v in (r["source_tags"] or []) if v}
            if r["names"] and r["names"].get("primary"):
                tags.setdefault("name", r["names"]["primary"])
            if r["subtype"] == "military":
                tags["landuse"] = "military"
            v = rules.verdict(tags)
            if not v.cut:
                continue
            g = shapely.make_valid(shapely.from_wkb(r["geometry"]))
            if g.area > 0:
                found.append(g.buffer(max((BUFFER_M.get(x, DEFAULT_BUFFER_M) for x in v.groups), default=DEFAULT_BUFFER_M) / 109_000))
    return Areas(found)


def select(areas: Areas, places: dict) -> set[str]:
    ring = MARGIN_M / 109_000
    return {i for i, p in places.items() if any(len(areas.tree.query(Point(at).buffer(ring), predicate="intersects")) for at in (p["at"], p["view"]["at"]))}


def main() -> int:
    raw = next((a for a in sys.argv[1:] if not a.startswith("--")), None)
    areas = cut_areas(raw) if raw else overture()
    if len(areas) < 5:
        print("STOP  too few areas: the source could not be read"); return 2
    file, pool = ROOT / "out/play/places.json", HERE / "places_pool.py"
    data = json.loads(file.read_text("utf-8"))
    chosen = select(areas, data["places"])
    print(len(data["places"]), "places looked at")
    if chosen and "--apply" in sys.argv:
        text, osm = HERE / "places_text.py", HERE / "places_osm.json"
        text.write_text("".join(x for x in text.read_text("utf-8").splitlines(True) if not any(f'"{i}"' in x for i in chosen)), "utf-8")
        own = json.loads(osm.read_text("utf-8"))
        osm.write_text(json.dumps({k: {i: v for i, v in x.items() if i not in chosen} for k, x in own.items()}, ensure_ascii=False, separators=(",", ":")), "utf-8")
        pool.write_text("".join(x for x in pool.read_text("utf-8").splitlines(True) if re.split(r"\s*\|", x.strip())[0] not in chosen), "utf-8")
        data["lists"] = [[i for i in x if i not in chosen] for x in data["lists"]]
        data["places"] = {i: p for i, p in data["places"].items() if i not in chosen}
        file.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")
    return 1 if chosen and "--apply" not in sys.argv else 0


if __name__ == "__main__":
    sys.exit(main())

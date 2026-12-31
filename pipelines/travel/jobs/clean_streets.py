"""Goes over the names of the released streets.pmtiles again with today's rules, without a new build: a landmark or a line of the search with such a name goes, a street keeps its way and loses its name.
    gh workflow run build-travel.yml --ref BRANCH -f task=clean_streets.py          (here: python pipelines/travel/jobs/clean_streets.py IN OUT)
Prints and hands over numbers only."""
import gzip, json, os, site, subprocess, sys, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
if len(sys.argv) < 3: subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pmtiles", "pyyaml", "numpy", "osmium", "shapely", "scipy", "zopfli"], check=True)
site.addsitedir(site.getusersitepackages())      # made by pip only now, after Python had started
from pmtiles.reader import MmapSource, Reader, all_tiles
from pmtiles.tile import zxy_to_tileid
from pmtiles.writer import Writer
from pipelines.common.no_label import NoLabel
from pipelines.travel.graph import allowed
from pipelines.travel.streets import pack, varint, Z_GRAPH, Z_MARKS, Z_SEARCH

rules, seen, gone = NoLabel(), {}, {"landmarks": 0, "search": 0, "streets": 0}


def ok(n: str, k: str | None = None) -> bool:
    if (n, k) not in seen: seen[n, k] = not n or allowed(rules, n, k)
    return seen[n, k]


def number(b: bytes, p: int) -> tuple[int, int]:
    v = s = 0
    while True:
        c = b[p]; p += 1; v |= (c & 127) << s; s += 7
        if c < 128: return (v >> 1) ^ -(v & 1), p


def again(z: int, b: bytes) -> bytes:
    if z == Z_GRAPH:
        p = 0
        for _ in range(3): _, p = number(b, p)
        size, q = number(b, p); names = json.loads(b[q:q + size]); new = [n if all(map(ok, n)) else [n[0] if ok(n[0]) else "", "", ""] for n in names]
        if new == names: return b
        gone["streets"] += sum(x != y for x, y in zip(names, new)); head = json.dumps(new, ensure_ascii=False, separators=(",", ":")).encode()
        return b[:p] + varint([len(head)]) + head + b[q + size:]
    d = json.loads(b); before = sum(map(len, d.values()))
    if z == Z_MARKS: d["l"] = [r for r in d["l"] if ok(r[3], r[2]) and ok(r[4], r[2])]
    if z == Z_SEARCH: d["s"] = [r for r in d["s"] if all(map(ok, r[2:]))]; d["d"] = [r for r in d["d"] if ok(r[3])]
    less = before - sum(map(len, d.values())); gone["landmarks" if z == Z_MARKS else "search"] += less
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode() if less else b


if __name__ == "__main__":
    src, out = (Path(sys.argv[1]), Path(sys.argv[2])) if len(sys.argv) > 2 else (Path("work/old.pmtiles"), Path("work/streets.pmtiles"))
    if len(sys.argv) < 3: urllib.request.urlretrieve(f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/releases/download/tiles/streets.pmtiles", src)
    with src.open("rb") as f, out.open("wb") as g:
        r = Reader(MmapSource(f)); h, meta, w = r.header(), r.metadata(), Writer(g)
        for (z, x, y), d in sorted(all_tiles(MmapSource(f)), key=lambda t: zxy_to_tileid(*t[0])):
            old = gzip.decompress(d); new = again(z, old); w.write_tile(zxy_to_tileid(z, x, y), d if new is old else pack(new))
        w.finalize({k: h[k] for k in ("tile_type", "tile_compression", "min_zoom", "max_zoom", "min_lon_e7", "min_lat_e7", "max_lon_e7", "max_lat_e7", "center_zoom", "center_lon_e7", "center_lat_e7")}, meta)
    said = {"taken out": gone, "bytes": out.stat().st_size, "core": meta.get("core")}
    print(said)
    if len(sys.argv) < 3: Path("work/out/clean.json").write_text(json.dumps(said))

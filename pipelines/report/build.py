"""Small files for "Report a problem": what a phone needs to say where a place is and which office is in charge, also without internet.

    python pipelines/report/build.py        (from the root of this repository; only the standard library, about half a minute)

in : out/units/*, out/towns/areas.geojson, out/travel/roads-core.bin + roads-shape-NN.bin, pipelines/report/data/*.json
out: out/report/index.json               districts with a simplified outline, the offices (only confirmed ways), the companies for electricity
     out/report/area/<district code>.json  mandals, villages, town outlines, national and state highways of one district
Form of the files: CONTRACT.md, "Additions", report.
"""
import array, gzip, json, math, re, struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT, DATA = ROOT / "out", Path(__file__).resolve().parent / "data"
load = lambda p: json.loads(Path(p).read_text("utf-8"))


def inside(x, y, rings):
    hit = False
    for r in rings:
        j = len(r) - 1
        for i in range(len(r)):
            (xi, yi), (xj, yj) = r[i][:2], r[j][:2]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                hit = not hit
            j = i
    return hit


def simplify(pts, tol):
    """Douglas-Peucker, tolerance in metres."""
    if len(pts) < 3: return pts
    k = math.cos(math.radians(pts[0][1])) * 111320
    P = [(p[0] * k, p[1] * 110570) for p in pts]
    keep = {0, len(P) - 1}; todo = [(0, len(P) - 1)]
    while todo:
        a, b = todo.pop()
        (ax, ay), (bx, by) = P[a], P[b]; dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
        best, at = tol, None
        for i in range(a + 1, b):
            px, py = P[i]; t = 0 if not L else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
            d = math.hypot(px - ax - t * dx, py - ay - t * dy)
            if d > best: best, at = d, i
        if at: keep.add(at); todo += [(a, at), (at, b)]
    return [pts[i] for i in sorted(keep)]


def ring(r, tol):
    """A closed ring needs a point in the middle, otherwise its two ends are the same point."""
    m = len(r) // 2
    return simplify(r[:m + 1], tol)[:-1] + simplify(r[m:], tol)


def rings_of(g): return [r for poly in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]) for r in poly]


def flat(pts):
    """Whole numbers of 1e-5 degree: first point, then differences."""
    out, px, py = [], 0, 0
    for p in pts:
        x, y = round(p[0] * 1e5), round(p[1] * 1e5); out += [x - px, y - py]; px, py = x, y
    return out


def varints(b, signed=True):
    out, v, s = [], 0, 0
    for c in b:
        v |= (c & 127) << s; s += 7
        if c < 128:
            out.append(v >> 1 ^ -(v & 1) if signed else v); v = s = 0
    return out


def highways():
    """[(number, [points])] of every road whose number starts with NH or SH."""
    raw = gzip.decompress((OUT / "travel/roads-core.bin").read_bytes())
    n = struct.unpack("<I", raw[:4])[0]; head = json.loads(raw[4:4 + n]); pos = 4 + n; col = {}
    for name, size in (head["cols"].items() if isinstance(head["cols"], dict) else head["cols"]): col[name] = raw[pos:pos + size]; pos += size
    xy, x, y = [], 0, 0
    d = varints(col["nodes"])
    for i in range(0, len(d), 2): x += d[i]; y += d[i + 1]; xy.append((x, y))
    def run(b):
        t, out = 0, []
        for v in varints(b): t += v; out.append(t)
        return out
    a, b, name = run(col["a"]), run(col["b"]), varints(col["name"])
    files = head["files"]
    for k in range(len(files) - 1):
        z = gzip.decompress((OUT / f"travel/roads-shape-{k:02d}.bin").read_bytes())
        ids = range(files[k], files[k + 1]); at = 0; sizes = []
        for _ in ids:                                                        # byte length of each edge first
            v = s = 0
            while True:
                c = z[at]; at += 1; v |= (c & 127) << s; s += 7
                if c < 128: break
            sizes.append(v >> 1 ^ -(v & 1))
        for e, size in zip(ids, sizes):
            ref = head["names"][name[e]][0]
            if ref and re.match(r"(NH|SH)", ref):
                v = varints(z[at:at + size]); m = v[0]; x, y = xy[a[e]]; line = [(x, y)]
                for i in range(m - 2): x += v[1 + 2 * i]; y += v[2 + 2 * i]; line.append((x, y))
                line.append(xy[b[e]]); yield ref, [(p / 1e5, q / 1e5) for p, q in line]
            at += size


def main():
    D = load(OUT / "units/districts.json")["units"]; M = load(OUT / "units/mandals.json")["units"]; T = load(OUT / "units/towns.json")["units"]
    shape = {f["properties"]["id"]: rings_of(f["geometry"]) for f in load(OUT / "units/districts.geojson")["features"]}
    town = {f["properties"]["id"]: rings_of(f["geometry"]) for f in load(OUT / "towns/areas.geojson")["features"]}
    roads = list(highways()); nh = sum(r[0].startswith("NH") for r in roads)
    print(len(roads), "pieces of highway,", nh, "national", sorted({r[0] for r in roads})[:12])
    box = {k: (min(p[0] for r in v for p in r), min(p[1] for r in v for p in r), max(p[0] for r in v for p in r), max(p[1] for r in v for p in r)) for k, v in shape.items()}
    index = []
    for d in D:
        code, near = d["id"][2:], box[d["id"]]; mm = [m for m in M if m["parent"] == d["id"]]; pos = {m["id"]: i for i, m in enumerate(mm)}
        vv = [[v["name"].get("en", ""), v["name"].get("te", ""), round(v["centre"][0], 4), round(v["centre"][1], 4), pos.get(v["parent"], -1)]
              for v in load(OUT / f"units/villages/{code}.json")["units"] if not v.get("approximate")]
        tt = [{"id": t["id"], "en": t["name"]["en"], "te": t["name"].get("te", ""), "at": [round(c, 4) for c in t["centre"]], "m": pos.get(t.get("mandal"), -1),
               "corp": "corporation" in (t.get("type") or {}).get("en", "").lower(), "o": [flat(ring(r, 25)) for r in town.get(t["id"], []) if len(r) > 3]}
              for t in T if t["parent"] == d["id"] or inside(*t["centre"], shape[d["id"]])]
        rr = {}
        for ref, line in roads:
            if any(near[0] - .02 < x < near[2] + .02 and near[1] - .02 < y < near[3] + .02 for x, y in (line[0], line[len(line) // 2], line[-1])):
                rr.setdefault(ref, []).append(flat(simplify(line, 12)))
        file = OUT / f"report/area/{code}.json"
        file.write_text(json.dumps({"id": d["id"], "mandals": [[m["name"]["en"], m["name"].get("te", "")] for m in mm], "villages": vv, "towns": tt, "roads": rr}, ensure_ascii=False, separators=(",", ":")), "utf-8")
        index.append({"id": d["id"], "en": d["name"]["en"], "te": d["name"].get("te", ""), "hq": d["headquarters"], "o": [flat(s) for r in shape[d["id"]] if len(s := ring(r, 150)) > 3]})
        print(code, d["name"]["en"], len(vv), "villages", len(tt), "towns", len(rr), "highways", file.stat().st_size, len(gzip.compress(file.read_bytes())))
    # The validator refuses everything in out/ that looks like a mobile number. The WhatsApp lines of the offices therefore stand in the app (offices.ts), tested against the list in data/.
    services = [c for c in load(DATA / "services.json")["channels"] if c["state"] == "confirmed"]
    for c in services:                                                       # no proof, no number
        assert c["ways"] and c.get("quote") and c.get("checked_on") and any(p["kind"] == "official" for p in c["pages"]) and c["name"].get("te"), f"{c['id']}: confirmed without proof"
    offices = [{**{k: c[k] for k in ("id", "name", "pages", "checked_on") + (("for", "needs", "time", "takes") if "for" in c else ()) if k in c}, "ways": [w for w in c["ways"] if w.get("confirmed") is not False and w["way"] != "whatsapp"]}
               for c in load(DATA / "channels_2026-12-23.json")["channels"] + load(DATA / "more.json")["channels"] + services if c["state"] == "confirmed"]
    power = load(DATA / "power.json")["districts"]
    (OUT / "report/index.json").write_text(json.dumps({"as_of": "2026-12-23", "districts": index, "offices": offices, "power": power}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print("index", (OUT / "report/index.json").stat().st_size)


if __name__ == "__main__":
    main()

"""The list behind the one answer to "nearest hospital": government hospitals and community health centres of `reach`, and hospitals with stated
emergency care, each with the mandal it stands in, so that no "Government Hospital" stands without its place.

    PYTHONPATH=. python pipelines/safety/care.py units.pmtiles        (release `tiles`) writes out/safety/care/<district code>.json
"""
import json, math, re, sys
from pathlib import Path
from pipelines.safety.common import KM_LAT, KM_LON, ROOT
from tools.check_pmtiles import Archive, layers, tile_xyz

# Type words alone get a Telugu name; proper names stay as they are. The place comes from the outline, not from the name.
TYPES = [(r"(?:community health cent(?:re|er)|chc)", "సామాజిక ఆరోగ్య కేంద్రం"), (r"area hospital", "ఏరియా ఆసుపత్రి"), (r"district hospital", "జిల్లా ఆసుపత్రి"),
         (r"(?:government|govt\.?) hospital", "ప్రభుత్వ ఆసుపత్రి"), (r"(?:government|govt\.?) general hospital", "ప్రభుత్వ జనరల్ ఆసుపత్రి"), (r"(?:government|govt\.?) maternity hospital", "ప్రభుత్వ ప్రసూతి ఆసుపత్రి")]
# "Emergency care" is only a mark in the map: not believed for these, which do not treat everybody.
NOT_ALL = re.compile(r"distribut|child|pillala|women|matern|\beye\b|dental|sleep|\bcvv\b|\bsims\b|\bclinic\b|campus", re.I)

# Hospitals of the state by the words in their own name (the same words as `PUBLIC` in the app), and practices for one kind of illness only.
PUBLIC = re.compile(r"\b(govt|gov|government|governmental)\b|\b(district|area)\s+(govt\.?\s+|government\s+)?(general\s+)?hospital|community health|\bchc\b|\bggh\b|\bkgh\b|king george hosp|\bruia\b|\bsvims\b|\baiims\b|ప్రభుత్వ|సామాజిక ఆరోగ్య|ఏరియా ఆసుపత్రి", re.I)
NARROW = re.compile(r"\bdent|\beye|netra|ayur|homo?eo|unani|vet(erinary)?\b|animal|\bent\b|psychi|mental|\blabs?\b|కంటి|దంత|పశు", re.I)


def telugu(en: str) -> str:
    head = re.split(r"\s*,\s*", en)[0].strip()
    return next((te for pattern, te in TYPES if re.fullmatch(pattern, head, re.I)), "")


class Mandals:
    """Which mandal holds a point, from the outlines of the map (even-odd rule over all rings)."""
    def __init__(self, path: str):
        self.a = Archive(path); self.at = {}
        for tid, run, n, at in self.a.index():
            for k in range(run):
                self.at[tile_xyz(tid + k)] = (at, n)
        self.seen = {}

    def find(self, lon: float, lat: float) -> str | None:
        z = self.a.maxzoom; n = 1 << z
        fx, fy = (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
        key = (z, int(fx), int(fy))
        if key not in self.at: return None
        if key not in self.seen: self.seen[key] = layers(self.a.tile(*self.at[key]))
        for layer in self.seen[key]:
            px, py = (fx - key[1]) * layer.extent, (fy - key[2]) * layer.extent
            for tags, kind, rings in layer.features():
                uid = str(tags.get("id", ""))
                if kind != 3 or not uid.startswith("m:"): continue
                hit = False
                for r in rings:
                    for (ax, ay), (bx, by) in zip(r, r[1:]):
                        if (ay > py) != (by > py) and px < (bx - ax) * (py - ay) / (by - ay) + ax: hit = not hit
                if hit: return uid
        return None


def main(tiles: str) -> None:
    units = json.loads((ROOT / "out/units/mandals.json").read_text("utf-8"))["units"]
    where = Mandals(tiles); names = {u["id"]: u["name"] for u in units}; parent = {u["id"]: u.get("parent") for u in units}
    shelters = set(); folder = ROOT / "out/safety/care"; folder.mkdir(parents=True, exist_ok=True)
    files = sorted((ROOT / "out/safety/district").glob("*.json"))
    for f in files: shelters |= {tuple(r) for r in json.loads(f.read_text("utf-8"))["shelter"]}
    bare = size = 0
    for f in files:
        lists = json.loads(f.read_text("utf-8")); reach = json.loads((ROOT / f"out/reach/places-{f.stem}.json").read_text("utf-8"))
        used: dict[str, int] = {u: i for i, u in enumerate(sorted(k for k, p in parent.items() if p == lists["id"]))}      # every mandal of the district: `reach` names their seats
        def row(r: list) -> list:
            uid = where.find(r[0], r[1])
            return [r[0], r[1], r[2], r[3] or (telugu(r[2]) if uid else ""), used.setdefault(uid, len(used)) if uid else None]
        care = [row(r) for r in reach["kinds"]["care"]]
        stated = [row(r) for r in lists["hospital_emergency"] if (r[2] or r[3]) and not NOT_ALL.search(r[2])]
        near = lambda a, b, most: math.hypot((a[0] - b[0]) * KM_LON, (a[1] - b[1]) * KM_LAT) < most
        known = [q for k in ("care", "hospital", "health_centre") for q in reach["kinds"].get(k, []) if q[3] and PUBLIC.search(f"{q[2]} {q[3]} government" if k != "hospital" else f"{q[2]} {q[3]}")]
        # Government hospitals of the map beyond that list: mostly smaller ones, never the answer to "nearest", only named further down.
        # Where the government's list has a primary health centre at the very place, both names come from that list: the map's "Government Hospital" said more than the place is.
        def named(r):
            q = None if r[3] else next((q for q in known if near(q, r, 0.03)), None)
            return row([*r[:2], q[2] if q and re.match(r"primary health cent", q[2], re.I) else r[2], q[3] if q else r[3]])
        public = [named(r) for r in lists["hospital_emergency"] + lists["hospital"]
                  if PUBLIC.search(f"{r[2]} {r[3]}") and not NARROW.search(f"{r[2]} {r[3]}") and not any(near(q, r, 0.3) for q in reach["kinds"]["care"])]
        bare += sum(r[4] is None and "(" not in r[2] for r in care + stated + public)
        doc = {"id": lists["id"], "as_of": min(reach["as_of"], lists["as_of"]), "sources": sorted({*reach["sources"], lists["source"]}), "fields": ["lon", "lat", "en", "te", "mandal"],
               "mandals": [[u, names[u]["en"], names[u].get("te", "")] for u in used], "care": care, "stated": stated, "public": public, "shelters_known": len(shelters)}
        out = folder / f.name; out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), "utf-8"); size += out.stat().st_size
    print(len(files), "files,", size, "bytes; rows without mandal and without another state in the name:", bare, "; shelters", len(shelters))


if __name__ == "__main__":
    main(sys.argv[1])

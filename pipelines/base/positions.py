"""Positions of villages that the outlines and OpenStreetMap leave open, and outlines that sit on another place.

    python -m pipelines.base.positions fetch WORK      five open files (about 2 GB) into WORK/positions
    python -m pipelines.base.positions build WORK      writes positions.json next to this file; WORK as for units.py, after units.py has run once
    python -m pipelines.base.positions check WORK      hides what is known, compares, prints the shares; writes nothing
    python -m pipelines.base.positions search          puts the positions of out/units/villages into out/search (after units.py, where search_index.py is not run again)

A position counts only when two families of sources, made by different offices, put the village within 1 km of each other:
  osm    OpenStreetMap, name of the settlement           soi  Survey of India, village points, by name
  pmgsy  rural roads programme, habitations, by name     jjm  drinking water programme, middle of the facilities that carry the village code
  map    village maps: land records of the state (apsac), by name, and Bhuvan, by code or name. These two agree nearly always, so they have one voice.
By name = the only place of that name in the mandal, and the only village of that name in the list. One letter may differ in names of seven letters or
more (sound key), if the place does not carry the name of another village. Places outside the mandal (300 m tolerance) do not count, and as many
sources far away as near make the vote void. The village points of the census file are not used: they fit where an outline is known, but for the
villages without outline only 3 of 10 lie near any other source.
"""
from __future__ import annotations
import json, re, subprocess, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from pipelines.base.fold import fold
from pipelines.common.no_label import NoLabel

DATA, OUT = Path(__file__).with_name("positions.json"), Path(__file__).resolve().parents[2] / "out/units"
HUB = "https://github.com/ramSeraph/"
FILES = {"SOI_VILLAGE_POINT": "indian_admin_boundaries/releases/download/villages/", "bhuvan_villages": "indian_admin_boundaries/releases/download/villages/",
         "PMGSY_Habitations": "indian_admin_boundaries/releases/download/habitations/", "JJM_facilities": "indian_facilities/releases/download/jjm-facilities/",
         "APSAC_AP_Cadastrals": "indian_cadastrals/releases/download/andhra-pradesh/"}
ORDER = ["osm", "soi", "pmgsy", "jjm", "apsac", "bhuvan"]      # the first of the agreeing sources gives the point: settlements before middles of areas
FAMILY = {"apsac": "map", "bhuvan": "map"}
SOURCE = {"osm": "src:osm", "soi": "src:soi-village-points", "pmgsy": "src:pmgsy-habitations", "jjm": "src:jjm-facilities", "apsac": "src:apsac-village-maps", "bhuvan": "src:bhuvan-villages"}
NEAR, FAR, EDGE = 1.0, 2.0, 0.3      # km
Point = tuple[float, float]


def km(a: Point, b: Point) -> float:
    return float(np.hypot((a[0] - b[0]) * np.cos(np.radians(16)) * 111.32, (a[1] - b[1]) * 110.6))


def keys(name: str) -> set[str]:
    return {fold(x).replace(" ", "") for x in re.split(r"[/@]", re.sub(r"\([^)]*\)", " ", name))} - {""}


def one_letter(a: str, b: str) -> bool:
    """One letter added, left out or changed; beginning and end the same."""
    if min(len(a), len(b)) < 7 or abs(len(a) - len(b)) > 1 or a[0] != b[0] or a[-3:] != b[-3:]: return False
    if len(a) > len(b): a, b = b, a
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), len(a))
    return a[i + (len(a) == len(b)):] == b[i + 1:]


def match(villages: list[tuple[str, set[str]]], found: list[tuple[set[str], Point]]) -> dict[str, Point]:
    """Villages of one mandal and named places inside it: only what is the only one of its name on both sides."""
    owned, out = Counter(k for _, ks in villages for k in ks), {}
    for code, ks in villages:
        if any(owned[k] > 1 for k in ks): continue
        hits = [p for kk, p in found if kk & ks] or [p for kk, p in found if not any(k in owned for k in kk) and any(one_letter(a, b) for a in kk for b in ks)]
        if hits and max(km(a, b) for a in hits for b in hits) < 1.5: out[code] = tuple(np.median(np.array(hits), axis=0).tolist())
    return out


def vote(at: dict[str, Point], without: str = "") -> tuple[Point, list[str]] | None:
    """The point on which at least two families agree, and the sources that agree."""
    at = {s: at[s] for s in ORDER if s in at and s != without}; best = None
    for s, p in at.items():
        near = [q for q in at if km(p, at[q]) < NEAR]; far = sum(km(p, x) >= FAR for x in at.values())
        if families(near) >= 2 and (not far or far < len(near) - 1) and (best is None or len(near) > len(best[1])): best = (p, near)
    return best


def families(names: list[str]) -> int:
    return len({FAMILY.get(s, s) for s in names})


# ---- reading ---------------------------------------------------------------------------------------------------------------------------
def fetch(work: Path) -> None:
    (work / "positions").mkdir(parents=True, exist_ok=True)
    for name, where in FILES.items():
        f = work / "positions" / f"{name}.parquet"
        if not f.exists(): subprocess.run(["curl", "-sfL", "-m", "900", "--retry", "3", "-o", f, f"{HUB}{where}{name}.parquet"], check=True)
        print(name, f.stat().st_size, flush=True)


def load(work: Path):
    """units (code -> unit), outline of each mandal, outline of each village as the source has it, places[source][code] -> point."""
    import osmium, osmium.filter, pandas as pd, pyarrow.compute as pc, pyarrow.dataset as ds, shapely
    units = {u["id"][2:]: u for f in sorted((OUT / "villages").glob("*.json")) for u in json.loads(f.read_text(encoding="utf-8"))["units"]}
    mandal = {}
    for line in (work / "units-mandal.ndjson").open(encoding="utf-8"):
        f = json.loads(line); g = shapely.make_valid(shapely.from_geojson(json.dumps(f["geometry"])))
        for m in [f["properties"]["id"], *f["properties"].get("with", "").split(",")]:
            if m: mandal[m] = g
    f = pc.field; here = (f("bbox", "xmin") > 76.5) & (f("bbox", "xmax") < 85.2) & (f("bbox", "ymin") > 12.4) & (f("bbox", "ymax") < 19.4)

    def table(name: str, cols: list[str], flt=here):
        path = work / f"{name}.parquet" if name == "LGD_Villages" else work / "positions" / f"{name}.parquet"
        return ds.dataset(path).to_table(columns=cols, filter=flt).to_pandas()

    def middle(t) -> list[Point]:
        out = []
        for g in shapely.from_wkb(t.geometry):
            p = g if g.geom_type == "Point" else shapely.make_valid(g).representative_point(); out.append((p.x, p.y))
        return out

    named: dict[str, list] = defaultdict(list); coded: dict[str, dict] = defaultdict(dict)
    t = table("SOI_VILLAGE_POINT", ["vill_name", "geometry"]); named["soi"] = list(zip(t.vill_name, middle(t)))
    t = table("PMGSY_Habitations", ["HAB_NAME", "geometry"]); named["pmgsy"] = list(zip(t.HAB_NAME, middle(t)))
    t = table("bhuvan_villages", ["v_code", "v_name", "geometry"]); at = middle(t); named["bhuvan"] = list(zip(t.v_name, at)); by = defaultdict(list)
    for c, g in zip(t.v_code.astype(str), shapely.from_wkb(t.geometry)):
        if c in units: by[c].append(shapely.make_valid(g))
    for c, gs in by.items(): p = shapely.union_all(gs).representative_point(); coded["bhuvan"][c] = (p.x, p.y)
    t = table("APSAC_AP_Cadastrals", ["v_name", "dmv_code", "bbox"], None); b = pd.json_normalize(t.bbox); t["x"], t["y"] = (b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2
    named["apsac"] = [(k[1], (g.x.median(), g.y.median())) for k, g in t[t.dmv_code.notna()].groupby(["dmv_code", "v_name"])]      # middle of all plots
    t = table("JJM_facilities", ["vill_lgd_code", "geometry"]); t["c"] = pd.to_numeric(t.vill_lgd_code, errors="coerce").fillna(0).astype(int).astype(str); t["at"] = middle(t)
    coded["jjm"] = {c: tuple(np.median(np.array(g["at"].tolist()), axis=0).tolist()) for c, g in t[t.c.isin(units)].groupby("c")}
    for n in osmium.FileProcessor(str(work / "ap.osm.pbf"), osmium.osm.NODE).with_filter(osmium.filter.KeyFilter("place")):
        q = {x.k: x.v for x in n.tags}; name = "/".join(sorted({q[k] for k in ("name", "name:en", "alt_name", "old_name") if k in q}))
        if name and q["place"] in ("city", "town", "village", "hamlet", "suburb", "neighbourhood", "locality", "quarter"): named["osm"].append((name, (n.lon, n.lat)))

    ids = list(mandal); tree = shapely.STRtree([mandal[m].buffer(0.006) for m in ids]); of_mandal = defaultdict(list); places = defaultdict(dict)
    for c, u in units.items(): of_mandal[u["parent"]].append((c, keys(u["name"]["en"])))
    for src, rows in named.items():
        rows = [(keys(str(n)), p) for n, p in rows if n]; found = defaultdict(list)
        for i, j in zip(*tree.query(shapely.points([p for _, p in rows]), predicate="intersects")): found[ids[j]].append(rows[i])
        for m, vs in of_mandal.items(): places[src] |= match(vs, found[m])
    for src, rows in coded.items(): places[src] |= rows
    inside = lambda c, p: mandal[units[c]["parent"]].distance(shapely.Point(p)) * 110 < EDGE
    places = {s: {c: p for c, p in rows.items() if inside(c, p)} for s, rows in places.items()}
    t = table("LGD_Villages", ["vil_lgd", "geometry"], f("state_lgd") == 28); by = defaultdict(list)
    for c, g in zip(t.vil_lgd.fillna(0).astype(int).astype(str), shapely.from_wkb(t.geometry)):
        if c in units: by[c].append(shapely.make_valid(g))
    return units, mandal, {c: shapely.make_valid(shapely.union_all(g)) for c, g in by.items()}, places


# ---- deciding --------------------------------------------------------------------------------------------------------------------------
def decide(units, mandal, outline, places):
    import shapely
    sources = lambda c: {s: places[s][c] for s in places if c in places[s]}
    off = lambda g, p: g.distance(shapely.Point(p)) * 110
    rules, votes, wrong, at = NoLabel(), {}, {}, {}
    for c in units:
        if v := vote(sources(c)): votes[c] = v
    size = Counter(u["parent"] for u in units.values()); here = [c for c in units if c in votes or c in places["osm"]]
    spots = shapely.STRtree([shapely.Point(votes[c][0] if c in votes else places["osm"][c]) for c in here])
    for c, g in outline.items():
        wide = mandal[units[c]["parent"]]; v = votes.get(c)
        if v and off(g, v[0]) > FAR and families(v[1]) >= 3: wrong[c] = "three kinds of sources put the village elsewhere"
        elif shapely.area(shapely.intersection(g, wide)) < 0.5 * g.area and off(wide, g.representative_point().coords[0]) > FAR and not (v and off(g, v[0]) < NEAR): wrong[c] = "outside the mandal"
        elif g.area > 0.5 * wide.area and size[units[c]["parent"]] >= 10 and sum(here[i] != c for i in spots.query(g, predicate="contains")) >= 5: wrong[c] = "holds half the mandal and other villages"
    for c, (p, who) in votes.items():
        if not rules.name_ok(units[c]["name"]["en"], place="village"): continue
        if c in outline and c not in wrong and outline[c].distance(mandal[units[c]["parent"]]) <= 0.04 and outline[c].area <= mandal[units[c]["parent"]].area: continue      # has its outline
        # else units.py has the settlement of that name from OpenStreetMap: the vote counts where that is far off
        if c in wrong or units[c].get("approximate") or units[c].get("centre_source") or km(tuple(units[c]["centre"]), p) >= FAR: at[c] = [round(p[0], 5), round(p[1], 5), who]
    return dict(sorted(at.items())), dict(sorted(wrong.items()))


def build(work: Path) -> None:
    got = load(work); at, wrong = decide(*got)
    head = {"about": "Made by pipelines/base/positions.py. at: village code -> [lon, lat, sources that agree within 1 km; the first gives the point]. wrong_outline: outlines of the source that sit on another place, with the reason.",
            "sources": SOURCE}
    rows = lambda d: "{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in d.items()) + "\n}"
    DATA.write_text(json.dumps(head, ensure_ascii=False)[:-1] + ',\n"at": ' + rows(at) + ',\n"wrong_outline": ' + rows(wrong) + "}\n", encoding="utf-8")
    print("positions:", len(at), dict(Counter(v[2][0] for v in at.values())), "| wrong outlines:", len(wrong), dict(Counter(wrong.values())))


def check(work: Path) -> None:
    """How right is the vote? OpenStreetMap is hidden from it and then compared; once for all villages, once for those without outline and settlement."""
    units, mandal, outline, places = load(work); osm = places["osm"]
    done = json.loads(DATA.read_text(encoding="utf-8"))["at"] if DATA.exists() else {}
    for label, some in (("villages with outline", [c for c in units if c in outline]), ("villages whose position was missing", [c for c in units if units[c].get("approximate") or c in done])):
        d = np.array([km(v[0], osm[c]) for c in some if c in osm and (v := vote({s: places[s][c] for s in places if c in places[s]}, "osm"))])
        print(f"{label}: {len(d)} compared, within 1 km {100 * (d < 1).mean():.1f} %, within 2 km {100 * (d < 2).mean():.1f} %, median {np.median(d):.2f} km")


def search(folder: Path = OUT.parent / "search") -> None:
    units, n = {u["id"]: u for f in (OUT / "villages").glob("*.json") for u in json.loads(f.read_text(encoding="utf-8"))["units"]}, 0
    for f in sorted(folder.rglob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8")); before = json.dumps(data)
        for r in data.get("rows", []) if isinstance(data, dict) else []:
            if not (u := units.get(r[0])): continue
            r[3:5] = [round(x, 4) for x in u["centre"]]; r[8:] = []
            if u.get("approximate"): r += [""] * (8 - len(r)) + [1]
            else:
                while r[-1] == "": r.pop()
        if json.dumps(data) != before: f.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"); n += 1
    print("search files changed:", n)


if __name__ == "__main__":
    if sys.argv[1] == "search": search()
    else: {"fetch": fetch, "build": build, "check": check}[sys.argv[1]](Path(sys.argv[2]))

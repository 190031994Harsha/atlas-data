"""Tests of the plain pages. Also checks a finished folder:  python pipelines/pages/test_pages.py FOLDER"""
import re, sys
from html.parser import HTMLParser
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipelines.pages import make_pages as mp

BASE = "https://example.org/atlas"


class Page(HTMLParser):
    def __init__(self, text: str):
        super().__init__(); self.links, self.tags, self.meta, self.text = [], [], {}, ""
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); self.tags.append(tag)
        if tag == "a": self.links.append(a["href"])
        if tag == "meta": self.meta[a.get("name") or a.get("property")] = a.get("content")

    def handle_data(self, data):
        self.text += data


def check_folder(out: Path) -> dict:
    """Every page below the limit (the list of all sources may be longer), without scripts, every relative link leads to a page of this folder, and every number of a table has its words in the style file."""
    marks = {f"places/{n}.css": set(re.findall(r"#([a-z0-9]+):before\{content:\"[^\"]", (out / f"places/{n}.css").read_text(encoding="utf-8"))) for n in "pmd"}
    n = total = links = 0; bad = []
    pages = {p.parent.relative_to(out).as_posix() for k in ("v", "m", "d", "t", "places") for p in (out / k).rglob("index.html")}
    for rel in pages:
        raw = (out / rel / "index.html").read_bytes(); n += 1; total += len(raw); text = raw.decode()
        style = re.search(r"places/[pmd]\.css", text)[0]; table = re.search(r"<div id=n hidden>(.*?)</div>", text, re.S)
        rows = re.findall(r"<p id=([a-z0-9]+)>", table[1]) if table else []
        if set(rows) - marks[style] or len(set(rows)) != len(rows) or (table and table[1].count("<p") != len(rows)):
            bad.append((rel, "a number without words"))
        if len(raw) > (mp.LIMIT if rel[0] in "vt" else mp.STOP_LIST if rel == "places/sources" else mp.STOP) or "<script" in text or " onclick" in text:
            bad.append((rel, "size or script"))
        for href in re.findall(r'<a [^>]*?href="?([^">\s]+)', text):
            if href.startswith("https://") or href.startswith("http://"):
                continue
            links += 1
            path, _, mark = href.partition("#")
            if not path and not mark.startswith("s="):       # to a place on the same page
                if f"id={mark}>" not in text: bad.append((rel, href))
                continue
            target = list(Path(rel).parts)
            for part in path.strip("/").split("/"):
                target = target[:-1] if part == ".." else target + [part]
            if not (mark.startswith("s=") and not target or "/".join(target) in pages):
                bad.append((rel, href))
    return {"pages": n, "bytes": total, "links": links, "bad": bad}


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    out = tmp_path_factory.mktemp("pages")
    atlas = mp.Atlas(ROOT / "out", BASE, False, None); atlas.run(out)
    return atlas, out


def text_of(out, uid):
    return (out / uid.replace(":", "/") / "index.html").read_text(encoding="utf-8")


def seen(out, uid):
    """What a visitor sees: the words of the rows stand in the style file."""
    text = text_of(out, uid); css = (out / re.search(r"places/[pmd]\.css", text)[0]).read_text(encoding="utf-8")
    plain = lambda m, end: "".join(re.findall(rf'#{m}:{end}\{{content:"((?:[^"\\]|\\.)*)"', css)).replace("\\a ", "\n")
    return re.sub(r"<p id=([a-z0-9]+)>", lambda m: f"<p>{plain(m[1], 'after')}\n{plain(m[1], 'before')}\n", text)


def test_all_pages_and_links(world):
    atlas, out = world
    r = check_folder(out)
    assert r["bad"] == []
    assert sum(re.fullmatch(r"v/\d+", p) is not None for p in atlas.pages) == len(atlas.V) == 17956
    assert all(f"{u[0]}/{u[2:]}" in atlas.pages for units in (atlas.D, atlas.M, atlas.T) for u in units)


def test_every_village_is_reached_from_its_mandal(world):
    atlas, out = world
    for mid in list(atlas.M)[::40]:
        text = "".join(p.read_text(encoding="utf-8") for p in (out / "m" / mid[2:]).rglob("index.html"))
        assert all(f"v/{v['id'][2:]}/>" in text for v in atlas.children[mid])


def test_mandal_leads_to_its_villages_at_the_top(world):
    atlas, out = world
    for uid in atlas.M:
        text = text_of(out, uid); at = text.find("Villages of this mandal")
        assert 0 < at < text.index("<h2>"), uid
        assert mp.LIST_AT not in text, uid


def test_approximate_village_has_no_distances(world):
    atlas, out = world
    vague = [v for v in atlas.V.values() if v.get("approximate")]
    assert len(vague) > 1000
    for v in vague[::25]:
        t = seen(out, v["id"])
        assert "ఖచ్చితమైన" in t and "To the nearest railway station" not in t and "దగ్గరి గ్రామాలు" not in t and "Area on the map" not in t
        assert "Projects within" not in t or "from the middle of the mandal" in t


def test_village_drawn_outside_its_mandal(world):
    atlas, out = world
    wrong = {u for u, v in atlas.V.items() if atlas.outside(v) > 4.5}
    assert {u for u, v in atlas.V.items() if v.get("doubtful")} <= wrong and len(wrong) < 60
    for u in wrong:
        t = seen(out, u)
        assert "We do not know the exact position" in t and not re.search("satellite pictures|Area on the map|To the nearest railway station|దగ్గరి గ్రామాలు|straight line<", t)
    links = {f"../{u[2:]}/" for u in wrong}
    assert not any(links & set(Page((out / "v" / v["id"][2:] / "index.html").read_text(encoding="utf-8")).links) for v in atlas.V.values())
    if "v:585784" in wrong:                 # until the outline is repaired in the base data
        assert "10,666" not in text_of(out, "v:585784")


def test_empty_village_says_so_and_has_no_shares(world):
    atlas, out = world
    empty = [u for u in atlas.V if atlas.facts.get(u, {}).get("population_2011", {}).get("value") == 0]
    assert len(empty) > 500
    for u in empty[::20]:
        t = seen(out, u)
        assert "The 2011 census counted nobody here" in t and "tap connection" not in t and "Village homes with a tap" not in t and "can read" not in t


def test_description_holds_no_sensitive_share(world):
    atlas, out = world
    for u in list(atlas.V)[::150]:
        d = Page(text_of(out, u)).meta["og:description"]
        assert not re.search("కులా|తెగ|అక్షరాస్|స్త్రీ", d)
        assert "కుళాయి" not in d or "నివేదిక" in d


def test_noindex_and_sitemap_only_when_public(world, tmp_path):
    atlas, out = world
    uid = next(iter(atlas.V))
    assert Page(text_of(out, uid)).meta["robots"] == "noindex" and not list(out.glob("*.xml")) and not list(out.glob("robots*"))
    atlas.public = True
    try:
        atlas.village(tmp_path, atlas.V[uid])
        assert "robots" not in Page(text_of(tmp_path, uid)).meta
    finally:
        atlas.public = False


def test_escaping(world, tmp_path):
    atlas, _ = world
    u = dict(next(v for v in atlas.V.values() if not v.get("approximate"))); u["name"] = {"en": '<b>"A" & \'B\'', "te": '"><script>x'}
    pages = dict(atlas.pages)
    atlas.village(tmp_path, u); atlas.pages = pages
    p = Page(text_of(tmp_path, u["id"]))
    assert "script" not in p.tags and p.meta["og:title"].startswith('"><script>x (<b>"A" & \'B\')')


def test_statuses_stay_apart_and_far_projects_are_not_near(world):
    atlas, out = world
    assert all(p["position"] != "district" for p in atlas.near_pins)
    t = text_of(out, "d:502")
    assert "announced: " in t and "under construction: " in t


def test_picture_only_where_it_exists(tmp_path):
    (tmp_path / "in").mkdir(); (tmp_path / "in/5109.jpg").write_bytes(b"x")
    atlas = mp.Atlas(ROOT / "out", BASE, True, tmp_path / "in"); atlas.run(tmp_path / "o")
    with_pic = next(v for v in atlas.V.values() if v["parent"] == "m:5109"); without = next(v for v in atlas.V.values() if v["parent"] != "m:5109")
    assert Page(text_of(tmp_path / "o", with_pic["id"])).meta["og:image"] == BASE + "/m/5109/p.jpg" and (tmp_path / "o/m/5109/p.jpg").exists()
    assert "og:image" not in Page(text_of(tmp_path / "o", without["id"])).meta
    assert (tmp_path / "o/sitemap-places.xml").read_text().count("<loc>") == len(atlas.pages) < 50_000


def test_density_of_the_plain_page_is_that_of_the_card(world):
    _, out = world; page = "".join(re.sub(r"<[^>]+>", "\n", seen(out, u)) for u in ("d:519", "d:519/2")); lines = [x.strip() for x in page.split("\n") if x.strip()]
    assert "534" in lines and "516" not in lines and not re.search(r"4,59[23]", page)


def test_numbers():
    assert mp.group(1234567) == "12,34,567" and mp.group(999) == "999" and mp.group(100000) == "1,00,000"
    assert mp.number(17.45, "0.0") in ("17.4", "17.5") and mp.number(20.0, "0.0") == "20" and mp.number(-0.04, "0.0") == "0"
    assert mp.value(-12.4, "%", "0", "rainfall_change") == "-12%" and mp.value(3, "%", "0", "rainfall_change") == "+3%"


def test_extra_and_reach_files(tmp_path):
    """Files other builders may add: used when they have the agreed form, skipped when not."""
    import json, shutil
    data = tmp_path / "out"; shutil.copytree(ROOT / "out", data, ignore=shutil.ignore_patterns("search", "travel", "tours", "capital", "years"))
    shutil.rmtree(data / "stats/extra", ignore_errors=True); shutil.rmtree(data / "reach", ignore_errors=True)
    (data / "stats/extra").mkdir(); (data / "reach").mkdir()
    metric = {"key": "test_min", "label": {"en": "Test minutes"}, "unit": "min", "as_of": "2026-12-23", "source": "src:osm", "kind": "estimated", "format": "0"}
    (data / "stats/extra/index.json").write_text('["a.json", "broken.json", "absent.json"]'); (data / "stats/extra/broken.json").write_text("{")
    (data / "stats/extra/a.json").write_text(json.dumps({"metrics": [metric], "matrix": {"village:502": {"units": ["v:595088"], "values": [[7]]}}}))
    (data / "reach/villages-502.json").write_text(json.dumps({"as_of": "2026-12-23", "source": "src:osm", "kinds": {"hospital": {"en": "Hospital", "te": "ఆసుపత్రి"}}, "villages": {"595088": {"hospital": [34, 20.1, "X"]}}}))
    (data / "reach/villages-503.json").write_text("[]")
    atlas = mp.Atlas(data, BASE, False, None); atlas.village(tmp_path / "o", atlas.V["v:595088"])
    t = text_of(tmp_path / "o", "v:595088")
    words = {w for w, _ in atlas.labels["v"].values()}
    assert "Test minutes, minutes" in " ".join(words) and re.search("<p id=[a-z0-9]+>34<", t) and any("108" in h for _, h in atlas.labels["v"].values())


if __name__ == "__main__":
    r = check_folder(Path(sys.argv[1])); bad = r.pop("bad")
    print(r, f"{len(bad)} faults", bad[:10]); raise SystemExit(bool(bad))


def test_figures_that_cannot_belong_to_the_place_are_left_out(world):
    atlas, out = world
    # Had 385,384 buildings for 116,349 people; an area larger than its mandal; 11,216 buildings for 196 people. Counted and placed anew on 31 December 2026.
    assert atlas.odd and not {"m:4865", "v:582062", "v:586752"} & atlas.odd
    for uid in atlas.odd:
        text = seen(out, uid); vague = atlas.V.get(uid, {}).get("approximate")       # without a known place the page says that instead
        assert ("We do not know the exact position" if vague else "does not fit this place") in text and "Buildings, sheds too" not in text and "buildings (sheds too)" not in text
    assert mp.value(6.5, "km", "0", "km_station").startswith("7 ")      # halves go up, as in the app


def test_the_table_of_reach_is_read():
    index = {"as_of": "2026-12-23", "sources": ["src:osm"], "kinds": [{"id": "care", "label": {"en": "Hospital", "te": "ఆసుపత్రి"}}, {"id": "town", "label": {"en": "Town", "te": "పట్టణం"}}]}
    x = mp.Atlas.reach_table({"kinds": ["care", "town"], "places": [], "rows": {"v:1": [40, 0, 34, 21.5, 0, None, None, None], "v:2": [1500, 1, 9, 4, 0, 5, 3, 0], "t:1": [0, 0, 1, 1, 0, 1, 1, 0]}}, index)
    assert x["villages"] == {"v:1": {"care": [34, 21.5, None]}} and x["kinds"]["care"]["en"] == "Hospital"
    assert mp.Atlas.reach_table({"villages": {}}, index) == {"villages": {}}


def test_story_is_that_of_the_app(world):
    """`story.json` is written by the rules of the app itself: tests/village-all.test.ts there says how."""
    import json
    atlas, _ = world
    told = json.loads((Path(__file__).parent / "story.json").read_text(encoding="utf-8"))
    assert len(told) > 390
    for uid, app in told.items():
        te, en = atlas.story(atlas.V[uid])
        assert (te, en) == (app["te"], app["en"]), uid


def test_the_whole_table_has_its_words(world):
    atlas, out = world
    t = seen(out, "v:595088")
    for word in ("Census 2011, today's borders", "Reported by the state, not measured", "People who can read and write", "Minutes by car, no traffic", "By 2016", "Area on the map", "చ.కి.మీ.", "2011"):
        assert word in t, word
    assert set(atlas.facts["v:595088"]) == {"population_2011", "households_2011", "tap_water", "literacy_2011", "literacy_women_2011", "sex_ratio_2011", "workers_2011", "sc_2011", "st_2011", "farm_workers_2011", "km_station", "km_highway"}
    for k in atlas.facts["v:595088"]:
        assert atlas.metrics[k]["label"]["en"] in t and atlas.metrics[k]["label"]["te"] in t


def test_two_labels_never_share_a_mark():
    a = mp.Atlas.__new__(mp.Atlas); a.labels = {"v": {}}
    marks = [a.label("v", f"te{i}", f"en{i}") for i in range(3000)]
    assert len(set(marks)) == 3000 and a.label("v", "te7", "en7") == marks[7] and not {"n", "v", "near"} & set(marks)


def test_units_are_shown():
    """A unit is either written behind the number or stands in the label; a new one has to be decided here."""
    in_label = {"people", "people/km2", "branches", "per 10,000", "per 1,000", "households", "women", "girls", "km/100 km2", "vehicles", "cards", "schools", "colleges", "centres", "hospitals", "beds",
                "stations", "per 1,000 live births", "animals", "birds", "buildings", "jobs", "mandals"}
    out = mp.ROOT / "out/stats"; extra = [mp.load(out / "extra" / n, {}) for n in mp.load(out / "extra/index.json", [])]
    metrics = mp.load(out / "metrics.json") + [m for x in extra for m in x.get("metrics", [])]
    assert {m["unit"] for m in metrics} <= in_label | mp.UNIT.keys() | {"INR", "crore INR"}
    assert mp.value(37.94, "°C", "0.0", "heat_max") == "37.9 °C" and mp.value(0.456, "nW/cm2/sr", "0.00", "night_lights") == "0.46 nW/cm²/sr" and mp.number(1234.5, "0.00") == "1,234.50" and mp.number(-0.001, "0.00") == "0.00"

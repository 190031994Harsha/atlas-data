import csv, gzip, io, json, re, subprocess, zipfile
from pathlib import Path
import pytest
from pipelines.open import downloads as dl, finish, guard, trust, unpack

ROOT = Path(__file__).resolve().parents[2]
NOW = "2026-12-23T18:00:00Z"
END = ["kind", "as_of", "source", "licence"]


def world(folder: Path, **publish: str) -> Path:
    """The real out/ beside a source list in which some sources have another permission."""
    (folder / "out").symlink_to(ROOT / "out")
    with (ROOT / "sources.csv").open(encoding="utf-8", newline="") as f: rows = list(csv.DictReader(f))
    for r in rows: r["publish"] = publish.get(r["id"][4:].replace("-", "_"), r["publish"])
    with (folder / "sources.csv").open("w", encoding="utf-8", newline="") as f: w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
    return folder / "out"


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    to = tmp_path_factory.mktemp("open")
    return to, dl.make(ROOT / "out", to, NOW), trust.make(ROOT / "out", to, NOW)


def table(p: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(p.read_bytes().decode("utf-8-sig"), newline="")))


def test_excel_reads_telugu(made):
    raw = (made[0] / "files/districts.csv").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") and raw.count(b"\n") == raw.count(b"\r\n") == 29
    want = {u["id"]: u["name"] for u in json.loads((ROOT / "out/units/districts.json").read_text("utf-8"))["units"]}
    assert {r["id"]: {"en": r["name_en"], "te": r["name_te"]} for r in table(made[0] / "files/districts.csv")} == want


def test_every_row_has_its_licence(made):
    for f in made[1]["files"]:
        p = made[0] / "files" / f["file"]
        assert p.stat().st_size == f["bytes"]
        if f["format"] == "csv":
            rows = table(p); assert list(rows[0])[-4:] == END and [c["name"] for c in f["columns"]] == list(rows[0]) and len(rows) == f["rows"]
            assert all(r[k] for r in rows for k in END)
        else:
            x = json.loads(p.read_text("utf-8")); assert all(x[k] for k in ("source", "date", "licence", "credit")) and len(x["features"]) == f["rows"]


def test_only_open_sources(made):
    src = dl.cc.sources(ROOT)
    assert made[1]["files"] and all(src[s["id"]]["publish"] == "data" for f in made[1]["files"] for s in f["sources"])
    offered = {f["file"] for f in made[1]["files"]}
    assert not {f for f, h in dl.HIDDEN.items() if any(src[s]["publish"] != "data" for s in h)} & offered
    for f in made[1]["files"]: assert not {c["name"] for c in f["columns"]} & {"population_estimate", "tap_water", "longitude_centre", "area_km2"}


def test_hidden_source_decides(tmp_path):
    out = world(tmp_path, lgd_boundaries="data")
    assert "population_by_year_districts.csv" in {f["file"] for f in dl.make(out, tmp_path / "a", NOW)["files"]}


def test_source_that_closes(tmp_path):
    left = {f["file"] for f in dl.make(world(tmp_path, osm="figures"), tmp_path / "a", NOW)["files"]}
    assert left == {"sights_wikidata.csv"}


def test_cells_from_a_closed_book(made):
    d = {r["id"]: r for r in table(made[0] / "files/census_2011_districts.csv")}; m = {r["id"]: r for r in table(made[0] / "files/census_2011_mandals.csv")}
    assert d["d:748"]["population_2011"] == "" and d["d:748"]["note"] and d["d:749"]["population_2011"]
    for p in (ROOT / "out/stats/unit/mandal").glob("*.json"):
        for f in json.loads(p.read_text("utf-8"))["facts"]:
            if f["key"] == "population_2011" and f["source"] != "src:census-2011": assert m[f"m:{p.stem}"]["population_2011"] == ""


def test_formulas():
    for bad in ("=1+1", "+cmd", "-x", "@sum", "\tx", " =1"): assert dl.safe(bad).startswith("'")
    assert dl.safe(-3.5) == -3.5 and dl.safe("a-b") == "a-b" and dl.safe("") == "" and dl.safe(None) == ""


def test_same_input_same_files(made, tmp_path):
    dl.make(ROOT / "out", tmp_path, NOW)
    for p in (made[0] / "files").iterdir(): assert p.read_bytes() == (tmp_path / "files" / p.name).read_bytes()
    assert (made[0] / "downloads.json").read_bytes() == (tmp_path / "downloads.json").read_bytes()


def test_trust(made):
    t = made[2]
    assert {"projects", "projects_not_on_map", "projects_no_telugu", "projects_status_older_18_months", "villages", "villages_no_census_2011", "villages_no_telugu", "mandals", "mandals_no_population", "mandals_shared_outline",
            "mandals_shared_outline_groups", "metrics", "metrics_offered", "sources", "sources_data", "sources_figures"} <= t["numbers"].keys()
    text = json.dumps(t, ensure_ascii=False); assert "terms_note" not in text and "{" not in "".join(g["en"] for s in t["sets"] for g in s["gaps"])
    assert {f for s in t["sets"] for f in s["files"]} == {f["file"] for f in made[1]["files"]}
    for s in t["sets"]:
        assert s["title"]["en"] and s["what"]["en"] and all(0 <= c["have"] <= c["of"] for c in s["coverage"])
        for source in s["sources"]: assert set(source) == {"id", "title", "publisher", "url", "licence", "publish", "retrieved"}


def test_sets_are_complete():
    hand = json.loads((ROOT / "pipelines/open/sets.json").read_text("utf-8")); ids = [s["id"] for s in hand]; assert len(ids) == len(set(ids)) and "not-described" not in ids
    for s in hand:
        texts = [s["title"], s["what"], *s["gaps"], *([s["checked"]] if s["checked"] else [])]
        assert all(t["en"] and re.search("[\u0c00-\u0c7f]", t["te"]) and sorted(re.findall(r"\{\w+\}", t["en"])) == sorted(re.findall(r"\{\w+\}", t["te"])) for t in texts), s["id"]
        assert s["group"] in {"map", "pictures", "people", "numbers", "projects", "problems", "live", "travel"} and s["covers"], s["id"]


def test_families_of_files_make_one_row(made):
    ids = {s["id"] for s in made[2]["sets"]}
    assert {"reach", "safety", "school-sheet", "nearest", "roof", "promises"} <= ids and not any(re.search(r"-\d{3}$", i) for i in ids)
    reach = next(s for s in made[2]["sets"] if s["id"] == "reach"); assert 15000 < reach["coverage"][0]["have"] < reach["coverage"][0]["of"] == made[2]["numbers"]["villages"]


def test_unknown_entries_share_one_row(tmp_path, capsys):
    (tmp_path / "out").mkdir()
    for p in (ROOT / "out").iterdir():
        if p.name != "catalog.json" and p.name != "catalog.d": (tmp_path / "out" / p.name).symlink_to(p)
    (tmp_path / "sources.csv").write_bytes((ROOT / "sources.csv").read_bytes())
    (tmp_path / "out/catalog.d").mkdir(); (tmp_path / "out/catalog.d/new.json").write_text(json.dumps([{"id": "base"}, {"id": "brand-new-502", "sources": ["src:osm", "src:nobody"], "built_at": NOW}, {"id": "brand-new-503", "sources": ["src:osm"]}]))
    t = trust.make(tmp_path / "out", tmp_path / "to", NOW); assert not any(s["id"].startswith("brand-new") for s in t["sets"])
    row = next(s for s in t["sets"] if s["id"] == "not-described"); assert [s["id"] for s in row["sources"]] == ["src:osm"] and row["checked"] is None
    assert row["title"]["en"] == "New today, not yet described: 2 files" and "2" in row["title"]["te"] and "brand" not in json.dumps(row)
    said = capsys.readouterr().out; assert all(f"::warning::catalogue entry brand-new-{n}" in said for n in (502, 503))
    later = trust.make(tmp_path / "out", tmp_path / "to", "2026-12-24T18:00:00Z"); assert next(s for s in later["sets"] if s["id"] == "not-described")["title"]["en"] == "New, not yet described: 2 files"


def test_guard(made, tmp_path, capsys, monkeypatch):
    assert guard.run(made[0]) == 0
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER", "someaccount")
    planted = {"mobile number": "ask " + "9" * 5 + " " + "8" * 5 + " now", "e-mail address": "some.body" + chr(64) + "post.test", "telephone number": "shop 0866" + "-257" + "1234", "name that may not be shown": "Test Naval Base", "name that contradicts the outline of India": "Azad Kashmir",
               "name or account of the owner": "https://someaccount.example/x", "cell that a spreadsheet would run": "=1+1"}
    (tmp_path / "files").mkdir()
    for i, x in enumerate(planted.values()):
        with (tmp_path / f"files/{i}.csv").open("w", encoding="utf-8-sig", newline="") as f: csv.writer(f).writerows([["name_en", *END], [x, "official", "2026", "s", "l"]])
    capsys.readouterr(); assert guard.run(tmp_path) == 1
    said = capsys.readouterr().out
    for i, (kind, x) in enumerate(planted.items()): assert f"files/{i}.csv: {kind}" in said and x not in said


def test_noindex(tmp_path):
    (tmp_path / "v/1").mkdir(parents=True)
    for name, head in {"index.html": '<meta charset="utf-8">', "a.html": '<meta name="robots" content="noindex" />', "b.html": '<meta content="index, follow" name="robots">', "v/1/index.html": "<title>x</title>"}.items():
        (tmp_path / name).write_text(f"<!doctype html><html><head>{head}</head><body>గ్రామం</body></html>", "utf-8")
    for _ in range(2):
        assert finish.finish(tmp_path, False) == 0
        for p in tmp_path.rglob("*.html"): assert len(re.findall("noindex", p.read_text("utf-8"))) == len(re.findall("robots", p.read_text("utf-8"))) == 1
        assert "Disallow: /\n" in (tmp_path / "robots.txt").read_text()
    assert finish.finish(tmp_path, True) == 0
    assert not any("robots" in p.read_text("utf-8") for p in tmp_path.rglob("*.html")) and "Allow: /\n" in (tmp_path / "robots.txt").read_text()
    (tmp_path / "bad.html").write_text("no head"); assert finish.finish(tmp_path, False) == 1


def small_site(to: Path, base: str, public: bool) -> Path:
    """What the build of the app and make_pages.py leave behind, in small."""
    (to / "v/1").mkdir(parents=True); (to / "d/506").mkdir(parents=True); (to / "share").mkdir(); (to / "data/units").mkdir(parents=True); [(to / f).write_bytes(b"\xff\xd8\xffx") for f in ("share/atlas.jpg", "d/506/p.jpg")]
    for f in ("index.html", "about.html", "check.html", "404.html"):
        (to / f).write_text('<!doctype html><html><head><meta charset="utf-8" /><meta name="robots" content="noindex" /><meta property="og:title" content="x" /></head></html>')
    for f in ("v/1", "d/506"):
        (to / f / "index.html").write_text(f'<!DOCTYPE html><html><meta charset=utf-8>{"" if public else "<meta name=robots content=noindex>"}<head><title>గ్రామం</title><link rel=canonical href="{base}/{f}/">'
                                           f'<meta property=og:title content="x"><meta property=og:image content="{base}/d/506/p.jpg"><meta property=og:image:width content=600></head>', "utf-8")
    (to / "data/units/districts.json").write_text(json.dumps({"units": [{"id": "d:506", "name": {"en": "Guntur", "te": "గుంటూరు"}}, {"id": "d:9", "name": {"en": "Without a page"}}]}))
    if public: (to / "sitemap-places.xml").write_text(f"<urlset><url><loc>{base}/v/1/</loc></url></urlset>"); (to / "robots-places.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap-places.xml\n")
    return to


OWN, PREVIEW, WORDS = "https://atlas.example", "https://someaccount.github.io/atlas-data", [b"someaccount"]
every = lambda site: "".join(p.read_text("utf-8", "ignore") for p in site.rglob("*") if p.is_file())


def test_own_address_public(tmp_path):
    s = small_site(tmp_path, OWN, True)
    for _ in range(2):                                                     # twice: the same result
        assert finish.finish(s, True, OWN, WORDS) == 0
        first = (s / "index.html").read_text()
        for tag in (f'property="og:image" content="{OWN}/share/atlas.jpg"', f'property="og:url" content="{OWN}/"', f'rel="canonical" href="{OWN}/"', f'hreflang="te" href="{OWN}/te/"', f'hreflang="x-default" href="{OWN}/"'): assert first.count(tag) == 1, tag
        assert (s / "about.html").read_text().count(f'rel="canonical" href="{OWN}/about.html"') == 1 and "hreflang" not in (s / "about.html").read_text()
    assert {p.relative_to(s).as_posix() for p in s.rglob("*.html") if "noindex" in p.read_text("utf-8")} == finish.HIDDEN
    assert (s / "robots.txt").read_text() == f"User-agent: *\nAllow: /\nSitemap: {OWN}/sitemap.xml\n"
    maps = re.findall("<loc>(.*?)</loc>", (s / "sitemap.xml").read_text()); assert maps == [f"{OWN}/sitemap-pages.xml", f"{OWN}/sitemap-places.xml"]
    for m in maps:                                                         # each address in the lists is a page that may be found
        for u in re.findall("<loc>(.*?)</loc>", (s / m[len(OWN) + 1:]).read_text()):
            f = s / u[len(OWN) + 1:]; f = f / "index.html" if u.endswith("/") else f; assert f.is_file() and "noindex" not in f.read_text("utf-8")
    te, en = ((s / k / "index.html").read_text("utf-8") for k in ("te", "en"))
    assert "గుంటూరు" in te and "Guntur" in en and "Without a page" not in en and "<script" not in te + en
    links = lambda t: re.findall(r'hreflang="[\w-]+" href="https[^"]+"', t); assert links(te) == links(en) == links(first) and len(links(te)) == 3
    for t in (te, en):
        for h in re.findall(r'href="(\.\./[^"#?]*)', t): f = s / "en" / h; assert f.exists() or h.endswith("mark.svg"), h
    assert finish.START["te"]["pages"].keys() == finish.START["en"]["pages"].keys() and len(finish.START["te"]["points"]) == len(finish.START["en"]["points"])


def test_own_address_not_public(tmp_path):
    s = small_site(tmp_path, OWN, True); assert finish.finish(s, True, OWN, WORDS) == 0      # and then switched off again
    assert finish.finish(s, False, OWN, WORDS) == 0
    assert all("noindex" in p.read_text("utf-8") for p in s.rglob("*.html")) and not list(s.glob("sitemap*")) and not (s / "te/index.html").exists() and not (s / "robots-places.txt").exists()
    first = (s / "index.html").read_text(); assert "og:image" in first and "canonical" not in first and "hreflang" not in first      # a link passed on to friends has its picture
    assert (s / "robots.txt").read_text() == "User-agent: *\nDisallow: /\n"


@pytest.mark.parametrize("public", [False, True])
def test_preview_names_no_address(tmp_path, public, capsys):
    s = small_site(tmp_path, PREVIEW, public); assert finish.finish(s, public, PREVIEW, WORDS) == 0
    assert "someaccount" not in every(s) and "og:image" not in every(s) and "og:title" in (s / "v/1/index.html").read_text("utf-8")
    assert ("SITE_PUBLIC is yes" in capsys.readouterr().out) == public and not list(s.glob("sitemap*"))


def test_address():
    assert finish.own_address(OWN) and finish.own_address("https://github.io.example/x")
    assert not any(map(finish.own_address, ("", PREVIEW, "https://A.GitHub.io", "https://a.github.io./x", "https://github.io", "atlas.example")))


def test_account_name_is_found_everywhere(tmp_path, capsys, monkeypatch):
    s = small_site(tmp_path / "own", OWN, False); word = "SomeAccount"
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f: f.writestr("a.csv", word)
    meta = gzip.compress(f"made by {word}".encode()); tile = b"PMTiles\x03" + bytes(16) + (127).to_bytes(8, "little") + len(meta).to_bytes(8, "little"); tile += bytes(127 - len(tile)) + meta
    plant = {"sw.js": word.encode(), "a.js.map": word.encode(), "b.json.gz": gzip.compress(word.encode()), "c.zip": z.getvalue(), "tiles/x.pmtiles/000000": tile, "d.webp": b"\0\xff" + word.encode()}
    (s / "tiles/x.pmtiles").mkdir(parents=True)
    for f, raw in plant.items(): (s / f).write_bytes(raw)
    (s / f"{word}.txt").write_text("x"); (s / "fine.json").write_text('"https://somebody-else.github.io/data"')
    hit, other, _ = finish.names(s, WORDS); assert set(hit) == {*plant, "(a file named so)"} and other == {"fine.json": 1}
    assert finish.finish(s, False, OWN, WORDS) == 1
    said = capsys.readouterr().out; assert "STOP" in said and all(f in said for f in plant) and word.lower() not in said.lower()
    preview = small_site(tmp_path / "preview", PREVIEW, False); (preview / "sw.js").write_text(word)
    assert finish.finish(preview, False, PREVIEW, WORDS) == 0 and "::warning::The account name stands in" in capsys.readouterr().out      # the preview: said, not stopped
    for f in (*plant, f"{word}.txt"): (s / f).unlink()
    assert finish.finish(s, False, OWN, WORDS) == 0 and finish.finish(s, False, OWN, []) == 1      # without the name nobody can say that it is not there
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER", word); assert b"someaccount" in finish.account_words()


def test_pictures_for_messages(tmp_path, capsys):
    s = small_site(tmp_path, OWN, False); assert finish.finish(s, False, OWN, WORDS) == 0
    assert finish.pictures(s, OWN) == (4, {})                               # two pages of the app, two plain pages
    assert finish.pictures(s, "http://atlas.example")[1] == {"on another site": 4}
    f = s / "share/atlas.jpg"
    for raw, kind in ((b"\xff\xd8\xff" + bytes(300_000), "too large"), (b"RIFFxxxxWEBP", "not PNG or JPG")): f.write_bytes(raw); assert finish.pictures(s, OWN)[1] == {kind: 2} and finish.finish(s, False, OWN, WORDS) == 1
    (s / "d/506/p.jpg").unlink(); assert finish.pictures(s, OWN)[1]["missing"] == 2
    (s / "v/1/index.html").write_text('<head><meta property="og:image" content="../p.jpg"></head>'); assert finish.pictures(s, OWN)[1]["no full address"] == 1


def test_all_branches(tmp_path, capsys, monkeypatch):
    def git(*a): subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=x", "-c", "user.email=x@x.invalid", "-c", "commit.gpgsign=false", *a], check=True, capture_output=True)
    def commit(words, **files):
        for k, v in files.items(): (tmp_path / k).write_text(v)
        git("add", "-A"); git("commit", "-q", "-m", words)
    git("init", "-q", "-b", "main"); commit("clean", a="fine"); git("branch", "clean"); commit("first", a="by SomeAccount"); commit("second", a="fine again")
    git("checkout", "-q", "-b", "other"); commit("for someaccount", b="someaccount", someaccount="x"); git("branch", "x/someaccount", "clean")
    head = "refs/heads/"; assert finish.refs(tmp_path, WORDS) == {(head + "main", "older version of a file"): 1, (head + "other", "older version of a file"): 1, (head + "other", "file today"): 1, (head + "other", "words or author of a commit"): 1,
                                                                (head + "other", "name of a file or folder"): 1, ("(a branch named so)", "name of the branch"): 1}
    monkeypatch.setattr(finish, "account_words", lambda repo: WORDS); assert finish.search_refs(tmp_path) == 1
    said = capsys.readouterr().out; assert "someaccount" not in said.lower() and "3 branches and tags" in said


def test_size_stop(tmp_path, capsys):
    assert not finish.too_big(979_000_000) and finish.too_big(980_000_000)
    (tmp_path / "tiles").mkdir()
    with (tmp_path / "tiles/big").open("wb") as f: f.truncate(981_000_000)
    assert finish.finish(tmp_path, False) == 1 and "Nothing is published" in capsys.readouterr().out


def test_unpack(tmp_path):
    def pack(name, *paths):
        with zipfile.ZipFile(tmp_path / name, "w") as z: [z.writestr(p, "x") for p in paths]
        return tmp_path / name
    for i, paths in enumerate((["a/1.webp", "index.json"], ["space/a/1.webp", "space/index.json"], ["data/space/a/1.webp", "data/space/index.json"])):
        d = tmp_path / str(i) / "space"; unpack.unpack(pack("space.zip", *paths), d); assert (d / "a/1.webp").exists() and (d / "index.json").exists()
    for bad in ("../x", "a/../../x", "/etc/x", "C:/x"):
        with pytest.raises(SystemExit): unpack.unpack(pack("space-1.zip", bad), tmp_path / "z")
    assert not (tmp_path / "x").exists()

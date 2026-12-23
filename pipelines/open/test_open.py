import csv, io, json, re, zipfile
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


def test_unknown_entry_gets_a_plain_row(tmp_path, capsys):
    (tmp_path / "out").mkdir()
    for p in (ROOT / "out").iterdir():
        if p.name != "catalog.json" and p.name != "catalog.d": (tmp_path / "out" / p.name).symlink_to(p)
    (tmp_path / "sources.csv").write_bytes((ROOT / "sources.csv").read_bytes())
    (tmp_path / "out/catalog.d").mkdir(); (tmp_path / "out/catalog.d/new.json").write_text(json.dumps([{"id": "brand-new", "sources": ["src:osm", "src:nobody"]}]))
    t = trust.make(tmp_path / "out", tmp_path / "to", NOW)
    row = next(s for s in t["sets"] if s["id"] == "brand-new"); assert [s["id"] for s in row["sources"]] == ["src:osm"] and row["checked"] is None
    assert "::warning::catalogue entry brand-new" in capsys.readouterr().out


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

"""Last step before the site is published: python pipelines/open/finish.py SITE --public no|yes [--base-url https://atlas.example]
Search all branches and tags of a repository for the account name: python pipelines/open/finish.py REPOSITORY --refs      (prints branch, kind and count)

Not public (everything but exactly "yes"): each HTML page asks search engines to stay away, robots.txt too, and nothing is written for them.
Public, on an address of our own: canonical addresses, en/ and te/ (plain start pages without scripts), sitemap.xml, robots.txt.
The picture for messages needs a full address, so it is written here, and only on an address of our own: `github.io` holds the account name
(docs/DECISIONS.md of the app: never written into the site), there every full address of the site is taken out of the pages again.
Then every byte of the site is searched for the account name (a find stops the publication on an own address), and the size: from 980 MB on it stops.
"""
from __future__ import annotations
import argparse, gzip, io, json, os, re, subprocess, sys, zipfile, zlib
from collections import Counter
from html import escape, unescape
from pathlib import Path
from urllib.parse import urlsplit
ROOT = Path(__file__).resolve().parents[2]
LIMIT = 980
ROBOTS = re.compile(r"""[ \t]*<meta\b(?=[^>]*\bname\s*=\s*["']?robots\b)[^>]*>[ \t]*\n?""", re.I)
HEAD = re.compile(r"<head\b[^>]*>", re.I)
CHARSET = re.compile(r"<meta\b[^>]*\bcharset\b[^>]*>", re.I)
TAG = '<meta name="robots" content="noindex">'
HIDDEN = {"404.html", "check.html"}              # never for search engines: the error page and the phone check
CARD = "share/atlas.jpg"                         # 1200 x 630, in app/public
CARD_ALT = "The Godavari delta in Bharat Atlas, a map drawn from open data"
# What names a full address in the head of a page: canonical, other languages, og:url, og:image and its size.
ADDRESSES = re.compile(r"""[ \t]*<(?:link\b(?=[^>]*\brel\s*=\s*["']?(?:canonical|alternate)\b)|meta\b(?=[^>]*\bproperty\s*=\s*["']?og:(?:url|image)\b))[^>]*>[ \t]*\n?""", re.I)
IMAGE = re.compile(r"""<meta\b(?=[^>]*\bproperty\s*=\s*["']?og:image["'\s])[^>]*\bcontent\s*=\s*["']?([^"'\s>]*)""", re.I)
IMAGE_LIMIT = 300_000                            # WhatsApp leaves out larger pictures
OTHER_IO = re.compile(rb"[a-z0-9-]+\.github\.io", re.I)

STYLE = (":root{color-scheme:light dark}body{margin:0 auto;padding:24px 16px 48px;max-width:42rem;font:18px/1.6 system-ui,'Noto Sans Telugu',sans-serif}h1{line-height:1.25}"
         "a{color:light-dark(#0b5d77,#83c9dd)}li{margin:6px 0}.b{display:inline-block;padding:10px 18px;border:1px solid;font-weight:600}")
START = {
    "en": dict(other="te", other_name="తెలుగు", locale="en_IN", title="Bharat Atlas: India in 3D, Andhra Pradesh in depth", h1="Bharat Atlas",
               line="India in 3D, with Andhra Pradesh in depth: people, projects, problems, live events and plans, each with its source. Independent, not a government site.",
               open="Open the 3D map", what="What you find here",
               points=["Every village, mandal, district and town of Andhra Pradesh has a page; numbers carry date and source, and a missing number is said to be missing.",
                       "Large projects: announced, approved, under construction and operating are kept apart.",
                       "Weather, air, rivers, sea and official warnings, as long as they are fresh.",
                       "What we do not know: the page “How sure are we” lists it."],
               districts="Districts of Andhra Pradesh", every="All districts, mandals and villages", more="Read on",
               pages={"about.html": "About this atlas", "sure.html": "How sure are we", "downloads.html": "Take it with you: tables and outlines", "privacy.html": "Privacy"},
               end="An independent, non-commercial project, not a government site. Warnings can be late or missing: in danger follow the official services and call 112."),
    "te": dict(other="en", other_name="English", locale="te_IN", title="భారత్ అట్లాస్: 3Dలో భారతదేశం, వివరంగా ఆంధ్రప్రదేశ్", h1="భారత్ అట్లాస్",
               line="3Dలో భారతదేశం, వివరంగా ఆంధ్రప్రదేశ్: జనాభా, ప్రాజెక్టులు, సమస్యలు, తాజా సమాచారం, ప్రణాళికలు, అన్నీ ఆధారాలతో. ఇది స్వతంత్ర ప్రాజెక్టు, ప్రభుత్వ సైట్ కాదు.",
               open="3D మ్యాప్ తెరవండి", what="ఇక్కడ ఏముంది",
               points=["ఆంధ్రప్రదేశ్‌లోని ప్రతి గ్రామం, మండలం, జిల్లా, పట్టణానికి ఒక పేజీ ఉంది; సంఖ్యలకు తేదీ, ఆధారం ఉంటాయి, సంఖ్య లేకపోతే లేదని చెబుతాం.",
                       "పెద్ద ప్రాజెక్టులు: ప్రకటించినవి, ఆమోదించినవి, నిర్మాణంలో ఉన్నవి, పనిచేస్తున్నవి వేర్వేరుగా చూపిస్తాం.",
                       "వాతావరణం, గాలి, నదులు, సముద్రం, ప్రభుత్వ హెచ్చరికలు: తాజాగా ఉన్నంత వరకే.",
                       "మాకు తెలియనివి కూడా: “ఎంతవరకు నమ్మవచ్చు” పేజీలో జాబితా ఉంది."],
               districts="ఆంధ్రప్రదేశ్ జిల్లాలు", every="అన్ని జిల్లాలు, మండలాలు, గ్రామాలు", more="ఇంకా చదవండి",
               pages={"about.html": "ఈ అట్లాస్ గురించి", "sure.html": "ఎంతవరకు నమ్మవచ్చు", "downloads.html": "సమాచారం డౌన్‌లోడ్", "privacy.html": "గోప్యత"},
               end="ఇది స్వతంత్ర ప్రాజెక్టు, లాభం కోసం కాదు, ప్రభుత్వ సైట్ కాదు. హెచ్చరికలు ఆలస్యం కావచ్చు లేదా రాకపోవచ్చు: ప్రమాదంలో ఉంటే ప్రభుత్వ అధికారుల సూచనలే పాటించండి; 112కి ఫోన్ చేయండి."),
}


def own_address(base: str) -> bool:
    """An address that may stand in the pages: known, and not the preview."""
    host = (urlsplit(base).hostname or "").rstrip(".")
    return bool(host) and host != "github.io" and not host.endswith(".github.io")


def page(text: str, public: bool) -> str | None:
    """The page with the right mark, None if there is no place for it."""
    found = ROBOTS.findall(text)
    if public: return ROBOTS.sub("", text) if any("noindex" in f.lower() for f in found) else text
    if len(found) == 1 and re.search(r"""content\s*=\s*["']?noindex\b""", found[0], re.I): return text
    text = ROBOTS.sub("", text); h = HEAD.search(text)
    if not h: return None
    c = CHARSET.search(text, h.end(), h.end() + 1000); at = c.end() if c else h.end()
    return f"{text[:at]}\n{TAG}{text[at:]}"


def languages(base: str) -> str:
    return "".join(f'<link rel="alternate" hreflang="{k}" href="{base}/{v}">\n' for k, v in (("en", "en/"), ("te", "te/"), ("x-default", "")))


def card(base: str) -> str:
    return (f'<meta property="og:image" content="{base}/{CARD}">\n<meta property="og:image:type" content="image/jpeg">\n<meta property="og:image:width" content="1200">\n'
            f'<meta property="og:image:height" content="630">\n<meta property="og:image:alt" content="{CARD_ALT}">\n')


def addressed(text: str, name: str, base: str, public: bool, picture: bool) -> str:
    """A page of the app (at the top of the site) with its own address and the picture for messages."""
    text = ADDRESSES.sub("", text); h = HEAD.search(text)
    if not h: return text
    c = CHARSET.search(text, h.end(), h.end() + 1000); at = c.end() if c else h.end()
    here = f"{base}/{'' if name == 'index.html' else name}"
    more = f'<meta property="og:url" content="{here}">\n' + (card(base) if picture else "")
    if public: more += f'<link rel="canonical" href="{here}">\n' + (languages(base) if name == "index.html" else "")
    return f"{text[:at]}\n{more.rstrip()}{text[at:]}"


def pages(site: Path, public: bool, base: str = "") -> tuple[int, list[str]]:
    n, bad = 0, []
    own, link, picture = own_address(base), escape(base.rstrip("/")), (site / CARD).is_file()
    for p in sorted(q for q in site.rglob("*") if q.suffix.lower() in (".html", ".htm") and q.is_file()):
        n += 1; old = p.read_bytes().decode("utf-8"); rel = p.relative_to(site).as_posix()
        new = page(old, public and rel not in HIDDEN)
        if new is None: bad.append(rel); continue
        if own and "/" not in rel and rel not in HIDDEN: new = addressed(new, rel, link, public, picture)
        # The preview: no page may carry its address. Plain pages lose their picture for messages there; on an own address they keep it.
        if base and not own and any(".github.io" in m.lower() for m in ADDRESSES.findall(new)): new = ADDRESSES.sub("", new)
        if new != old: p.write_bytes(new.encode("utf-8"))
    return n, bad


def pictures(site: Path, base: str) -> tuple[int, Counter]:
    """Each picture for messages: full address on this site, there, PNG or JPG, below the limit."""
    known, bad, n = {}, Counter(), 0
    for p in site.rglob("*.html"):
        for url in IMAGE.findall(p.read_text("utf-8")):
            n += 1
            if url not in known:
                here = unescape(url); f = site / here[len(base.rstrip("/")) + 1:]
                if not here.startswith(("https://", "http://")): known[url] = "no full address"
                elif not here.startswith(base.rstrip("/") + "/"): known[url] = "on another site"
                elif not f.is_file(): known[url] = "missing"
                else:
                    raw = f.read_bytes()
                    known[url] = "not PNG or JPG" if not raw.startswith((b"\x89PNG\r\n", b"\xff\xd8\xff")) else "too large" if len(raw) >= IMAGE_LIMIT else "address without https" if here.startswith("http://") else ""
            if known[url]: bad[known[url]] += 1
    return n, bad


def start_page(site: Path, lang: str, base: str) -> str:
    """The first page in one language, readable without scripts."""
    w, e = START[lang], escape
    units = site / "data/units/districts.json"
    rows = json.loads(units.read_text("utf-8"))["units"] if units.is_file() else []
    named = sorted(((u["name"].get(lang) or u["name"]["en"], u["id"].split(":")[1]) for u in rows), key=lambda x: x[0])
    links = "".join(f'<li><a href="../d/{e(code)}/">{e(name)}</a>\n' for name, code in named if (site / "d" / code / "index.html").is_file())
    if links: links = f"<h2>{w['districts']}</h2>\n<ul>\n{links}</ul>\n"
    every = f'<p><a href="../places/">{w["every"]}</a>\n' if (site / "places/index.html").is_file() else ""
    more = "".join(f'<li><a href="../{f}?lang={lang}">{e(t)}</a>\n' for f, t in w["pages"].items() if (site / f).is_file())
    return (f'<!doctype html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{e(w["title"])}</title>\n'
            f'<meta name="description" content="{e(w["line"])}">\n<link rel="canonical" href="{base}/{lang}/">\n{languages(base)}'
            f'<meta property="og:type" content="website">\n<meta property="og:site_name" content="Bharat Atlas">\n<meta property="og:title" content="{e(w["title"])}">\n<meta property="og:description" content="{e(w["line"])}">\n'
            f'<meta property="og:locale" content="{w["locale"]}">\n<meta property="og:locale:alternate" content="{START[w["other"]]["locale"]}">\n<meta property="og:url" content="{base}/{lang}/">\n'
            f'{card(base) if (site / CARD).is_file() else ""}<meta name="twitter:card" content="summary_large_image">\n<link rel="icon" href="../icons/mark.svg" type="image/svg+xml">\n<style>{STYLE}</style>\n</head>\n<body>\n'
            f'<p><a href="../{w["other"]}/" lang="{w["other"]}" hreflang="{w["other"]}">{w["other_name"]}</a>\n<h1>{e(w["h1"])}</h1>\n<p>{e(w["line"])}\n<p><a class="b" href="../#lang={lang}">{e(w["open"])}</a>\n'
            f'<h2>{e(w["what"])}</h2>\n<ul>\n{"".join(f"<li>{e(x)}{chr(10)}" for x in w["points"])}</ul>\n{links}{every}<h2>{e(w["more"])}</h2>\n<ul>\n{more}</ul>\n<p>{e(w["end"])}\n</body>\n</html>\n')


def for_search_engines(site: Path, base: str) -> None:
    """en/, te/ and the list of all pages. Only for a public site on an address of our own."""
    base = escape(base.rstrip("/"))
    for lang in START:
        (site / lang).mkdir(exist_ok=True); (site / lang / "index.html").write_text(start_page(site, lang, base), "utf-8")
    form = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
    top = [f"{base}/", f"{base}/en/", f"{base}/te/"] + [f"{base}/{p.name}" for p in sorted(site.glob("*.html")) if p.name not in HIDDEN | {"index.html"}]
    (site / "sitemap-pages.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset {form}>\n' + "".join(f"<url><loc>{u}</loc></url>\n" for u in top) + "</urlset>\n", "utf-8")
    maps = [m for m in ("sitemap-pages.xml", "sitemap-places.xml") if (site / m).is_file()]      # the second one is written by pipelines/pages
    (site / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex {form}>\n' + "".join(f"<sitemap><loc>{base}/{m}</loc></sitemap>\n" for m in maps) + "</sitemapindex>\n", "utf-8")


# ---- the account name ----
def account_words(repo: Path = ROOT) -> list[bytes]:
    """The account name, taken from the machine at run time. It stands in no file."""
    sys.path[:0] = [p for p in (str(ROOT), str(ROOT / "tools")) if p not in sys.path]
    from check_privacy import owner_words
    found = owner_words([repo])
    return [re.sub(r"\\(.)", r"\1", w).lower().encode() for w in found.pattern.split("|")] if found else []


def layers(raw: bytes, depth: int = 0):
    """The bytes themselves and what is packed in them: gzip, zip, the description inside a tile file."""
    yield raw
    if depth > 2: return
    try:
        if raw[:2] == b"\x1f\x8b": yield from layers(gzip.decompress(raw), depth + 1)
        elif raw[:4] == b"PK\x03\x04":
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                for i in z.infolist(): yield i.filename.encode(); yield from layers(z.read(i), depth + 1)
        elif raw[:7] == b"PMTiles":
            at, size = (int.from_bytes(raw[k:k + 8], "little") for k in (24, 32)); yield from layers(raw[at:at + size], depth + 1)
    except (OSError, EOFError, zlib.error, zipfile.BadZipFile, RuntimeError, NotImplementedError): return      # not a whole packed file: its bytes were searched


def names(site: Path, words: list[bytes]) -> tuple[Counter, Counter, int]:
    """Files with the account name; files with other addresses at github.io (sources of others, allowed); bytes read. Never prints what it found."""
    hit, other, size = Counter(), Counter(), 0
    for folder, _, files in os.walk(site, followlinks=True):
        for f in files:
            p = Path(folder, f); rel = p.relative_to(site).as_posix(); raw = p.read_bytes(); size += len(raw)
            if any(w in rel.lower().encode() for w in words): rel = "(a file named so)"; hit[rel] += 1
            for part in layers(raw):
                low = part.lower()
                if n := max((low.count(w) for w in words), default=0): hit[rel] += n
                if b".github.io" in low: other[rel] += sum(not any(w in m for w in words) for m in OTHER_IO.findall(low))
    return hit, +other, size


def refs(repo: Path, words: list[bytes]) -> Counter:
    """(branch or tag, kind) -> count, over every version of every file that a branch or tag reaches. Neither the find nor the file is named."""
    def git(*a: str) -> bytes: return subprocess.run(["git", "-C", str(repo), *a], check=True, stdout=subprocess.PIPE).stdout
    has = lambda raw: any(w in raw.lower() for w in words)
    count, found, reach = Counter(), {}, {}
    for ref in git("for-each-ref", "--format=%(refname)").decode().split():
        now = {line.split(b"\t")[0].split()[2].decode(): line.split(b"\t", 1)[1] for line in git("ls-tree", "-r", "-z", ref).split(b"\0") if b" blob " in line}
        rows = [line.partition(b" ") for line in git("rev-list", "--objects", ref).splitlines()]
        reach[ref] = (now, {a.decode() for a, _, _ in rows}, {c for a, _, c in rows if c})
    every = sorted({x for _, all_, _ in reach.values() for x in all_})
    feed = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for sha in every:
        feed.stdin.write(sha.encode() + b"\n"); feed.stdin.flush()
        kind, size = feed.stdout.readline().split()[1:3]; raw = feed.stdout.read(int(size)); feed.stdout.read(1)
        if kind in (b"blob", b"commit", b"tag") and any(has(x) for x in layers(raw)): found[sha] = kind.decode()
    feed.stdin.close(); feed.wait()
    for ref, (now, all_, paths) in reach.items():
        name = "(a branch named so)" if has(ref.encode()) else ref
        for sha in all_ & found.keys(): count[name, "file today" if sha in now else {"blob": "older version of a file", "tag": "words of a tag"}.get(found[sha], "words or author of a commit")] += 1
        if n := sum(map(has, paths)): count[name, "name of a file or folder"] += n
        if name != ref: count[name, "name of the branch"] += 1
    return count


def search_refs(repo: Path) -> int:
    words = account_words(repo)
    if not words: print("STOP  the account name is not known here"); return 1
    found = refs(repo, words)
    if subprocess.run(["git", "-C", str(repo), "rev-parse", "--is-shallow-repository"], capture_output=True, text=True).stdout.strip() == "true": print("Note: a shallow copy, older versions were not searched. First: git fetch --unshallow")
    for (ref, kind), n in sorted(found.items()): print(f"{ref}: {kind} ({n}x)")
    print(f"{len({r for r, _ in found})} branches and tags with the account name")
    return 1 if found else 0


def sizes(site: Path) -> Counter:
    c = Counter()
    for folder, _, files in os.walk(site, followlinks=True):
        top = Path(folder).relative_to(site).parts
        for f in files: c[top[0] + "/" if top else "(pages at the top)"] += os.path.getsize(os.path.join(folder, f))
    return c


def too_big(total: int) -> bool:
    return max(total / 1e6, total / 2**20) >= LIMIT


def finish(site: Path, public: bool, base: str = "", words: list[bytes] | None = None) -> int:
    own = own_address(base); extra = ("en/index.html", "te/index.html", "sitemap.xml", "sitemap-pages.xml")
    for f in extra: (site / f).unlink(missing_ok=True)            # a second run starts clean
    if public and own: for_search_engines(site, base)
    n, bad = pages(site, public, base)
    places = site / "robots-places.txt"          # written by pipelines/pages with the address of its sitemap
    allow = places.read_text("utf-8") if places.is_file() else "User-agent: *\nAllow: /\n"
    if base:                                     # with a known address robots.txt names our own list, which holds the one of the places
        allow = "User-agent: *\nAllow: /\n" + (f"Sitemap: {base.rstrip('/')}/sitemap.xml\n" if own else "")
        places.unlink(missing_ok=True)
        if not (public and own): (site / "sitemap-places.xml").unlink(missing_ok=True)
    (site / "robots.txt").write_text(allow if public else "User-agent: *\nDisallow: /\n", "utf-8")
    c = sizes(site); total = sum(c.values())
    lines = ["### The site", "", f"Search engines: **{'allowed' if public else 'kept away'}**, {n} HTML pages.", "", "| Folder | MB |", "|---|---:|", *(f"| {k} | {v / 1e6:.1f} |" for k, v in c.most_common()), f"| **all, limit {LIMIT}** | **{total / 1e6:.1f}** |", ""]
    stop, warn = [], []
    if bad: stop.append(f"{len(bad)} HTML pages have no head, so search engines cannot be kept away. First: {bad[0]}")
    if too_big(total): stop.append(f"The site has {total / 1e6:.0f} MB ({total / 2**20:.0f} MiB). GitHub Pages takes 1 GB, our limit is {LIMIT} MB. Nothing is published. Make the largest folder smaller: {c.most_common(1)[0][0]}")
    if base:
        words = account_words() if words is None else words
        hit, other, size = names(site, words)
        lines += [f"Account name: {size / 1e6:.0f} MB searched, **{len(hit)} files with it**; {len(other)} files with other addresses at github.io (sources of others).", ""]
        say = stop if own else warn
        if not words: say.append("The account name is not known here, so the site could not be searched for it.")
        if hit: say.append(f"The account name stands in {len(hit)} files: {', '.join(f'{k} ({v}x)' for k, v in hit.most_common(12))}")
        n, wrong = pictures(site, base); lines += [f"Pictures for messages: {n} pages name one.", ""]
        for kind, k in wrong.items(): (warn if kind == "address without https" else stop).append(f"{k} pages name a picture for messages that does not work: {kind}")
        if public and not own: warn.append("SITE_PUBLIC is yes, but the address holds the account name: no address, no sitemap and no picture for messages is written. Set the own domain first (docs/LAUNCH.md).")
        if own and not base.startswith("https://"): warn.append("The address begins with http://. Switch on \"Enforce HTTPS\" in the settings of Pages and publish again, else search engines learn the wrong address.")
    lines += [f"**STOP: {s}**" for s in stop] + [f"**Warning: {s}**" for s in warn]
    print("\n".join(lines)); [print(f"::error::{s}") for s in stop]; [print(f"::warning::{s}") for s in warn]
    if s := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(s, "a", encoding="utf-8") as f: f.write("\n".join(lines) + "\n")
    return 1 if stop else 0


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("site", type=Path); a.add_argument("--public", default="no"); a.add_argument("--base-url", default=""); a.add_argument("--refs", action="store_true"); o = a.parse_args()
    if o.refs: sys.exit(search_refs(o.site))
    if o.base_url and not re.match(r"https?://[^\s\"'<>]+$", o.base_url): a.error("--base-url must start with http:// or https://")
    sys.exit(finish(o.site, o.public == "yes", o.base_url))

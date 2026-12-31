"""Collects what a model maker needs to look at: size lines of the Wikipedia page and some pictures with free licences from Wikimedia Commons (with the address of the file page).
One request at a time with a pause. Everything passes the no-label filter. Nothing here is published with the app.
python -m pipelines.landmarks.refs CANDIDATES.json OUT      [{id, wiki: [titles], files: [[title, path below commons/]]}]"""
import hashlib, html, json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from pipelines.common.no_label import NoLabel

rules = NoLabel(); bad = re.compile(r"sailor|soldier|armed forces|defen[cs]e|command\b|missile|warship|garrison|naval|navy", re.I)
cands = json.load(open(sys.argv[1])); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
only = [x for x in os.environ.get("ONLY", "").split("|") if x]
if only: cands = [c for c in cands if c["id"] in only]
SIZE = re.compile(r"\b\d[\d.,]*\s*(?:-|to)?\s*(?:m\b|met(?:er|re)s?|ft\b|feet|foot|storey|stor(?:y|ies)|tier|floor|inch|km\b|acres?|gates?|spans?|pillars?|steps?|caves?)|built|constructed|opened|centur|height|tall\b", re.I)


def get(url, pause):
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bharat-atlas-reader/0.2"}), timeout=40) as r: b = r.read(8_000_000)
            time.sleep(pause); return b
        except urllib.error.HTTPError as e:
            w = e.headers.get("Retry-After") or ""; print("again", e.code, "Retry-After", w, url[-70:], flush=True)
            if e.code in (400, 404): time.sleep(pause); return None
            time.sleep(int(w) + 1 if w.isdigit() and int(w) < 200 else 25)
        except Exception as e:  # noqa: BLE001
            print("again", type(e).__name__, flush=True); time.sleep(4)
    return None


def hand(): subprocess.run(["bash", "pipelines/common/handover.sh", str(out), f"try/{os.environ['NAME']}"], check=False, stdout=subprocess.DEVNULL)


plain = bool(os.environ.get("PLAIN"))  # a public hand-over with nothing but numbered pictures and the camera's place: no texts, titles or addresses
for n, c in enumerate(cands):
    if plain: c = {**c, "wiki": []}
    d = out / c["id"]; d.mkdir(exist_ok=True); lines, credit = [], []
    for t in c.get("wiki", []):
        u = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(t.replace(" ", "_")); b = get(u, 1)
        if not b: lines.append(f"## no page: {t}"); continue
        b = b.decode("utf-8", "replace"); lines.append(f"## {t}  {u}")
        b = re.sub(r"(?s)<(style|script|sup)[^>]*>.*?</\1>", "", b)
        parts = [re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", x))).strip() for x in re.findall(r"(?s)<tr[^>]*>.*?</tr>|<p[^>]*>.*?</p>|<li>.*?</li>", b)]
        k = 0
        for x in (y for q in parts for y in re.split(r"(?<=[.!?])\s+", q)):
            if len(x) < 12 or not rules.name_ok(x) or bad.search(x): continue
            k += 1
            if (k < 12 or SIZE.search(x)) and len(lines) < 80: lines.append(x[:400])
    if not plain: (d / "wiki.txt").write_text("\n".join(lines) + "\n", "utf-8")
    files = [f for f in c.get("files", [])]
    for cat in c.get("cats", []):  # a category that was not walked before
        b = (get("https://commons.wikimedia.org/wiki/Category:" + urllib.parse.quote(cat.replace(" ", "_")), 1) or b"").decode("utf-8", "replace")
        for m in re.finditer(r'/commons/thumb/([0-9a-f]/[0-9a-f]{2}/([^/"?]+))/', b.split('id="mw-category-media"')[-1]):
            t = urllib.parse.unquote(html.unescape(m[2])).replace("_", " ")
            if t not in [f[0] for f in files] and not re.search("inscription|interior|inside", t, re.I): files.append([t, html.unescape(m[1])])
    for t, path in files[:5]:
        if not rules.name_ok(t) or bad.search(t): continue
        if not path: q = t.replace(" ", "_"); h = hashlib.md5(q.encode()).hexdigest(); path = f"{h[0]}/{h[:2]}/{urllib.parse.quote(q)}"
        name = path.split("/")[-1]; row = {"title": t, "page": "https://commons.wikimedia.org/wiki/File:" + name}
        h = (get(row["page"], 1) or b"").decode("utf-8", "replace")
        # the previews the page itself links; the one next to 960 pixels wide
        sizes = {int(m[2]): html.unescape(m[1]) for m in re.finditer(r'((?:https:)?//thumb\.wikimedia\.org/wikipedia/commons/thumb/' + re.escape(path) + r'/(\d+)px-[^"\s,<>]+)', h)}
        if not sizes: print("no preview", t[:60], flush=True); continue
        u = sizes[min(sizes, key=lambda w: abs(w - 960))]; b = get(("https:" if u[0] == "/" else "") + u, 1)
        if not b: continue
        row["file"] = f = f"{len(credit):02d}.jpg"; (d / f).write_bytes(b); credit.append(row)
        g = re.search(r'class="geo"[^>]*>\s*(-?[\d.]+)\s*;\s*(-?[\d.]+)', h) or re.search(r'data-lat="(-?[\d.]+)"[^>]*data-lon="(-?[\d.]+)"', h)
        if g: row["camera"] = [float(g[2]), float(g[1])]
        x = re.search(r'(?s)<td class="description">(.*?)</td>', h)
        if x: x = re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", x[1]))).strip()[:300]
        if x and rules.name_ok(x) and not bad.search(x): row["text"] = x
    if plain: credit = [{k: r[k] for k in ("file", "camera") if k in r} for r in credit]
    (d / "pictures.json").write_text(json.dumps(credit, ensure_ascii=False, indent=0), "utf-8"); print(c["id"], len(lines), len(credit), flush=True)
    if n % 8 == 7: hand()
hand()

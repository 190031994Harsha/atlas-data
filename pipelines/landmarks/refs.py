"""Collects what a model maker needs to look at: size lines of the Wikipedia page and some pictures with free licences from Wikimedia Commons (with the address of the file page).
One request at a time with a pause. Everything passes the no-label filter. Nothing here is published with the app.
python -m pipelines.landmarks.refs CANDIDATES.json OUT      [{id, wiki: [titles], files: [[title, path below commons/]]}]"""
import html, json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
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


for n, c in enumerate(cands):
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
    (d / "wiki.txt").write_text("\n".join(lines) + "\n", "utf-8")
    for t, path in c.get("files", [])[:9]:
        if not rules.name_ok(t) or bad.search(t): continue
        name = path.split("/")[-1]; b = get(f"https://upload.wikimedia.org/wikipedia/commons/thumb/{path}/960px-{name}", 0.7) or get(f"https://upload.wikimedia.org/wikipedia/commons/{path}", 0.7)
        if not b: continue
        f = f"{len(credit):02d}.jpg"; (d / f).write_bytes(b); credit.append({"file": f, "title": t, "page": "https://commons.wikimedia.org/wiki/File:" + name})
    (d / "pictures.json").write_text(json.dumps(credit, ensure_ascii=False, indent=0), "utf-8"); print(c["id"], len(lines), len(credit), flush=True)
    if n % 12 == 11: hand()
hand()

"""Walks the category pages of Wikimedia Commons (ordinary pages, one at a time with a pause) and lists files with their small picture addresses. Everything passes the no-label filter.
python -m pipelines.landmarks.tree TREE.json OUT      TREE: {start: [...], stop: regex, pages: n}"""
import html, json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from collections import deque
from pathlib import Path
from pipelines.common.no_label import NoLabel

rules = NoLabel(); bad = re.compile(r"sailor|soldier|armed forces|defen[cs]e|command\b|missile|warship|garrison|naval|navy", re.I)
job = json.load(open(sys.argv[1])); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True); stop = re.compile(job["stop"], re.I)
began = time.time(); wait429 = 0


def page(url):
    global wait429
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bharat-atlas-reader/0.2"}), timeout=40) as r: b = r.read().decode("utf-8", "replace")
            time.sleep(1); return b
        except urllib.error.HTTPError as e:
            if e.code == 404: time.sleep(1); return ""
            w = e.headers.get("Retry-After") or ""; wait429 += 1; print("again", e.code, "Retry-After", w, url[-60:], flush=True); time.sleep(int(w) + 1 if w.isdigit() and int(w) < 200 else 25)
        except Exception as e:  # noqa: BLE001
            print("again", type(e).__name__, flush=True); time.sleep(4)
    return ""


PHONE = re.compile(r"(?<!\d)(?:\+?91[-_ ]?)?[6-9]\d{4}[-_ ]?\d{5}(?!\d)|@")  # private details in titles


only = re.compile(job['only'], re.I) if job.get('only') else None  # hand over nothing else


def fine(t): return rules.name_ok(t) and not bad.search(t) and not PHONE.search(t)
def save():
    (out / "tree.json").write_text(json.dumps(tree, ensure_ascii=False, indent=0), "utf-8")
    subprocess.run(["bash", "pipelines/common/handover.sh", str(out), f"try/{os.environ['NAME']}"], check=False, stdout=subprocess.DEVNULL)


tree, line, seen, n = {}, deque((s, 0) for s in job["start"]), set(job["start"]), 0
while line and n < job["pages"] and time.time() - began < 1500:
    c, depth = line.popleft(); n += 1
    url = "https://commons.wikimedia.org/wiki/Category:" + urllib.parse.quote(c.replace(" ", "_")); files, subs = [], []
    for part in range(4):
        b = page(url)
        for m in re.finditer(r'href="/wiki/Category:([^"#?]+)"[^>]*title="Category:', b.split('id="mw-subcategories"')[-1].split('id="mw-category-media"')[0] if 'id="mw-subcategories"' in b else ""): subs.append(html.unescape(urllib.parse.unquote(m[1])).replace("_", " "))
        g = b.split('id="mw-category-media"')[-1] if 'id="mw-category-media"' in b else ""
        got = set()
        for m in re.finditer(r'/commons/thumb/([0-9a-f]/[0-9a-f]{2}/([^/"?]+))/', g or b):
            f = urllib.parse.unquote(html.unescape(m[2])).replace("_", " ")
            if f not in got and fine(f) and (not only or only.search(f)): got.add(f); files.append([f, html.unescape(m[1])])
        if n == 3: i = b.find("gallerybox"); print("sample", b[i:i + 700].replace("\n", " "), flush=True)
        nx = re.search(r'href="(/w/index\.php\?title=Category:[^"]+filefrom=[^"]+)"', g)
        if not nx or True: break
    if not fine(c): continue
    tree[c] = {"files": files, "subs": subs, "depth": depth}
    for s in subs:
        if s not in seen and depth < job.get("depth", 5) and fine(s) and not stop.search(s): seen.add(s); line.append((s, depth + 1))
    if n % 20 == 0: print(round(time.time() - began), n, len(line), "waits", wait429, flush=True)
    if n in (25, 60) or n % 120 == 0: save()
save(); print("pages", n, "left", len(line))

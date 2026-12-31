"""Uses the built site like a stranger with a cheap phone: levels 0 and 1, slow network, Telugu, keyboard only, less motion.

    python tools/check_site.py SITE_FOLDER_OR_ADDRESS [--out REPORT_FOLDER] [--offline]       needs: playwright (Python) and a Chromium

SITE_FOLDER is the built app with data/ and tiles/ inside, as the workflow `pages` puts it together. --offline: this machine cannot
reach the map servers; errors of refused outside addresses are then not counted. CHROME_PATH names a browser, else Playwright's own.
"""
from __future__ import annotations
import argparse, functools, gzip, os, re, sys, threading, time
from collections import Counter
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_common as cc

FIRST_LOAD = 1_500_000        # plan: without tiles and pictures
SLOW = {"offline": False, "latency": 170, "downloadThroughput": 4_000_000 / 8, "uploadThroughput": 1_000_000 / 8}
KNOWN_HOSTS = {  # everything else is reported, so that nobody adds a tracker or a foreign map unseen
    "gibs.earthdata.nasa.gov", "tiles.maps.eox.at", "tiles.mapterhorn.com", "protomaps.github.io", "raw.githubusercontent.com", "api.open-meteo.com",
    "air-quality-api.open-meteo.com", "marine-api.open-meteo.com", "flood-api.open-meteo.com", "tilecache.rainviewer.com", "api.rainviewer.com",
    "valhalla1.openstreetmap.de", "ibasemaps-api.arcgis.com", "static.arcgis.com"}
LATIN_OK = re.compile(r"(?i)openstreetmap|maplibre|nasa|gibs|sentinel|copernicus|\beox\b|mapterhorn|english|worldpop|overture|google|protomaps|open-meteo|contributors|https?:|\bCC\b|\bBY\b|\bODbL\b")
VISIBLE = """() => { const out = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const n = w.currentNode, e = n.parentElement; if (!e || !n.data.trim() || e.closest('script,style,.maplibregl-ctrl-attrib')) continue;
    const r = e.getBoundingClientRect(), s = getComputedStyle(e); if (r.width && r.height && s.visibility !== 'hidden' && s.opacity !== '0') out.push(n.data.trim()); } return out; }"""
CONTROLS = """() => [...document.querySelectorAll('button,a[href],input,select,textarea,summary,[role=button],[tabindex]:not([tabindex="-1"])')].filter(e => { const r = e.getBoundingClientRect(); return r.width && r.height && getComputedStyle(e).visibility !== 'hidden' && !e.closest('.maplibregl-ctrl-attrib'); })
  .map(e => { const r = e.getBoundingClientRect(); return { w: r.width, h: r.height, tag: e.tagName, type: e.type || '', left: r.left, right: r.right, name: (e.getAttribute('aria-label') || e.getAttribute('title') || e.labels?.[0]?.innerText || e.innerText || e.getAttribute('aria-labelledby') || '').trim() }; })"""
FOCUS = """() => { const e = document.activeElement; if (!e || e === document.body) return null; const s = getComputedStyle(e), r = e.getBoundingClientRect();
  if (!e.dataset.checkNo) e.dataset.checkNo = String(window.__no = (window.__no || 0) + 1);
  return { no: e.dataset.checkNo, tag: e.tagName, canvas: e.tagName === 'CANVAS', shown: (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== 'none', seen: r.width > 0 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth }; }"""


class Files(SimpleHTTPRequestHandler):
    """A quiet file server that answers range requests, as GitHub Pages does."""
    def log_message(self, *a): pass

    def do_GET(self):
        m = re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range", ""))
        p = Path(self.translate_path(self.path))
        if not m and p.is_dir():
            p = p / "index.html"
        if not m and p.is_file() and p.suffix in {".html", ".js", ".mjs", ".css", ".json", ".geojson", ".svg"} and "gzip" in self.headers.get("Accept-Encoding", ""):
            body = gzip.compress(p.read_bytes(), 6)          # as the real host does; otherwise the sizes would be three times too big
            self.send_response(200); self.send_header("Content-Type", self.guess_type(str(p))); self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            return
        if not m or not p.is_file():
            return super().do_GET()
        size = p.stat().st_size; a = int(m[1]); b = min(int(m[2]) if m[2] else size - 1, size - 1)
        if a > b:
            return self.send_error(416)
        self.send_response(206); self.send_header("Content-Type", self.guess_type(str(p))); self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.send_header("Content-Length", str(b - a + 1)); self.end_headers()
        with p.open("rb") as f:
            f.seek(a); self.wfile.write(f.read(b - a + 1))


def serve(folder: Path) -> str:
    s = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Files, directory=str(folder)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_port}/"


class Visit:
    def __init__(self, browser, base: str, query: str, offline: bool, width=360, height=740, slow=False, dark=False, still=False, lang="en-IN", wait=True):
        self.ctx = browser.new_context(viewport={"width": width, "height": height}, is_mobile=width < 600, has_touch=width < 600, locale=lang,
                                       color_scheme="dark" if dark else "light", reduced_motion="reduce" if still else "no-preference")
        self.page, self.base, self.errors, self.size, self.hosts = self.ctx.new_page(), base, Counter(), Counter(), Counter()
        self.page.on("pageerror", lambda e: self.errors.update([" ".join(str(e).split())[:110]]))
        self.page.on("console", lambda m: self.errors.update([" ".join(m.text.split())[:110]]) if m.type == "error" and not (offline and "ERR_TUNNEL" in m.text or "Failed to load resource" in m.text or offline and "AJAXError" in m.text) else None)
        self.asked: list[str] = []
        self.page.on("request", lambda q: (self.hosts.update([urlsplit(q.url).hostname or "-"]), self.asked.append(q.url)))
        cdp = self.ctx.new_cdp_session(self.page); cdp.send("Network.enable")
        if slow:
            cdp.send("Network.emulateNetworkConditions", SLOW)
        kinds = {}
        cdp.on("Network.responseReceived", lambda e: kinds.__setitem__(e["requestId"], e["response"]["url"]))
        cdp.on("Network.loadingFinished", lambda e: self.size.update({self.sort(kinds.get(e["requestId"], "")): int(e["encodedDataLength"])}))
        t = time.time()
        self.ready, self.seconds = True, 0.0
        if not wait:
            return
        self.page.goto(base + query, wait_until="commit", timeout=60_000)
        try:
            self.page.wait_for_function("document.documentElement.dataset.ready === 'yes'", timeout=60_000)
        except Exception:  # noqa: BLE001
            self.ready = False
        self.seconds = round(time.time() - t, 1)

    def sort(self, url: str) -> str:
        p = urlsplit(url)
        return "tiles and pictures" if p.netloc != urlsplit(self.base).netloc or "/tiles/" in p.path else "data" if "/data/" in p.path else "app"

    def close(self): self.ctx.close()


def layout(v: Visit, r: cc.Report, what: str) -> None:
    if v.page.evaluate("document.documentElement.scrollWidth > innerWidth + 1"):
        r.add("soon", what, "page is wider than the screen")
    for c in v.page.evaluate(CONTROLS):
        if not c["name"]:
            r.add("soon", what, f"{c['tag'].lower()} without a name for screen readers")
        if c["type"] not in {"checkbox", "radio", "range", "hidden"} and min(c["w"], c["h"]) < 24:
            r.add("soon", what, "control smaller than 24 pixels")
        elif c["type"] not in {"checkbox", "radio", "range", "hidden"} and min(c["w"], c["h"]) < 36:
            r.add("small", what, "control smaller than 36 pixels")
        if c["left"] >= 360 and what.startswith("phone") or c["right"] <= 0:
            r.add("small", what, "control outside the screen (reached only by sliding)")


MAP_STEPS = 40        # on the map Tab walks through the things in view (the app takes 30 at most) before it goes on


def keyboard(v: Visit, r: cc.Report, what: str) -> None:
    seen, stuck, last, left = {}, 0, None, False
    for _ in range(160):
        v.page.keyboard.press("Tab"); f = v.page.evaluate(FOCUS)
        if f is None:
            break
        stuck = stuck + 1 if f["no"] == last else 0
        if f["canvas"] and stuck == 2 and not left:      # inside the walk over the map: Esc must end it, the next Tab must leave
            left = True; v.page.keyboard.press("Escape"); v.page.keyboard.press("Tab"); g = v.page.evaluate(FOCUS)
            if g and g["no"] == f["no"]: r.add("soon", what, "Esc does not end the walk over the map")
            v.page.locator("canvas.maplibregl-canvas").first.focus(); last, stuck = f["no"], 0; seen[f["no"]] = f      # and once more without Esc
            continue
        if stuck > (MAP_STEPS if f["canvas"] else 3):
            r.add("soon", what, "keyboard is caught in one control"); break
        if f["no"] in seen and f["no"] != last:
            break
        seen[f["no"]] = f; last = f["no"]
    r.note(f"{what}: controls reached with Tab", len(seen))
    if len(seen) < 3:
        r.add("soon", what, "almost nothing can be reached with the keyboard")
    if n := sum(not f["shown"] and not f["canvas"] for f in seen.values()):
        r.add("soon", what, "focus cannot be seen", n)
    if n := sum(not f["seen"] for f in seen.values()):
        r.add("small", what, "focus goes to something outside the screen", n)


def check(target: str, r: cc.Report, offline: bool) -> None:
    from playwright.sync_api import sync_playwright
    base = target if re.match(r"https?://", target) else serve(Path(target).resolve())
    base = base.rstrip("/") + "/"
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        hosts = Counter()
        for q in (0, 1, 2):
            what = f"phone, level {q}" if q < 2 else "laptop, level 2"
            v = Visit(b, base, f"?q={q}", offline, slow=q < 2, width=360 if q < 2 else 1280, height=740 if q < 2 else 800)
            v.page.wait_for_timeout(4000)
            app = v.size["app"] + v.size["data"]
            r.note(what, f"{'ready' if v.ready else 'NOT ready'} after {v.seconds} s{' on 4 Mbit/s' if q < 2 else ''}; app {v.size['app'] / 1e6:.2f} MB, data {v.size['data'] / 1e6:.2f} MB, tiles and pictures {v.size['tiles and pictures'] / 1e6:.2f} MB")
            if not v.ready: r.add("soon" if q else "stop", what, "does not get ready within 60 seconds")
            if app > FIRST_LOAD: r.add("soon", what, f"first load {app / 1e6:.2f} MB, budget {FIRST_LOAD / 1e6:.1f} MB")
            if q == 1 and v.ready and v.seconds > 8 and not offline: r.add("soon", what, "takes longer than 8 seconds on a 4 Mbit/s network")
            layout(v, r, what)
            for e, n in v.errors.items(): r.add("soon", what, f"error: {e}", n)
            hosts += v.hosts
            if q == 2:
                keyboard(v, r, what)
                law(v, r)
            v.close()
        v = Visit(b, base, "?q=0", offline)
        en = v.page.evaluate(VISIBLE)
        if not any(re.search(r"not a government", t, re.I) for t in en): r.add("soon", "first page", "does not say that it is not a government site")
        sw = v.page.locator("button:has-text('తెలుగు'), a:has-text('తెలుగు')")
        if not sw.count():
            r.add("soon", "Telugu", "no button for Telugu on the first page of a phone")
        else:
            sw.first.click(); v.page.wait_for_timeout(1500); te = v.page.evaluate(VISIBLE)
            left = [t for t in te if re.search(r"[A-Za-z]{3,}", LATIN_OK.sub("", t))]
            r.note("Telugu: texts on the first page", f"{len(te)}, {len(left)} still English")
            for t in left[:12]: r.add("small", "Telugu", f"still English: {t[:60]}")
            if not any("ప్రభుత్వ" in t for t in te): r.add("soon", "Telugu", "does not say in Telugu that it is not a government site")
            if v.page.evaluate("document.documentElement.lang") != "te": r.add("small", "Telugu", "the page does not say that its language is Telugu")
            layout(v, r, "phone, Telugu")
        v.close()
        v = Visit(b, base, "?q=1", offline, still=True)
        v.page.wait_for_timeout(500)
        if v.ready and v.page.evaluate("!!window.atlas?.map?.isMoving()"): r.add("soon", "less motion", "the map still flies although the visitor asked for less motion")
        v.close()
        hosts += visitor(b, base, r, offline)
        b.close()
    address(base, r)
    own = urlsplit(base).hostname
    r.note("outside servers", ", ".join(sorted(h for h in hosts if h != own and h != "-")) or "none")
    # The builders' own list of outside servers, as soon as there is one (outside.json: rows with `host`), wins over the checker's.
    listed = None if re.match(r"https?://", target) else next((cc.read_json(q) for q in (Path(target) / "outside.json", Path(target) / "data/outside.json") if q.is_file()), None)
    if listed is not None:
        known = {str(x.get("host", "")) for x in (listed if isinstance(listed, list) else next((v for v in listed.values() if isinstance(v, list)), []))}
        for h in sorted(set(hosts) - known - {own, "-"}): r.add("stop", "outside servers", f"{h} is asked, but is not on the list of the privacy page")
    for h in sorted(set(hosts) - KNOWN_HOSTS - {own, "-"}): r.add("small", "outside servers", f"{h} is not on the checker's list: look whether it belongs here")


SLOW_PHONE = {"offline": False, "latency": 400, "downloadThroughput": 1_000_000 / 8, "uploadThroughput": 500_000 / 8}
ROUTERS = re.compile(r"valhalla|osrm|graphhopper|openrouteservice|/route\b", re.I)


def visitor(b, base: str, r: cc.Report, offline: bool, village: str = "మంగళగిరిపాడు") -> Counter:
    """Somebody from Andhra with an old phone, in Telugu: finds the own village, passes the link on, looks at a project, asks for a route.
    The address carries nothing: a phone set to Telugu gets Telugu, and the search opens by itself as for every newcomer. The processor is slowed six times, the network is 1 Mbit/s with 400 ms delay. A step that cannot be done is a finding, not a crash."""
    what, limit = "visitor, slow phone, Telugu", 25_000
    v = Visit(b, base, "?q=1", offline, lang="te-IN", still=True, wait=False)
    pg, cdp = v.page, v.ctx.new_cdp_session(v.page)
    cdp.send("Network.enable"); cdp.send("Network.emulateNetworkConditions", SLOW_PHONE); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 6})
    pg.add_init_script("window.__long = 0; new PerformanceObserver(l => l.getEntries().forEach(e => window.__long = Math.max(window.__long, e.duration))).observe({ type: 'longtask', buffered: true });")
    t = time.time()
    pg.goto(base + "?q=1", wait_until="commit", timeout=60_000)

    def step(name: str, do) -> bool:
        try:
            do(); return True
        except Exception as e:  # noqa: BLE001
            r.add("soon", what, f"step not possible: {name} ({type(e).__name__})"); return False

    def panel(names: str) -> None:
        """Opens a part of the atlas by its button; on a phone it may stand under 'More'."""
        rx = re.compile(names, re.I)
        pg.wait_for_function("document.documentElement.dataset.ready === 'yes'", timeout=60_000)
        try:        # the bar fills up while the parts of the app arrive: a button that is not there yet is not hidden
            pg.get_by_role("button", name=rx).filter(visible=True).first.wait_for(timeout=8000)
        except Exception:  # noqa: BLE001
            pg.get_by_role("button", name=re.compile("^(?:మరిన్ని|More)$")).click(timeout=limit)
            r.add("soon" if "Search" in names else "small", what, f"{'the search' if 'Search' in names else names.split('|')[-1].strip('^$')} stands only under 'More'")
        pg.get_by_role("button", name=rx).filter(visible=True).first.click(timeout=limit)

    def search() -> None:
        """Without a link to something the search opens by itself after a while, and a touch on its button just then would close it: wait for the field first."""
        field = pg.locator("input[type=search]").filter(visible=True).first
        try:
            field.wait_for(timeout=8000)
        except Exception:  # noqa: BLE001
            panel("^(?:వెతుకు|అడగండి|Search|Ask|Search or ask)$|Find your place|మీ ఊరు"); field.wait_for(timeout=limit)

    def find(word: str) -> str:
        box = pg.locator("input[type=search]").filter(visible=True).first
        box.fill(word, timeout=limit); pg.wait_for_timeout(300)
        first = pg.locator("[role=option]").filter(visible=True).first
        first.wait_for(timeout=limit)
        pg.wait_for_function("w => [...document.querySelectorAll('[role=option]')].some(e => e.innerText.includes(w))", arg="విజయవాడ" if word == "bezawada" else word, timeout=limit)
        return first.inner_text()

    if not step("the page gets ready", lambda: pg.wait_for_function("document.documentElement.dataset.ready === 'yes'", timeout=60_000)):
        v.close(); return v.hosts
    ready = time.time() - t
    if step("open the search", search):
        step("'bezawada' finds Vijayawada", lambda: find("bezawada"))
        if step("a village name in Telugu finds the village", lambda: find(village)):
            pg.locator("[role=option]").filter(has_text=village).first.click()
            if step("the card of the village opens", lambda: pg.wait_for_function("w => [...document.querySelectorAll('article,aside,[role=dialog],section')].some(e => e.innerText.includes(w) && e.innerText.length > 40)", arg=village, timeout=limit)):
                first = time.time() - t
                r.note(f"{what}: first useful card", f"{first:.0f} s after opening the page (page ready after {ready:.0f} s)")
                if ready > 10: r.add("soon", what, f"page is ready after {ready:.0f} s, wanted 10 s")
            pg.wait_for_timeout(1500)
            link = pg.evaluate("location.href")
            if "s=v:" not in link and "s=v%3A" not in link:
                r.add("soon", what, "the address does not keep the chosen village, so it cannot be passed on")
            else:
                w = Visit(b, base, link[len(base):], offline, lang="te-IN", still=True)
                try:
                    w.page.wait_for_function("w => document.body.innerText.includes(w)", arg=village, timeout=limit)
                except Exception:  # noqa: BLE001
                    r.add("soon", what, "the link of a village does not open its card in a fresh browser")
                w.close()
    if step("open the projects", lambda: panel("^ప్రాజెక్టులు$|^Projects$")):
        step("the list of projects shows an entry", lambda: pg.wait_for_function("document.querySelectorAll('aside li, aside [role=option], .panel li, [role=dialog] li, aside button').length > 5", timeout=limit))
    if step("open the route planner", lambda: panel("^ప్రయాణం$|^Travel$")):
        pg.wait_for_timeout(2500)
        asked = [h for h in v.asked if ROUTERS.search(h) and urlsplit(h).hostname != urlsplit(base).hostname]
        if asked: r.add("stop", "privacy", "an outside route server is asked before the visitor presses a button", len(asked))
    freeze, mb = pg.evaluate("window.__long || 0") / 1000, sum(v.size.values()) / 1e6
    r.note(f"{what}: longest freeze, all loaded", f"{freeze:.1f} s, {mb:.1f} MB (no graphics chip here: not a phone value)")
    if mb > 6: r.add("soon", what, f"{mb:.1f} MB for one short visit, wanted 6 MB")
    for e, n in v.errors.items(): r.add("soon", what, f"error: {e}", n)
    v.close()
    return v.hosts


def address(base: str, r: cc.Report) -> None:
    """The address itself and the pages around the app: no name of the owner, error page, manifest, texts for sharing."""
    import json, urllib.error, urllib.request
    import check_privacy
    words = check_privacy.owner_words([cc.ROOT])

    def get(path: str) -> tuple[int, str]:
        try:
            with urllib.request.urlopen(urllib.request.Request(base + path, headers={"User-Agent": "bharat-atlas-check/0.1"}), timeout=30) as a:
                return a.status, a.read(3_000_000).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read(300_000).decode("utf-8", "replace")
        except OSError:
            return 0, ""
    if words and words.search(base):
        r.add("stop", "address", "the address shows the account name of the owner: do not announce it, wait for the own domain")
    code, first = get("")
    if not re.search(r'property="og:title"', first): r.add("small", "address", "no texts for sharing (og:title, og:description): a passed-on link has no title in messengers")
    for page in ("", "about.html", "privacy.html", "404.html", "manifest.webmanifest", "sw.js", "robots.txt"):
        code, body = get(page)
        name = page or "index.html"
        if code != 200:
            r.add("small", "address", f"{name} is missing (answer {code})"); continue
        for kind, n in cc.personal(body, words).items():
            r.add("stop", "address", f"{name}: {kind}", n)
        if page == "manifest.webmanifest":
            try:
                m = json.loads(body)
                if any(str(m.get(k, "")).startswith("/") for k in ("start_url", "scope")): r.add("soon", "address", "manifest: start_url or scope begins with / and breaks in a sub-folder")
            except ValueError:
                r.add("soon", "address", "manifest cannot be read")
        if page == "privacy.html" and not re.search(r"Anthropic", body): r.add("small", "address", "the privacy page does not name Anthropic yet (needed before photos open)")
    r.note("address", "tested: address, first page, about, privacy, error page, manifest, service worker")


def law(v: Visit, r: cc.Report) -> None:
    if v.page.locator("input[type=file]:visible, video:visible").count(): r.add("stop", "photos", "an upload or camera is open to everybody")
    if not v.page.locator("meta[name=robots][content*=noindex]").count(): r.add("soon", "preview", "noindex is missing although the site is not announced")
    for l in v.page.evaluate("(window.atlas?.map?.getStyle()?.layers || []).filter(l => l['source-layer']).map(l => [l.id, l['source-layer'], JSON.stringify(l.filter || ''), l.layout?.visibility || 'visible'])"):
        if re.search(r"boundar|border|admin", l[1], re.I) and l[3] != "none": r.add("stop", "map style", f"layer {l[0]} draws borders that are not the official outline")
    if v.page.context.cookies(): r.add("small", "cookies", "the page sets a cookie")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("site"); a.add_argument("--out"); a.add_argument("--offline", action="store_true"); a.add_argument("--fail-on", default="stop"); o = a.parse_args()
    rep = cc.Report("site"); check(o.site, rep, o.offline); sys.exit(rep.finish(o.out, o.fail_on))

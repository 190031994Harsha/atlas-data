import sys, json, re, html
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.')
from pipelines.live.common import fetch, FeedError
out = Path(sys.argv[1]); notes = []
G = 'https://www.gdacs.org/gdacsapi/api/'
for name, event, last in (('montha', 1001232, 11), ('arnab', 1001345, 10), ('murasu', 1001346, 10)):
    for ep in range(1, last + 1):
        try:
            g = json.loads(fetch(f'{G}polygons/getgeometry?eventtype=TC&eventid={event}&episodeid={ep}', limit=9_000_000, timeout=40))
            keep = [f for f in g['features'] if re.match(r'Line|Point|Poly_Cones|Poly_', f['properties'].get('Class', ''))]
            for f in keep:
                f['properties'] = {k: v for k, v in f['properties'].items() if k in ('Class', 'polygonlabel', 'polygondate', 'forecast', 'fromdate', 'todate', 'episodeid', 'severitydata', 'source', 'stormstatus')}
            (out / f'{name}-{ep:02d}.json').write_text(json.dumps({'type': 'FeatureCollection', 'features': keep}, separators=(',', ':')))
            notes.append([name, ep, len(keep)])
        except (FeedError, ValueError, KeyError) as e: notes.append([name, ep, str(e)])
import urllib.robotparser, urllib.parse
def allowed(u):
    p = urllib.parse.urlsplit(u); r = urllib.robotparser.RobotFileParser()
    try: r.parse(fetch(f'{p.scheme}://{p.netloc}/robots.txt', timeout=15, tries=1).decode('utf-8', 'replace').splitlines())
    except FeedError as e: return 'http 404' in str(e)
    return r.can_fetch('bharat-atlas-live/0.1', u)
def page(a):
    n, u = a
    if not allowed(u): return [u, 'robots.txt says no or cannot be read']
    try: t = fetch(u, limit=9_000_000, timeout=30, tries=1).decode('utf-8', 'replace')
    except FeedError as e: return [u, str(e)]
    t = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', t); t = html.unescape(re.sub(r'<[^>]+>', '\n', t))
    L = [' '.join(l.split())[:500] for l in t.splitlines()]
    (out / f'page-{n}.txt').write_text('\n'.join([u] + [l for l in L if len(l) > 25 and re.search(r'terms|copyright|reproduc|permission|licen|dissemin|acknowledg|disclaim|free of charge|tide|sea.level', l, re.I)][:40])); return [u, len(t)]
P = ['https://www.gdacs.org/About/termofuse.aspx', 'https://open-meteo.com/en/docs/marine-weather-api', 'https://open-meteo.com/en/licence', 'https://incois.gov.in/portal/Copyright.jsp', 'https://incois.gov.in/site/copyright.jsp',
     'https://indiawris.gov.in/wris/', 'https://apwrims.ap.gov.in/', 'https://nwic.gov.in/copyright-policy', 'https://morth.nic.in/copyright-policy', 'https://nhai.gov.in/#/copyright-policy', 'https://krmb.gov.in/krmb/home', 'https://www.rainviewer.com/api.html', 'https://ffs.india-water.gov.in/']
with ThreadPoolExecutor(8) as p: notes += list(p.map(page, enumerate(P)))
(out / 'notes.json').write_text(json.dumps(notes, indent=0))

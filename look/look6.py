import sys, re, html, json
from pathlib import Path
sys.path.insert(0, '.')
from pipelines.live.common import fetch, FeedError
from pipelines.live.feeds import cyclones
out = Path(sys.argv[1])
for n, u in enumerate(['https://commission.europa.eu/legal-notice_en', 'https://joint-research-centre.ec.europa.eu/legal-notice_en', 'https://data.jrc.ec.europa.eu/dataset?q=GDACS', 'https://data.jrc.ec.europa.eu/collection/id-0036', 'https://www.gdacs.org/About/overview.aspx']):
    try: t = fetch(u, limit=9_000_000, timeout=30, tries=1).decode('utf-8', 'replace')
    except FeedError as e: (out / f'{n}.txt').write_text(str(e)); continue
    t = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', t); t = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', t)).split())
    (out / f'{n}.txt').write_text('\n'.join(t[max(0, m.start() - 200):m.start() + 400] for m in list(re.finditer(r'(?i)creative commons|reproduc|licen[cs]e|re-?use|GDACS', t))[:8]))
rss = fetch('https://www.gdacs.org/xml/rss.xml', timeout=40, limit=9_000_000).decode('utf-8', 'replace')
notes = [rss.count('<gdacs:episodeid>'), rss.count('<item>')]
for ep in ('10', ''):
    try:
        e = cyclones.shapes_of({'event': '1001346', 'episode': ep}); notes.append({k: (len(json.dumps(v)) if v else v) for k, v in e.items()})
    except Exception as x: notes.append([type(x).__name__, str(x)[:300]])
(out / 'notes.json').write_text(json.dumps(notes, default=str))

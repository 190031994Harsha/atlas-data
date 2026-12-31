import sys, re, html, json
from pathlib import Path
sys.path.insert(0, '.')
from pipelines.live.common import fetch, FeedError
from pipelines.live.feeds import cyclones
out = Path(sys.argv[1])
for n, u in enumerate(['https://www.gdacs.org/About/termofuse.aspx', 'https://www.gdacs.org/About/copyright.aspx', 'https://www.gdacs.org/feed_reference.aspx']):
    try: t = fetch(u, limit=9_000_000, timeout=30, tries=1).decode('utf-8', 'replace')
    except FeedError as e: (out / f'{n}.txt').write_text(str(e)); continue
    t = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', t); t = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', t)).split())
    (out / f'{n}.txt').write_text('\n'.join(t[max(0, m.start() - 300):m.start() + 500] for m in re.finditer(r'(?i)copyright|reproduc|licen[cs]e|re-?use', t)) or t[-1200:])
rss = fetch('https://www.gdacs.org/xml/rss.xml', timeout=40, limit=9_000_000).decode('utf-8', 'replace')
items = [i for i in re.findall(r'<item>.*?</item>', rss, re.S) if '<gdacs:eventtype>TC<' in i]
(out / 'rss-tc.xml').write_text('\n'.join(items[:3])[:9000])
# The whole way against the real servers, with a box around the world: any storm will do.
notes = [len(items)]
cyclones.BOX = (-180.0, -90.0, 180.0, 90.0)
for name in ('gdacs', 'run'):
    try:
        r = getattr(cyclones, name)(*([{}] if name == 'run' else [])); notes.append([name, 'ok', len(json.dumps(r))]); (out / f'{name}.json').write_text(json.dumps(r)[:60000])
    except Exception as e: notes.append([name, type(e).__name__, str(e)[:300]])
(out / 'notes.json').write_text(json.dumps(notes))

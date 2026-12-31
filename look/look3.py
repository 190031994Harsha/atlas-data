import sys, re, html, json
from pathlib import Path
sys.path.insert(0, '.')
from pipelines.live.common import fetch, FeedError
out = Path(sys.argv[1])
for n, (u, a, b) in enumerate([('https://www.gdacs.org/About/termofuse.aspx', 'Terms of Use', 4000), ('https://open-meteo.com/en/docs/marine-weather-api', 'Citation & Acknowledgement', 1500), ('https://www.rainviewer.com/api.html', 'Terms', 1500)]):
    try: t = fetch(u, limit=9_000_000, timeout=30).decode('utf-8', 'replace')
    except FeedError as e: (out / f'{n}.txt').write_text(str(e)); continue
    t = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', t); t = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', t)).split())
    i = max(t.rfind(a) if n else t.find(a), 0); (out / f'{n}.txt').write_text(t[i:i + b])

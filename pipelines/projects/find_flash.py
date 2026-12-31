"""Where does the ministry's site list its flash reports? python pipelines/projects/find_flash.py  ->  hand/api.txt (addresses in the site's own script, answers cut short)"""
import json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
hand = Path('hand'); hand.mkdir(exist_ok=True); out = []
AGENT = 'bharat-atlas-reader/0.1'


def get(u, limit=40):
    time.sleep(1)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': AGENT}), timeout=limit) as r: return r.read(30_000_000).decode('utf-8', 'replace')
    except Exception as e: out.append(f'FAIL {str(e)[:100]} {u}'); return ''


home = 'https://www.mospi.gov.in/'
page = get(home); out.append(page[:3300]); js = ''
for s in re.findall(r'src="([^"]+\.js[^"]*)"', page):
    t = get(urllib.parse.urljoin(home, s)); js += t; out.append(f'script {s} {len(t)}')
found = sorted(set(re.findall(r'["\'`]((?:https?://[^"\'`\s]*mospi[^"\'`\s]*)|/?(?:api|web)?/?[a-z-]*(?:publication|release|report)[^"\'`\s]{0,80})["\'`]', js)))
out += found[:150]
for m in re.finditer(r'get-web-[a-z-]+', js): out.append('ctx ' + js[max(0, m.start() - 80):m.end() + 160].replace('\n', ' '))
out.append(get('https://api.mospi.gov.in/api/publications-reports/get-web-publications-report-list?page_no=1&page_size=40&lang=en'))
(hand / 'api.txt').write_text('\n'.join(out)[:200_000]); print('\n'.join(out)[-3000:])

import sys, json, csv, io, time
from pathlib import Path
sys.path.insert(0, '.')
from pipelines.live.common import fetch, FeedError
out = Path(sys.argv[1]); notes = []
def get(name, url, limit=60_000_000):
    try: b = fetch(url, limit=limit, timeout=60)
    except FeedError as e: notes.append([name, url, str(e)]); return None
    notes.append([name, url, len(b)]); return b
G = 'https://www.gdacs.org/gdacsapi/api/'
NAMES = ('MONTHA', 'ARNAB', 'MURASU')
for a, b in (('2025-10-20', '2025-11-05'), ('2026-01-01', '2026-06-30'), ('2026-07-01', '2026-12-31')):
    r = get('list', f'{G}events/geteventlist/SEARCH?eventlist=TC&fromdate={a}&todate={b}&alertlevel=red;orange;green')
    if not r: continue
    for f in json.loads(r).get('features', []):
        p = f['properties']
        if not any(n in json.dumps(p).upper() for n in NAMES): continue
        (out / f"event-{p['eventid']}-{p.get('episodeid')}.json").write_text(json.dumps(f))
        g = get('geometry', p['url']['geometry'])
        if g: (out / f"geometry-{p['eventid']}.json").write_bytes(g)
        d = get('details', p['url']['details'])
        if d: (out / f"details-{p['eventid']}.json").write_bytes(d)
r = get('ibtracs', 'https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.last3years.list.v04r01.csv')
if r:
    L = r.decode('utf-8', 'replace').splitlines()
    (out / 'ibtracs.csv').write_text('\n'.join(L[:2] + [l for l in L if any(n in l for n in NAMES)]))
    names = {}
    for row in csv.reader(L[2:]):
        if row[3] == 'NI': names.setdefault(row[0], [row[5], row[6]])
    (out / 'ni-names.json').write_text(json.dumps(names))
la = ','.join(str(y) for y in range(12, 21) for x in range(76, 88)); lo = ','.join(str(x) for y in range(12, 21) for x in range(76, 88))
r = get('grid', f'https://api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&hourly=wind_speed_10m,wind_direction_10m,precipitation&forecast_hours=25&past_hours=0')
if r: (out / 'grid-one.json').write_text(json.dumps(json.loads(r)[:2]))
r = get('marine', 'https://marine-api.open-meteo.com/v1/marine?latitude=17.62,16.07&longitude=83.42,81.32&hourly=sea_level_height_msl&forecast_days=3')
if r: (out / 'marine.json').write_bytes(r)
r = get('gdacs-rss', 'https://www.gdacs.org/xml/rss.xml')
r = get('rainviewer', 'https://api.rainviewer.com/public/weather-maps.json')
if r: (out / 'rainviewer.json').write_bytes(r)
(out / 'notes.json').write_text(json.dumps(notes, indent=1))

"""Find and read one monthly flash report of the ministry: python pipelines/projects/fetch_flash.py 2026-11 [URL]
Writes hand/found.txt (every address tried and its answer), hand/links.txt, and, if the PDF was found, hand/mospi.json, hand/done.json and hand/pdf.txt (size, sha256)."""
import datetime as dt, hashlib, json, re, subprocess, sys, time, urllib.parse, urllib.request, urllib.robotparser
from pathlib import Path

AGENT = 'bharat-atlas-reader/0.1'
robots = {}


def allowed(url):
    host = '/'.join(url.split('/')[:3])
    if host not in robots:
        try:
            body = urllib.request.urlopen(urllib.request.Request(host + '/robots.txt', headers={'User-Agent': AGENT}), timeout=20).read(300_000)
            p = urllib.robotparser.RobotFileParser(); p.parse(body.decode('utf-8', 'replace').splitlines()); robots[host] = p
        except Exception:
            robots[host] = None
    return robots[host] is None or robots[host].can_fetch(AGENT, url)


month, given = sys.argv[1], (sys.argv[2:] or [''])[0]
name = dt.date(int(month[:4]), int(month[5:]), 1).strftime('%B_%Y')
hand = Path('hand'); hand.mkdir(exist_ok=True); work = Path('pdfs'); work.mkdir(exist_ok=True)
log = []


def get(url, limit=120):
    time.sleep(1.5)
    if not allowed(url): log.append(f'robots.txt says no {url}'); return b''
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=limit)
        b = r.read(); log.append(f'{r.status} {len(b)} {r.headers.get("content-type")} {url} -> {r.url}'); return b
    except Exception as e:
        log.append(f'FAIL {type(e).__name__} {str(e)[:120]} {url}'); return b''


def listed(month_name):
    """The public list behind https://www.mospi.gov.in/publications-reports, asked as the page itself asks it."""
    api, found = 'https://www.mospi.gov.in/api/', []
    for path, term in (('publications-reports/get-web-publications-report-list', 'Flash Report'), ('publications-reports/get-web-publications-report-list', month_name.replace('_', ' ')), ('latest-release/get-web-latest-release-list', 'Flash Report')):
        if not allowed(api + path): log.append('robots.txt says no ' + path); continue
        time.sleep(1.5); body = json.dumps({'page_no': 1, 'page_size': 25, 'search_term': term, 'lang': 'en', 'data_source': 'web'}).encode()
        try:
            r = urllib.request.urlopen(urllib.request.Request(api + path, data=body, headers={'User-Agent': AGENT, 'Content-Type': 'application/json'}), timeout=60)
            t = r.read().decode('utf-8', 'replace').replace('\\/', '/'); log.append(f'{r.status} {len(t)} {path} "{term}" {t[:500]}')
        except Exception as e:
            log.append(f'FAIL {str(e)[:150]} {path}'); continue
        found += re.findall(r'"([^"]+\.pdf)"', t)
    return [urllib.parse.urljoin('https://www.mospi.gov.in/', x if '/' in x else 'uploads/publications_reports/' + x) for x in dict.fromkeys(found)]


links = [given] if given else listed(name)
(hand / 'links.txt').write_text('\n'.join(links))
direct = links if given else [u for u in links if re.search('flash', u, re.I) and re.search(name.split('_')[0][:3] + r'\w*[ _%20-]*(20)?' + month[2:4], u, re.I)]
for u in dict.fromkeys(direct):
    b = get(u, 300)
    if b[:4] == b'%PDF' and len(b) > 1_000_000:
        f = work / f'MoSPI_Flash_Report_{month}_{name}.pdf'; f.write_bytes(b)
        (hand / 'pdf.txt').write_text(json.dumps({'url': u, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(), 'retrieved_at': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}))
        r = subprocess.run([sys.executable, 'pipelines/projects/mospi.py', str(work), str(work / 'all.json')], capture_output=True, text=True, timeout=400)
        log.append(f'mospi.py: exit {r.returncode} {r.stdout[-600:]} {r.stderr[-600:]}'); (hand / 'found.txt').write_text('\n'.join(log))
        # nothing leaves this machine before the no-label rules have seen it
        import mospi_done, rules
        rows = json.loads((work / 'all.json').read_text('utf-8'))[month]
        kept = [x for x in rows if x.get('name') and rules.ok(x['name'])]
        (hand / 'mospi.json').write_text(json.dumps({month: kept}, ensure_ascii=False, separators=(',', ':')), 'utf-8')
        done = [x for x in mospi_done.read(f) if rules.ok(x['name'])]
        (hand / 'done.json').write_text(json.dumps(done, ensure_ascii=False, separators=(',', ':')), 'utf-8')
        break
(hand / 'found.txt').write_text('\n'.join(log)); print('\n'.join(log))

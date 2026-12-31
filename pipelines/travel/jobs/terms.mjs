import { chromium } from 'playwright';
import { writeFileSync } from 'node:fs';
const words = /road_cover|road_closure|traffic_level|one_side|full|429|403|gtfs|licen|bill|charge|card|base plan|limit|github|india|month|credit card|transaction|licen[cs]e|public domain|cc0|producer|unofficial|end user|terms|price|\$|€|asset manag|permitted solution|automotive|navigation func|evaluation|internal|non.here|other than here|third.party map|traffic|third.party|combine|on top|layer|attribution|cach|google|mapbox map|other map|non-mapbox|free|QQ/i, old = /third.part|commercial|attribut|combin|display|cach|traffic|logo|copyright|map api|maps api|free|evaluat|public|overlay|layer|key|india|region|territor|restrict|shall not|may not|must not|deriv|store|open ?street|end user|navigation|real.time/i;
const b = await chromium.launch(), out = [];
for (const url of ['https://github.com/Neo2308/apsrtc-gtfs', 'https://developer.here.com/pricing', 'https://docs.tomtom.com/traffic-api/documentation/traffic-flow/vector-flow-tiles', 'https://docs.tomtom.com/traffic-api/documentation/product-information/market-coverage']) {
  const p = await b.newPage({ locale: 'en-GB' }), seen = [];
  p.on('response', (r) => { const t = r.headers()['content-type'] ?? ''; if (/json|pdf|html|plain|markdown/.test(t)) seen.push(`${r.status()} ${t} ${r.url().slice(0, 200)}`); });
  try {
    const r = await p.goto(url, { timeout: 60000, waitUntil: 'networkidle' }).catch((e) => ({ status: () => String(e).slice(0, 80) }));
    await p.waitForTimeout(5000);
    const links = await p.$$eval('main a, main button, main summary, main iframe, iframe, [role=tab]', (l) => l.map((e) => `${e.tagName} ${(e.textContent || '').trim().slice(0, 80)} ${e.href || e.src || ''}`));
    let text = '';
    for (const f of p.frames()) text += '\n' + await f.evaluate(() => document.body?.innerText ?? '').catch(() => '');
    const lines = text.split('\n').map((l) => l.trim()).filter(Boolean);
    const keep = lines.flatMap((l) => l.split(/(?<=[.;])\s+/).filter((s) => words.test(s)));
    out.push(links.filter((l) => /github|coverage/i.test(l)).slice(0, 20).join('\n'), `=== ${url} -> ${p.url()} ${r?.status()} ${text.length} letters\n${(url.includes('legal') ? keep.filter((k) => /asset manag|permitted solution|automotive|evaluation use/i.test(k)) : keep).join('\n')}`);
  } catch (e) { out.push(`=== ${url} ${String(e).slice(0, 200)}`); }
  await p.close();
}
writeFileSync('work/out/terms.txt', out.join('\n\n'));
await b.close();

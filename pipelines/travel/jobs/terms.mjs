import { chromium } from 'playwright';
import { writeFileSync } from 'node:fs';
const words = /india|month|credit card|transaction|licen[cs]e|public domain|cc0|producer|unofficial|end user|terms|price|\$|€|asset manag|permitted solution|automotive|navigation func|evaluation|internal|non.here|other than here|third.party map|traffic|third.party|combine|on top|layer|attribution|cach|google|mapbox map|other map|non-mapbox|free|QQ/i, old = /third.part|commercial|attribut|combin|display|cach|traffic|logo|copyright|map api|maps api|free|evaluat|public|overlay|layer|key|india|region|territor|restrict|shall not|may not|must not|deriv|store|open ?street|end user|navigation|real.time/i;
const b = await chromium.launch(), out = [];
for (const url of ['https://www.here.com/get-started/pricing', 'https://docs.here.com/traffic-api/docs/coverage-information', 'https://docs.here.com/traffic-api/docs/required-copyright-notice-developer-s-guide', 'https://www.here.com/en-gb/terms/end-user-license-agreement', 'https://www.here.com/en-gb/terms/here-end-user-terms', 'https://www.mapbox.com/legal/product-terms', 'https://data.vijayawada.gov.in', 'https://github.com/datameet/railways', 'https://www.data.gov.in/catalog/indian-railways-train-time-table', 'https://mobilitydatabase.org/feeds/gtfs/mdb-2867', 'https://mobilitydatabase.org/feeds/gtfs/mdb-3050']) {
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
    out.push(`=== ${url} -> ${p.url()} ${r?.status()} ${text.length} letters\n${(url.includes('tomtom') ? keep.filter((k) => /asset manag|permitted solution|automotive|evaluation use/i.test(k)) : keep).join('\n')}`);
  } catch (e) { out.push(`=== ${url} ${String(e).slice(0, 200)}`); }
  await p.close();
}
writeFileSync('work/out/terms.txt', out.join('\n\n'));
await b.close();

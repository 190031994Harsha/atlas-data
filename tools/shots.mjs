// Takes pictures of a built app on a GitHub machine (open internet, software 3D).
// node tools/shots.mjs SITE_FOLDER VIEWS.json OUT_FOLDER
// VIEWS.json: [{"name":"vizag","hash":"#v=11.4/17.72/83.30/-60/65","query":"?q=2","width":1280,"height":800,"wait":9000,
//               "dark":false,"click":[640,400],"eval":"window.atlas.openPanel('layers')"}]
import { createServer } from 'node:http';
import { createReadStream, mkdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { extname, join, normalize } from 'node:path';
import { chromium } from 'playwright';

const [site, viewsFile, out] = process.argv.slice(2);
const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.geojson': 'application/json', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.png': 'image/png', '.woff2': 'font/woff2', '.wasm': 'application/wasm', '.webmanifest': 'application/manifest+json' };
const server = createServer((req, res) => {
  const path = join(site, normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname)).replace(/^([/\\]?\.\.)+/, ''));
  let file = path;
  try {
    if (statSync(file).isDirectory()) file = join(file, 'index.html');
    const { size } = statSync(file);
    const head = { 'content-type': types[extname(file)] ?? 'application/octet-stream', 'accept-ranges': 'bytes' };
    const range = /bytes=(\d+)-(\d*)/.exec(req.headers.range ?? '');
    if (range) {
      const start = Number(range[1]);
      const end = Math.min(range[2] ? Number(range[2]) : size - 1, size - 1);
      if (start > end) return void res.writeHead(416, { 'content-range': `bytes */${size}` }).end();      // asked behind the end of the file
      res.writeHead(206, { ...head, 'content-range': `bytes ${start}-${end}/${size}`, 'content-length': end - start + 1 });
      createReadStream(file, { start, end }).pipe(res);
    } else {
      res.writeHead(200, { ...head, 'content-length': size });
      createReadStream(file).pipe(res);
    }
  } catch {
    if (!res.headersSent) res.writeHead(404); res.end();
  }
}).listen(4173);

/** SITE_BASE: a published site instead of the folder. Its address holds a name that must not stand in reports. */
const BASE = process.env.SITE_BASE ?? 'http://localhost:4173/', bare = (t) => t.replaceAll(BASE.toLowerCase(), 'SITE/').replaceAll(BASE, 'SITE/').replaceAll(new URL(BASE).host, 'SITE').replaceAll(new URL(BASE.toLowerCase()).host, 'SITE');
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const report = [];
const views = JSON.parse(readFileSync(viewsFile, 'utf8'));
// Two pictures at a time; one at a time if a view says "alone": true (for measuring speed) or with SHOTS_SIDE_BY_SIDE=1.
async function take(view, place) {
  const context = await browser.newContext({ viewport: { width: view.width ?? 1280, height: view.height ?? 800 }, colorScheme: view.dark ? 'dark' : 'light', isMobile: (view.width ?? 1280) < 600, hasTouch: (view.width ?? 1280) < 600 });
  const page = await context.newPage();
  const errors = [];
  let bytes = 0;
  const hosts = {};
  page.on('pageerror', (e) => errors.push(String(e).slice(0, 300)));
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text().slice(0, 300)));
  page.on('requestfinished', async (r) => { const s = await r.sizes().catch(() => null); if (s) { bytes += s.responseBodySize; const h = new URL(r.url()).host; hosts[h] = (hosts[h] ?? 0) + s.responseBodySize; } });
  if (process.env.SITE_BASE) page.on('response', (r) => { if (r.status() >= 400 && r.url().toLowerCase().startsWith(BASE.toLowerCase())) errors.push(`${r.status()} ${bare(r.url())}`); });
  const t = Date.now();
  let ready = true;
  await page.goto(`${BASE}${view.query ?? ''}${view.hash ?? ''}`).catch((e) => errors.push(String(e)));
  await page.waitForFunction(() => document.documentElement.dataset.ready === 'yes', null, { timeout: 60_000 }).catch(() => { ready = false; });
  const readyMs = Date.now() - t;
  if (view.eval) await page.evaluate(view.eval).catch((e) => errors.push(`eval: ${String(e).slice(0, 200)}`));
  if (view.click) await page.mouse.click(...view.click);
  await page.waitForTimeout(view.wait ?? 9000);
  await page.screenshot({ path: join(out, `${view.name}.jpg`), type: 'jpeg', quality: 82, timeout: 90_000 }).catch((e) => errors.push(`picture: ${String(e).slice(0, 200)}`));
  report[place] = { name: view.name, ready, readyMs, megabytes: Math.round(bytes / 1e4) / 100, kilobytes: Object.fromEntries(Object.entries(hosts).map(([h, b]) => [h, Math.round(b / 1000)])), errors: [...new Set(errors)].slice(0, 12) };
  console.log(view.name, ready ? 'ready' : 'NOT READY', readyMs, 'ms', errors.length, 'errors');
  await context.close();
}
let next = 0;
const worker = async () => { while (next < views.length) { const place = next++; const view = views[place];
  // A view that hangs (software 3D can block for minutes) must not hold up the others.
  const limit = 100_000 + (view.wait ?? 9000);
  let timer;
  const late = new Promise((r) => { timer = setTimeout(() => r('late'), limit); });
  if (await Promise.race([take(view, place).catch((e) => String(e)), late]) === 'late' && !report[place]) {
    report[place] = { name: view.name, ready: false, errors: [`gave up after ${limit / 1000} s`] };
    console.log(view.name, 'GAVE UP');
  }
  clearTimeout(timer);
} };
await Promise.all(Array.from({ length: Number(process.env.SHOTS_SIDE_BY_SIDE ?? (views.some((v) => v.alone) ? 1 : 2)) }, worker));
writeFileSync(join(out, 'report.json'), bare(JSON.stringify(report, null, 1)));
await Promise.race([browser.close(), new Promise((r) => setTimeout(r, 5000))]);
process.exit(0);

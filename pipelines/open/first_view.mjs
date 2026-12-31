// How much a phone loads before it shows the first view: node pipelines/open/first_view.mjs SITE [--limit 1500000]
// App and data as the real host sends them (text compressed), without tiles, pictures and foreign servers. Exit 1 above the limit.
// Also names every file that the app asks for and the site does not have.
import { createServer } from 'node:http';
import { appendFileSync, readFileSync, statSync } from 'node:fs';
import { extname, join, normalize } from 'node:path';
import { gzipSync } from 'node:zlib';
const { chromium } = await import('playwright').catch(() => import('/opt/node-tools/node_modules/playwright/index.mjs'));

const site = process.argv[2];
const at = process.argv.indexOf('--limit');
const LIMIT = at > 0 ? Number(process.argv[at + 1]) : 1_500_000;
const types = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.geojson': 'application/json', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.wasm': 'application/wasm', '.webmanifest': 'application/manifest+json' };
const packed = new Set(['.html', '.js', '.mjs', '.css', '.json', '.geojson', '.svg', '.webmanifest']);
const picture = /\.(?:webp|png|jpe?g|avif|gif|ico|svg)$/i;
let sent = new Map();
let missing = new Map();      // asked for, but not in the site: a hole that a visitor would find
let last = 0;

const server = createServer((req, res) => {
  const path = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname)).replace(/^([/\\]?\.\.)+/, '');
  let file = join(site, path);
  last = Date.now();
  try {
    if (statSync(file).isDirectory()) file = join(file, 'index.html');
    const { size } = statSync(file);
    const head = { 'content-type': types[extname(file)] ?? 'application/octet-stream', 'accept-ranges': 'bytes' };
    const range = /bytes=(\d+)-(\d*)/.exec(req.headers.range ?? '');
    let body = readFileSync(file);
    if (range) {
      const start = Number(range[1]);
      const end = Math.min(range[2] ? Number(range[2]) : size - 1, size - 1);
      if (start > end) return void res.writeHead(416, { 'content-range': `bytes */${size}` }).end();
      body = body.subarray(start, end + 1);
      res.writeHead(206, { ...head, 'content-range': `bytes ${start}-${end}/${size}`, 'content-length': body.length }).end(body);
    } else {
      const zip = packed.has(extname(file));
      if (zip) body = gzipSync(body, { level: 6 });
      res.writeHead(200, { ...head, ...(zip ? { 'content-encoding': 'gzip' } : {}), 'content-length': body.length }).end(body);
    }
    if (!path.includes('/tiles/') && !picture.test(file)) sent.set(path, (sent.get(path) ?? 0) + body.length);
  } catch {
    missing.set(path, (missing.get(path) ?? 0) + 1);
    if (!res.headersSent) res.writeHead(404); res.end();
  }
});
await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
const base = `http://127.0.0.1:${server.address().port}/`;
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
let bad = 0;
for (const q of [1, 0]) {
  sent = new Map(); missing = new Map();
  const errors = new Map();
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, serviceWorkers: 'block' });
  const page = await context.newPage();
  page.on('pageerror', (e) => { const t = String(e.message).split('\n')[0].slice(0, 160); errors.set(t, (errors.get(t) ?? 0) + 1); });
  await page.goto(`${base}?q=${q}`, { waitUntil: 'commit', timeout: 60_000 });
  const ready = await page.waitForFunction("document.documentElement.dataset.ready === 'yes'", null, { timeout: 60_000 }).then(() => true, () => false);
  // until nothing new was asked for in 5 seconds, 40 seconds at most: a slow machine loads some files late
  for (let i = 0; i < 40 && Date.now() - last < 5000; i++) await page.waitForTimeout(1000);
  await context.close();
  const all = [...sent.values()].reduce((a, b) => a + b, 0);
  const over = all > LIMIT;
  console.log(`level ${q}: ${ready ? 'ready' : 'NOT ready within 60 seconds'}, ${sent.size} files, ${all.toLocaleString('en')} bytes, limit ${LIMIT.toLocaleString('en')}${over ? ': TOO MUCH' : ''}`);
  for (const [f, n] of [...sent].sort((a, b) => b[1] - a[1]).slice(0, 10)) console.log(`  ${String(n).padStart(9)}  ${f}`);
  if (over) console.log(`::warning::First view at level ${q}: ${(all / 1e6).toFixed(2)} MB, limit ${(LIMIT / 1e6).toFixed(1)} MB`);
  // Only told, never a stop: some parts look on purpose whether a file is there.
  for (const [what, list] of [['files asked for that the site does not have', missing], ['errors of the program', errors]]) {
    if (!list.size) { console.log(`  0 ${what}`); continue; }
    const rows = [...list].map(([t, n]) => `${t} (${n}x)`);
    console.log(`::warning::Level ${q}: ${list.size} ${what}: ${rows.slice(0, 12).join(', ')}`);
    if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, `\nLevel ${q}, ${what}:\n${rows.map((r) => `- \`${r}\``).join('\n')}\n`);
  }
  if (over || !ready || !sent.size) bad = 1;
}
await browser.close();
server.close();
process.exit(bad);

// The drive in a browser with a made-up app: cd app && node ../android/test/browser/drive-check.mjs FOLDER   (FOLDER gets the pictures; needs app/dist and atlas-data beside)
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
import { createRequire } from 'node:module'; import { fileURLToPath, pathToFileURL } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, '../../..'), need = createRequire(root + '/app/package.json');
const { chromium } = need('@playwright/test'), { rolldown } = await import(pathToFileURL(createRequire(need.resolve('vite')).resolve('rolldown')).href);
const S = process.argv[2], raw = { name: 'raw', resolveId: (id, from) => (id.endsWith('?raw') ? path.resolve(path.dirname(from), id) : null), load: (id) => (id.endsWith('?raw') ? 'export default ' + JSON.stringify(fs.readFileSync(id.slice(0, -4), 'utf8')) : null) };
const js = (await (await rolldown({ input: here + '/entry.ts', plugins: [raw] })).generate({ format: 'iife' })).output[0].code;
const T = { '.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html', '.json': 'application/json', '.svg': 'image/svg+xml' };
const srv = http.createServer((q, r) => {
  const p = decodeURIComponent(q.url.split('?')[0]);
  const f = p.startsWith('/data/') ? root + '/../atlas-data/out/' + p.slice(6) : root + '/app/dist' + (p === '/' ? '/index.html' : p);
  if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); }
  const m = /bytes=(\d+)-(\d*)/.exec(q.headers.range ?? ''), b = fs.readFileSync(f), t = T[path.extname(f)] ?? 'application/octet-stream';
  if (p === '/' ) { r.writeHead(200, { 'content-type': 'text/html' }); return r.end(String(b).replace(/<head>/i, (x) => x + '<script>window.RUNNING=!!sessionStorage.RUN;window.PROBE=/probe/.test(location.search);' + js.replace(/<\/script/g, '<\\/script') + '</script>')); }
  if (m) { const a = +m[1], z = m[2] ? +m[2] : b.length - 1; r.writeHead(206, { 'content-type': t, 'content-range': `bytes ${a}-${z}/${b.length}` }); return r.end(b.subarray(a, z + 1)); }
  r.writeHead(200, { 'content-type': t }); r.end(b);
}).listen(4899);
const br = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const pg = await br.newPage({ viewport: { width: 390, height: 800 }, serviceWorkers: 'block' });
pg.on('pageerror', (e) => console.log('PAGEERROR', e.message.slice(0, 200)));
const ok = (c, s) => console.log(c ? 'ok  ' : 'FAIL', s);
const told = (k) => pg.evaluate((k) => window.told.filter((x) => x[0] === k), k);
const until = (f, a, t = 60000) => pg.waitForFunction(f, a, { timeout: t }).then(() => true, () => false);
await pg.goto('http://localhost:4899/?q=0&lang=te#lang=te');
ok(await until(() => window.atlasTravel), 'site starts with the stand-ins');
const A = [80.6238, 16.5192], B = [80.4542, 16.2915];
await pg.evaluate(async ([A, B]) => { await atlasTravel.go([A, B], 'car'); atlasTravel.open(); }, [A, B]);
ok(await pg.evaluate(() => !!atlasTravel.get().route), 'route found');
await pg.click('.tv-go'); await pg.click('.nv-honest .nv-go');
ok(await until(() => told.some((x) => x[0] === 'trip' && x[1])), 'trip begins');
console.log('  ', JSON.stringify((await pg.evaluate(() => told.slice(0, 40))).slice(-14)));
// drive along the line, 15 m/s
const go = (from, to) => pg.evaluate(async ([from, to]) => { const r = atlasTravel.get().route; for (let s = from; s < to; s += 60) { const i = r.dist.findIndex((d) => d >= s), a = r.line[Math.max(0, i - 1)], b = r.line[i]; tell('position', { lat: b[1], lon: b[0], accuracy: 8, speed: 15, heading: (Math.atan2((b[0] - a[0]) * Math.cos(b[1] / 57.3), b[1] - a[1]) * 57.3 + 360) % 360, altitude: null, time: Date.now() }); await new Promise((d) => setTimeout(d, 1000)); } }, [from, to]);
await go(0, 900);
console.log('   notices', JSON.stringify(await told('notice')));
ok((await told('notice')).length > 2, 'notice follows the sign');
console.log('   spoken', JSON.stringify((await told('speak')).map((x) => x[2] + ' v' + x[5])));
ok(await pg.evaluate(() => !!localStorage['app-trip'] && beats >= 2), 'record kept, beats sent');
await pg.screenshot({ path: S + '/a.png' });
// reload in the middle
await pg.evaluate(() => { sessionStorage.RUN = '1'; }); await pg.reload();
await until(() => window.tell && window.told);
await pg.evaluate((A) => { setInterval(() => tell('position', { lat: A[1], lon: A[0], accuracy: 8, speed: 0, heading: null, altitude: null, time: Date.now() }), 700); }, A);
ok(await until(() => document.body.classList.contains('nv-on'), null, 90000), 'drive taken up again after a reload');
ok(!(await told('trip')).some((x) => !x[1]), 'the service was not ended in between');
await pg.screenshot({ path: S + '/b.png' });
await pg.waitForTimeout(1500);
await pg.evaluate(() => tell('end-trip', {}));
await pg.waitForTimeout(1000);
ok(await pg.evaluate(() => !!document.querySelector('.nv-ending')), 'End in the notice begins the three seconds');
const starts = async () => (await told('trip')).filter((x) => x[1]).length, before = await starts();
await pg.click('.nv-ending .nv-go'); await pg.waitForTimeout(800);
ok(await starts() === before + 1 && await pg.evaluate(() => document.body.classList.contains('nv-on')), 'keep going: the app is told, the drive goes on');
await pg.evaluate(() => tell('end-trip', {}));
ok(await until(() => told.at(-1)[0] === 'trip' && told.at(-1)[1] === false || told.some((x) => x[0] === 'trip' && !x[1]), null, 10000), 'trip ended');
ok(await pg.evaluate(() => !localStorage['app-trip'] && !document.body.classList.contains('nv-on')), 'record deleted, screen closed');
await pg.waitForTimeout(6500);
ok(await starts() === before + 1 && !(await told('trip')).at(-1)[1], 'nobody pressed keep going: the service is not started again');
// app was gone: offered
await pg.evaluate(([A, B]) => { delete sessionStorage.RUN; localStorage['app-trip'] = JSON.stringify({ places: [{ name: {}, at: A }, { name: { en: 'Guntur', te: 'గుంటూరు' }, at: B }], mode: 'car', time: Date.now() }); }, [A, B]);
await pg.reload(); ok(await until(() => document.querySelector('.app-again')), 'offered in one tap'); await pg.waitForTimeout(3000); await pg.screenshot({ path: S + '/c.png' });
await pg.evaluate(() => localStorage.removeItem('app-trip'));
// invented drive
for (const probe of [false, true]) {
  await pg.goto('http://localhost:4899/?q=0&demo=1' + (probe ? '&probe' : '') + '#lang=en'); await until(() => window.atlasTravel);
  await pg.evaluate(() => atlasTravel.drive(0, 10)); await until(() => document.body.classList.contains('nv-on')); await pg.waitForTimeout(6000);
  const t = (await told('trip')).some((x) => x[1]); ok(t === probe, `invented drive, probe ${probe}: trip ${t}`);
  if (probe) console.log('  ', JSON.stringify(await told('notice')), JSON.stringify(await pg.evaluate(() => ({ ...atlasTrip, ticks: atlasTrip.ticks, longest: atlasTrip.longest }))));
  else ok(!(await pg.evaluate(() => localStorage['app-trip'])), 'nothing kept');
}
await br.close(); srv.close();

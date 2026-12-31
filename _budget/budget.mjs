// The frame budget: what one picture may cost in each of the 12 views (views.json). Fails (exit 1) when somebody makes it worse.
//   node tests/real/budget.mjs                 measure, compare with budget.json, print a table
//   node tests/real/budget.mjs --write         store new limits: measured + 12 %, never above the targets of the order
//   --only=town-2,night-2   some views      --out=FOLDER   budget-report.json for a closer look      --pages=1   one page at a time
//   --run='window.atlasTowns && ...'        a line of script run in the page before measuring (to prove that the test can fail)
// DIST, DATA, TILES as in site.mjs, CHROME_PATH for the browser. Exit 2: a view could not be measured.
//
// Only counted, nothing is drawn (probe.js, `dry`), so no graphics chip is needed and the speed of the machine does not matter: the clock of the page
// stands still while it is measured and moves 33 ms for each picture, date and chance are fixed, and every picture is asked for one by one.
import { createRequire } from 'node:module';
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { borrow, places, serve } from './site.mjs';
const { chromium } = createRequire(import.meta.url)('playwright');
const here = import.meta.dirname, FILE = join(here, 'budget.json');
const arg = (name, other = '') => { const a = process.argv.find((x) => x === `--${name}` || x.startsWith(`--${name}=`)); return a === undefined ? other : a.includes('=') ? a.slice(a.indexOf('=') + 1) : 'yes'; };
const write = !!arg('write'), only = arg('only'), out = arg('out'), run = arg('run'), pages = Number(arg('pages', '2')) || 1;
const VIEWS = JSON.parse(readFileSync(join(here, 'views.json'), 'utf8')).filter((v) => !only || only.split(',').includes(v.name));
const stored = existsSync(FILE) ? JSON.parse(readFileSync(FILE, 'utf8')) : { views: {} };

const STEPS = 60, ANGLE = 0.5, ROOM = 1.12;
/** What is limited, and the least room above the measured value (small numbers would otherwise have none). */
const VALUES = { triangles: 3000, calls: 5, textureMB: 5, bufferMB: 3, groundPictures: 0.2, restTriangles: 3000 };
/** The order of the lead `fast`. By level, for every view. */
const TARGETS = { 1: { triangles: 260_000 }, 2: { triangles: 1_300_000, calls: 330 } };
const targetOf = (v) => TARGETS[/q=(\d)/.exec(v.query)?.[1]] ?? {};

if (!existsSync(join(places.dist, 'index.html'))) { console.error(`no built app in ${places.dist}`); process.exit(2); }
const script = readFileSync(join(here, 'probe.js'), 'utf8'), path = process.env.CHROME_PATH ?? (existsSync('/opt/pw-browsers/chromium') ? '/opt/pw-browsers/chromium' : undefined);
const browser = await chromium.launch({ ...(path ? { executablePath: path } : {}), args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--mute-audio'] });

/** Fixed day (the sun decides the shadows) and fixed chance; the clock runs until `probeClock` is set. */
const steady = () => {
  const Real = Date, begin = Real.now(), day = Real.UTC(2026, 11, 21, 5, 30), now = () => day + Real.now() - begin;
  window.Date = class extends Real { constructor(...a) { if (a.length) super(...a); else super(now()); } static now() { return now(); } };
  let seed = 7; Math.random = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const own = performance.now.bind(performance); window.probeClock = null; performance.now = () => window.probeClock ?? own();
  window.probeDry = true;
};

async function measure(view, port) {
  const server = await serve(port), open = new Set(); let last = Date.now(), asked = 0; const marks = [last];
  server.prependListener('request', (q, a) => { asked++; open.add(a); last = Date.now(); a.on('close', () => { open.delete(a); last = Date.now(); }); });
  const c = await browser.newContext({ viewport: { width: view.width, height: view.height }, serviceWorkers: 'block' }); await borrow(c);
  try {
    await c.addInitScript(steady); await c.addInitScript(script);
    const p = await c.newPage(), errors = new Set(); p.setDefaultTimeout(60_000);
    p.on('console', (x) => x.text().startsWith('DIAG') && console.log(x.text()));
    p.on('pageerror', (e) => errors.add(String(e).slice(0, 160)));
    await p.goto(`http://localhost:${port}/${view.query}&full=1${view.hash}`, { waitUntil: 'commit' });
    await p.waitForFunction(() => window.probe?.hook?.());
    await p.waitForFunction(() => document.documentElement.dataset.ready === 'yes');
    /** The scene stands: nothing on its way, and no number has changed for a second. */
    const stands = async (limit) => {
      const t = Date.now(); let was = '', since = t;
      for (;;) {
        const [now, busy] = await p.evaluate(() => {
          const m = window.atlas.map, d = window.atlasTowns?.deep; m.triggerRepaint();
          return [JSON.stringify([window.probe.textures, window.probe.buffers, d?.cells.size, d?.stats.detail, d?.stats.things, d?.revision]), !m.areTilesLoaded() || !!d?.busy || !!d?.waiting?.length || [...(d?.cells.values() ?? [])].some((x) => !x.mesh)];
        });
        const n = Date.now(); if (now !== was || busy || open.size || n - last < 50) { was = now; since = n; }
        if (n - since > 1000) return true; if (n - t > limit) return false;
        await p.waitForTimeout(120);
      }
    };
    let whole = await stands(40_000); marks.push(Date.now());
    if (run) { await p.evaluate(run); whole = await stands(20_000) && whole; }
    // once along the whole way in the same steps, so that every tile it needs is there, and back
    await p.evaluate(async ([count, angle]) => {
      const m = window.atlas.map, from = m.getBearing(), t = Date.now();
      for (let i = 1; i <= count; i++) { m.jumpTo({ bearing: from + i * angle }); do { m.redraw(); await new Promise((ok) => setTimeout(ok, 0)); } while (!m.areTilesLoaded() && Date.now() - t < 30_000); }
      m.jumpTo({ bearing: from });
    }, [STEPS, ANGLE]);
    whole = await stands(15_000) && whole;
    marks.push(Date.now());
    const [r, still, calm, lost] = await p.evaluate(async ([count, angle]) => {
      const m = window.atlas.map, d = window.atlasTowns?.deep, P = window.probe, rest = () => new Promise((ok) => { const c = new MessageChannel(); c.port1.onmessage = ok; c.port2.postMessage(0); });
      let calm = true;
      /** One picture that counts. Those that the map draws by itself in between do not. */
      const picture = () => { P.on = true; m.redraw(); P.on = false; };
      /** Pictures that are not counted, until everything for this place is here. The clock of the page stands. */
      const settle = async () => {
        const t = Date.now();
        while (!m.areTilesLoaded() || d?.busy || d?.waiting?.length) { m.redraw(); await rest(); if (Date.now() - t > 15_000) { calm = false; break; } }
      };
      window.probeClock = performance.now();
      // The town takes balconies until its budget is full, in the order in which they arrive: once more from nothing, one after the other, so that it is always the same set.
      if (d?.cells && d.plan) { d.plan.workers = 0.5; for (const c of d.cells.values()) c.detail?.forEach((x, i) => { if (x && x !== 'wait') { d.free(x); c.detail[i] = null; } }); }
      await settle();
      // The ground of the warming up is forgotten: every piece that comes into the view is then painted once, never by chance not at all.
      m.terrain?.tileManager?.releaseAllRTT?.(); for (let i = 0; i < 3; i++) { m.redraw(); await rest(); await settle(); }
      const N = {}, S = m.style; for (const k of ['moveLayer', 'setPaintProperty', 'setLayoutProperty', 'setFilter', 'addLayer', 'removeLayer', 'setLight', 'setSky']) { const f = S[k]?.bind(S); if (f) S[k] = (...a) => { const id = k + ':' + (typeof a[0] === 'string' ? a[0] : a[0]?.id) + ':' + (k.startsWith('set') ? String(a[1]).slice(0, 30) : ''); N[id] = (N[id] ?? 0) + 1; return f(...a); }; }
      let st = 0; const E = {}; S.on('data', (e) => { if (e.dataType === 'style') st++; else if (e.tile) E[e.sourceId] = (E[e.sourceId] ?? 0) + 1; });
      P.start(); P.on = false;
      for (let i = 0; i < count; i++) { window.probeClock += 33; m.jumpTo({ bearing: m.getBearing() + angle }); picture(); await rest(); await settle(); }
      const turning = P.stop();
      console.log('DIAG ' + JSON.stringify({ st, E, N, reasons: turning.reasons, tiles: turning.landTiles, painted: turning.groundPictures, stacks: turning.stacks?.length }));
      // the first picture at rest draws the shadows again
      if (d?.shadow) d.shadow.key = ''; window.probeClock += 1000; P.start(); m.redraw();
      const still = P.stop(), size = (x) => (x && x !== 'wait' ? x.bytes ?? 0 : 0);
      // what the town has given to the chip and can no longer free: depends on the moment, so it is told apart from the memory that is needed
      const lost = d?.cells ? d.stats.bytes - [...d.cells.values()].reduce((n, c) => n + size(c.mesh) + size(c.roads) + c.detail.reduce((k, x) => k + size(x), 0), 0) - d.monuments.list.reduce((n, x) => n + size(x.mesh), 0) : 0;
      return [turning, still, calm, lost];
    }, [STEPS, ANGLE]);
    whole &&= calm; marks.push(Date.now());
    return { name: view.name, whole, asked, phases: marks.slice(1).map((t, i) => Math.round((t - marks[i]) / 100) / 10), triangles: r.triangles, calls: r.draws, textureMB: r.textureMB, bufferMB: Math.round(r.bufferMB - lost / 1e6), groundPictures: r.groundPictures, restTriangles: still.triangles, reasons: r.reasons, passes: r.passes, restPasses: still.passes, lostMB: Math.round(lost / 1e6), errors: [...errors] };
  } finally { await c.close().catch(() => undefined); server.closeAllConnections?.(); server.close(); }
}

const begin = Date.now(), results = {}, todo = [...VIEWS]; let port = Number(process.env.PORT ?? 4300 + (process.pid % 500));
const LIMIT = 150_000, soon = (f) => { let t; return Promise.race([f, new Promise((_, no) => { t = setTimeout(() => no(new Error('took too long')), LIMIT); })]).finally(() => clearTimeout(t)); };
await Promise.all(Array.from({ length: pages }, async () => {
  for (let v; (v = todo.shift());) for (let tries = 0; tries < 2 && !results[v.name]?.whole; tries++) {
    const t = Date.now();
    try { results[v.name] = { ...(await soon(measure(v, port++))), seconds: Math.round((Date.now() - t) / 1000) }; } catch (e) { results[v.name] ??= { name: v.name, failed: String(e).split('\n')[0].slice(0, 200) }; }
  }
}));
await browser.close();

const lines = [], say = (s = '') => { lines.push(s); console.log(s); }, number = (n) => (n === undefined ? '-' : n.toLocaleString('en-US'));
let over = 0, missing = 0, missed = 0;
say(`${'view'.padEnd(11)} ${'value'.padEnd(15)} ${'measured'.padStart(11)} ${'limit'.padStart(11)}  share`);
for (const v of VIEWS) {
  const r = results[v.name], s = stored.views[v.name], bad = [];
  if (r.failed || !r.whole) { missing++; say(`${v.name.padEnd(11)} NOT MEASURED: ${r.failed ?? 'the scene never came to rest'}`); if (r.failed) continue; }
  for (const k of Object.keys(VALUES)) {
    const limit = s?.limits[k], target = targetOf(v)[k], share = limit === undefined ? '' : `${Math.round((r[k] / limit) * 100)} %`, much = limit !== undefined && r[k] > limit;
    if (much) { bad.push(k); over++; } if (target !== undefined && r[k] > target) missed++;
    say(`${v.name.padEnd(11)} ${k.padEnd(15)} ${number(r[k]).padStart(11)} ${number(limit).padStart(11)}  ${share.padStart(5)}${much ? '  OVER' : ''}${target !== undefined && r[k] > target ? `  misses the target ${number(target)}` : ''}`);
  }
  if (bad.length && s && !write) for (const [part, key, list] of [['turning', 'passes', r.passes], ['at rest', 'restPasses', r.restPasses]]) {
    if (key === 'restPasses' && !bad.includes('restTriangles')) continue;
    const byCalls = key === 'passes' && !bad.includes('triangles') && bad.includes('calls') ? 1 : 0, was = s[key] ?? {}, now = Object.fromEntries(list.map((x) => [x.name, [x.triangles, x.draws]]));
    const grown = [...new Set([...Object.keys(now), ...Object.keys(was)])].map((n) => [n, (now[n]?.[byCalls] ?? 0) - (was[n]?.[byCalls] ?? 0)]).sort((a, b) => b[1] - a[1])[0];
    if (grown?.[1] > 0) say(`${' '.repeat(12)}grew most (${part}): ${grown[0]}, + ${number(+grown[1].toFixed(1))} ${byCalls ? 'calls' : 'triangles'} for each picture (stored ${number(was[grown[0]]?.[byCalls] ?? 0)})`);
  }
  if (bad.includes('groundPictures') && Object.keys(r.reasons).length) say(`${' '.repeat(12)}ground painted again because of: ${JSON.stringify(r.reasons)}`);
  if (r.lostMB > 0) say(`${' '.repeat(12)}besides, ${r.lostMB} MB of buffers of the town are lost: loaded twice, never freed`);
  if (r.errors.length) say(`${' '.repeat(12)}errors in the page: ${r.errors.slice(0, 3).join(' | ')}`);
}
say(`${VIEWS.length} views in ${Math.round((Date.now() - begin) / 1000)} s: ${over} over the limit, ${missing} not measured, ${missed} above the targets of the order`);
if (over && !write) say('If the growth is wanted: node tests/real/budget.mjs --write, look at the difference of budget.json, and say why in the commit.');
if (out) { mkdirSync(out, { recursive: true }); writeFileSync(join(out, 'budget-report.json'), JSON.stringify(results, null, 1)); }
if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, `\`\`\`\n${lines.join('\n')}\n\`\`\`\n`);
if (write) {
  if (missing || run) { console.error('nothing stored: every view has to be measured, and without --run'); process.exit(2); }
  const keep = (list) => Object.fromEntries(list.filter((x) => x.triangles >= 500 || x.draws >= 1).map((x) => [x.name, [x.triangles, x.draws]]));
  for (const v of VIEWS) {
    const r = results[v.name], t = targetOf(v), limits = {};
    for (const [k, least] of Object.entries(VALUES)) { const more = Math.max(r[k] * ROOM, r[k] + least), l = t[k] !== undefined && r[k] <= t[k] ? Math.min(more, t[k]) : more; limits[k] = k === 'groundPictures' ? +l.toFixed(2) : Math.ceil(l); }
    stored.views[v.name] = { limits, measured: Object.fromEntries(Object.keys(VALUES).map((k) => [k, r[k]])), passes: keep(r.passes), restPasses: keep(r.restPasses) };
  }
  stored.about = 'Limits of one picture in each view: tests/real/budget.mjs --write. passes: [triangles, calls] for each picture.';
  writeFileSync(FILE, JSON.stringify(stored, null, 1).replace(/\[\s+([\d.]+),\s+([\d.]+)\s+\]/g, '[$1, $2]') + '\n'); say(`stored in ${FILE}`);
}
process.exit(missing ? 2 : over && !write ? 1 : 0);

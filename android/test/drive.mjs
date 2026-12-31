// Drives the app in the emulator and writes down what happened. node drive.mjs PROBE.apk OUT-FOLDER
// Talks to the phone through adb, to the page through the DevTools protocol of the WebView. No library.
// What it writes is public: no address, no position, never the account name (it knows it only to look for it).
import { execFile } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import http2 from 'node:http2';
import { homedir, loadavg } from 'node:os';
import net from 'node:net';

const [apk, out] = process.argv.slice(2), API = Number(process.env.API ?? 35), OLD = API < 35;
const PKG = 'in.bharatatlas.trial', OWNER = (process.env.GITHUB_REPOSITORY ?? '-/-').split('/')[0].toLowerCase();
const ADB = `${process.env.ANDROID_HOME}/platform-tools/adb`, BEGIN = Date.now(), BUDGET = (existsSync('android/MINUTES') ? Number(readFileSync('android/MINUTES', 'utf8')) : 34) * 60_000; // the file: a short trial of the tests themselves
const DARK_MINUTES = Number(process.env.DARK ?? 5); // screen off; 12.5 were proven on Android 15 in run 52922952328
const ONLY = existsSync('android/ONLY') ? new RegExp(readFileSync('android/ONLY', 'utf8').trim(), 'i') : null; // the file: a trial of some tests
mkdirSync(out, { recursive: true });
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
const run = (cmd, args, ms = 30_000, raw = false) => new Promise((ok) => execFile(cmd, args, { timeout: ms, maxBuffer: 64e6, encoding: raw ? 'buffer' : 'utf8' }, (e, so, se) => ok(raw ? so : `${so}${e ? se : ''}`)));
const adb = (...a) => run(ADB, a);
const sh = (line, ms) => run(ADB, ['shell', line], ms);
/** For everything that is written: no address, no exact position, no account name. */
const clean = (s) => String(s).replace(/https?:\/\/[^\s"')]+/g, '<address>').replace(/[\w.-]+\.(github\.io|github\.com)\S*/gi, '<address>').replace(/-?\d{1,3}\.\d{4,}/g, '<number>').replace(new RegExp(OWNER.replace(/[^\w-]/g, '.'), 'gi'), '***');

const report = { api: API, tests: [], facts: {} };
let leaks = 0, deaths = 0, falls = 0, stuck = 0, ends = 0;
const save = () => writeFileSync(`${out}/report.json`, clean(JSON.stringify(report, null, 1)));
/**
 * The phone ends an app that does not take a key within five seconds. Read on 31 December from the phone's own record: the app's main thread waited for the thread that
 * draws, and that one for the pipe to the emulator, whose picture is made by the processor of this machine. Such an end is said and counted apart, and its test is tried once more.
 */
const byEmulator = (p) => !!p.did_not_answer && /syncAndDraw|DrawFrameTask/.test(p.did_not_answer.main.join(' ')) && /qemu_pipe|QemuPipe/.test(p.did_not_answer.drawing.join(' '));
async function test(name, f, again = false) {
  if (ONLY && !ONLY.test(name)) return;
  if (Date.now() - BEGIN > BUDGET) { report.tests.push({ name, ok: null, note: 'not tried: time was up' }); save(); return; }
  const t = { name, ok: false, seconds: 0, proof: {} }, since = Date.now();
  report.tests.push(t);
  // The app is gone since the test before (said there): one death must not make every later test red too.
  if (report.tests.length > 1 && !/installs|too old|do not keep/.test(name) && !(await sh(`pidof ${PKG}`)).trim()) { t.proof.started_again = true; cdp = null; await start(); await ready().then(ear).catch(() => undefined); }
  try { const r = await f(t.proof); t.ok = r === undefined ? true : r; } catch (e) { t.note = clean(e?.message ?? e).slice(0, 400); }
  t.seconds = Math.round((Date.now() - since) / 1000);
  const gone = (await run(ADB, ['logcat', '-d', '-s', 'Atlas:I'], 20_000)).split('\n').filter((l) => /renderer gone/.test(l)).map((l) => /crash \w+/.exec(l)?.[0]);
  if (gone.length > deaths) { // the process that draws the page has died: what the phone wrote about it
    t.proof.renderer_gone = gone.slice(deaths); deaths = gone.length;
    t.proof.last_words = (await run(ADB, ['logcat', '-d', '-b', 'crash', '-v', 'raw', '-t', '60'], 20_000)).split('\n').filter((l) => /signal|Abort|Cause|#0\d|oom|FATAL/i.test(l)).slice(-14).map((l) => clean(l).trim().slice(0, 150));
  }
  // The whole app gone (the drawing of a WebView runs inside it, so a fault there takes everything along): no Java crash tells of it.
  const died = (await run(ADB, ['logcat', '-d', '-b', 'system,crash', '-v', 'raw'], 30_000)).split('\n').filter((l) => l.includes(PKG) && /has died|Killing|>>>|Force finishing|exited due to|ANR in/.test(l) && !/force.?stop|stop in/i.test(l));
  if (died.length > falls) { t.proof.app_gone = died.slice(falls).slice(-5).map((l) => clean(l).trim().slice(0, 170)); falls = died.length; ends++; await waited(t.proof); t.proof.last_words ??= (await run(ADB, ['logcat', '-d', '-b', 'crash', '-v', 'raw', '-t', '80'], 20_000)).split('\n').filter((l) => /signal|Abort|Cause|#\d\d|FATAL/i.test(l)).slice(0, 16).map((l) => clean(l).trim().slice(0, 150)); }
  if (byEmulator(t.proof)) { stuck++; if (t.ok === false && !again) { t.ok = null; t.note = `the emulator's drawing stood still, tried once more; was: ${t.note}`; } }
  if (!t.ok) t.machine = { host_load: loadavg().map((x) => Math.round(x * 10) / 10), phone_load: (await sh('cat /proc/loadavg', 15_000)).trim().slice(0, 40), memory: (await sh('grep -E "MemTotal|MemAvailable" /proc/meminfo', 15_000)).replace(/\s+/g, ' ').trim(), busiest: (await sh('top -b -n 1 -m 5 -q -o %CPU,RES,NAME | head -6', 20_000)).trim().split('\n').map((x) => x.trim()) };
  console.log(`RESULT ${t.ok === null ? 'open  ' : t.ok ? 'passed' : 'FAILED'} ${name} (${t.seconds} s) ${clean(JSON.stringify(t.proof)).slice(0, t.proof.did_not_answer ? 9000 : 2600)} ${t.note ?? ''} ${t.machine ? clean(JSON.stringify(t.machine)) : ''}`);
  if (!t.ok) await shot(`failed-${report.tests.length}`).catch(() => undefined);
  save();
  if (t.ok === null && /tried once more/.test(t.note ?? '')) await test(name, f, true);
}
/** The phone took the app away because it did not answer: what its main thread, and the one that draws, stood at. From the phone's own record. */
let records = 0;
async function waited(p) {
  const all = (await run(ADB, ['shell', 'dumpsys dropbox --print data_app_anr'], 30_000)).split(/\n=+\n/).filter((x) => x.includes(`Process: ${PKG}`));
  if (all.length <= records) return;
  records = all.length; const text = all.at(-1), of = (name) => { const i = text.search(new RegExp(`^"${name}"`, 'm')); return i < 0 ? [] : text.slice(i, i + 6000).split('\n\n')[0].split('\n').filter((l) => /^"|^ +(at|native:|- (waiting|locked|sleeping))/.test(l)).slice(0, 26).map((l) => clean(l).trim().slice(0, 170)); };
  p.did_not_answer = { why: clean(/^Subject:.*$/m.exec(text)?.[0] ?? '').slice(0, 260), load: (/^Load:.*$/m.exec(text)?.[0] ?? '').slice(0, 80), main: of('main'), drawing: of('RenderThread').slice(0, 16) };
}
const must = (x, what) => { if (!x) throw new Error(what); return x; };
async function until(f, ms, what, pause = 700) {
  const end = Date.now() + ms;
  for (;;) { const x = await f().catch(() => null); if (x) return x; if (Date.now() > end) throw new Error(`not within ${Math.round(ms / 1000)} s: ${what}`); await wait(pause); }
}

// ---------- the page ----------
let cdp = null;
class Page {
  static async open() {
    const pids = (await sh(`pidof ${PKG}`)).trim().split(/\s+/), list = await sh('cat /proc/net/unix');
    const pid = pids.find((p) => p && list.includes(`webview_devtools_remote_${p}`));
    if (!pid) throw new Error('no page to talk to');
    await adb('forward', 'tcp:9222', `localabstract:webview_devtools_remote_${pid}`);
    const all = await (await fetch('http://127.0.0.1:9222/json', { signal: AbortSignal.timeout(5000) })).json(), one = all.find((x) => x.type === 'page');
    must(one, 'no page in the list');
    const p = new Page(); p.n = 0; p.open = new Map(); p.box = JSON.parse(one.description || '{}');
    p.ws = new WebSocket(one.webSocketDebuggerUrl);
    await new Promise((ok, no) => { p.ws.onopen = ok; p.ws.onerror = () => no(new Error('the page does not answer')); setTimeout(() => no(new Error('the page does not answer')), 5000); });
    p.ws.onmessage = (m) => { const d = JSON.parse(m.data), w = p.open.get(d.id); if (w) { p.open.delete(d.id); w(d); } };
    p.ws.onclose = () => { p.dead = true; for (const w of p.open.values()) w({ error: { message: 'closed' } }); };
    return p;
  }
  send(method, params = {}, ms = 20_000) {
    return new Promise((ok, no) => {
      if (this.dead) { no(new Error('closed')); return; }
      const id = ++this.n, t = setTimeout(() => { this.open.delete(id); no(new Error(`${method}: no answer`)); }, ms);
      this.open.set(id, (d) => { clearTimeout(t); if (d.error) no(new Error(d.error.message)); else ok(d.result); });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
}
async function page() { if (!cdp || cdp.dead) cdp = await Page.open(); return cdp; }
async function js(code, ms = 40_000) {
  const r = await (await page()).send('Runtime.evaluate', { expression: `(async () => { ${code} })()`, awaitPromise: true, returnByValue: true, userGesture: true }, ms);
  if (r.exceptionDetails) throw new Error(`page: ${r.exceptionDetails.exception?.description ?? r.exceptionDetails.text}`.slice(0, 300));
  return r.result.value;
}
/** Listens in the page: positions, spoken phrases, the 250 ms beat of a trip, minute by minute. */
const EAR = `if (!window.__t) {
  const t = window.__t = { positions: 0, late: {}, states: {}, busy: { sum_ms: 0, longest_ms: 0, over_1_s: 0 }, speed: 0, heading: 0, spoken: {}, said: [], ticks: {}, pos: {}, wrapped: false }, min = () => Math.floor(Date.now() / 60000);
  const si = window.setInterval.bind(window);
  window.setInterval = (f, ms, ...a) => ms === 250 && typeof f === 'function' ? si(() => { const m = min(); t.ticks[m] = (t.ticks[m] || 0) + 1; f(...a); }, 250) : si(f, ms, ...a);
  const wrap = () => { const p = window.atlasPhone; if (t.wrapped || !p || typeof p.on !== 'function') return; const on = p.on; try { p.on = (k, v) => {
      if (k === 'position' && (v.n === undefined || v.n !== t.n)) { t.n = v.n; const now = Date.now(); if (t.at) t.gap = Math.max(t.gap || 0, now - t.at); t.at = now; const late = now - v.time; if (t.positions > 2) { t.lag = Math.max(t.lag || 0, late); const c = late < 1000 ? 'under_1_s' : late < 2000 ? 'under_2_s' : late < 4000 ? 'under_4_s' : late < 8000 ? 'under_8_s' : 'older'; t.late[c] = (t.late[c] || 0) + 1; } t.positions++; if (v.speed != null) t.speed++; if (v.heading != null) t.heading++; t.got = [v.speed, v.heading, v.accuracy]; const m = min(); t.pos[m] = (t.pos[m] || 0) + 1; }
      if (k === 'spoken') t.spoken[v.what] = (t.spoken[v.what] || 0) + 1;
      return on.call(p, k, v); }; t.wrapped = p.on !== on; } catch (e) { t.why = String(e); } };
  si(() => { const s = document.querySelector('.nv')?.dataset.state; if (s) t.states[s] = (t.states[s] || 0) + 1; }, 500);
  try { new PerformanceObserver((l) => { for (const e of l.getEntries()) { const d = Math.round(e.duration); t.busy.sum_ms += d; t.busy.longest_ms = Math.max(t.busy.longest_ms, d); if (d > 1000) t.busy.over_1_s++; } }).observe({ type: 'longtask' }); } catch { /* old */ }
  wrap(); const again = si(() => { wrap(); if (t.wrapped) clearInterval(again); }, 100);
  const s = window.speechSynthesis; if (s) { const speak = s.speak.bind(s); try { s.speak = (u) => { if (u.volume > 0) t.said.push([Date.now(), u.text, u.lang, u.voice ? u.voice.name : null]); return speak(u); }; } catch (e) { t.why2 = String(e); } }
}`;
async function ear() { const p = await page(); await p.send('Page.enable').catch(() => undefined); await js(`${EAR}; return true`); }
async function start() {
  await sh(`am start -W -n ${PKG}/.MainActivity`); await wait(4000);
  if ((await sh(`pidof ${PKG}`)).trim()) return;
  // Not there: said in the report, with what the phone wrote about a crash, and tried once more.
  report.facts.started_twice = [...(report.facts.started_twice ?? []), (await run(ADB, ['logcat', '-d', '-b', 'crash', '-t', '12'], 20_000)).includes(PKG) ? 'after a crash' : 'no crash in the log'];
  await sh(`am start -W -n ${PKG}/.MainActivity`);
}
/** The page's storage is written to the disk some seconds late; a phone does not kill an app in the very second of a change either. */
async function stop() { await wait(7000); await sh(`am force-stop ${PKG}`); cdp = null; }
const ready = (ms = 90_000) => until(() => js(`return document.documentElement.dataset.ready === 'yes' && !!window.atlasTravel`), ms, 'data-ready=yes');
const trip = () => js(`const n = document.querySelector('.nv'); if (!n) return null; const x = (q) => n.querySelector(q)?.innerText.replace(/\\s+/g, ' ').trim() ?? ''; return { state: n.dataset.state, sign: x('.nv-sign'), left: x('.nv-left'), speed: x('.nv-speed strong') }`);
/** "12 km" and the like, in metres. */
const metres = (text) => { const m = /([\d.,]+)\s*(km|m)\b/i.exec((text ?? '').replace(/^.*?(min|h)\b/i, '')) ?? [...(text ?? '').matchAll(/([\d.,]+)\s*(km|m)\b/gi)].at(-1); return m ? Number(m[1].replace(/,/g, '')) * (m[2].toLowerCase() === 'km' ? 1000 : 1) : null; };
const heard = () => js('return window.__t');
/** What the page and the phone did in a stretch of a drive: begin with fresh(), read with stretch(). */
const fresh = () => js(`const t = window.__t; Object.assign(t, { gap: 0, lag: 0, late: {}, states: {}, busy: { sum_ms: 0, longest_ms: 0, over_1_s: 0 }, from: Date.now(), was: JSON.parse(AtlasNative.info()) }); return true`);
const stretch = () => js(`const t = window.__t, i = JSON.parse(AtlasNative.info()); return { seconds: Math.round((Date.now() - t.from) / 1000), states: t.states, late: t.late, longest_gap_ms: t.gap, oldest_ms: t.lag, busy: t.busy, requests: i.asked - t.was.asked, left_to_the_net: i.outside - t.was.outside }`);

/** A finger on something in the page. */
async function tap(find, what) {
  const r = await until(() => js(`const e = ${find}; if (!e) return null; e.scrollIntoView({ block: 'center' }); await new Promise((r) => setTimeout(r, 250)); const b = e.getBoundingClientRect(); return b.width ? [b.x + b.width / 2, b.y + b.height / 2, devicePixelRatio] : null`), 25_000, what);
  await adb('forward', '--list'); const box = (await Page.open().then((p) => { p.ws.close(); return p.box; }).catch(() => cdp.box)) ?? {};
  await sh(`input tap ${Math.round((box.screenX ?? 0) + r[0] * r[2])} ${Math.round((box.screenY ?? 0) + r[1] * r[2])}`);
  await wait(600);
}
const button = (words) => `[...document.querySelectorAll('button')].find((b) => /${words}/i.test(b.innerText))`;

// ---------- the phone around it ----------
async function window_() { await sh('rm -f /sdcard/u.xml; uiautomator dump /sdcard/u.xml', 20_000); return await sh('cat /sdcard/u.xml'); }
const nodes = (xml) => [...xml.matchAll(/<node [^>]*>/g)].map((m) => ({ text: /\btext="([^"]*)"/.exec(m[0])?.[1] ?? '', id: /resource-id="([^"]*)"/.exec(m[0])?.[1] ?? '', pkg: /package="([^"]*)"/.exec(m[0])?.[1] ?? '', at: /bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"/.exec(m[0])?.slice(1).map(Number) }));
const press = (n) => sh(`input tap ${(n.at[0] + n.at[2]) >> 1} ${(n.at[1] + n.at[3]) >> 1}`);
/** Answers the app's own explanations and the phone's questions. Gives back what was asked. */
async function answer(yes, ms = 12_000, leaveHints = false) {
  const asked = [], last = Date.now() + ms + 60_000; let end = Date.now() + ms;
  while (Date.now() < end) {
    const from = Date.now(), seen = await window_(); if (!seen.includes('<node') && Date.now() < last) end += Date.now() - from + 700; // the phone could not say what is on the screen: that time does not count
    const all = nodes(seen), system = all.filter((n) => /permission_(allow|deny)/.test(n.id));
    let b;
    if (system.length) {
      const text = all.find((n) => /permission_message/.test(n.id))?.text;
      b = yes ? system.find((n) => /allow_foreground_only/.test(n.id)) ?? system.find((n) => /allow_button/.test(n.id)) : system.find((n) => /deny/.test(n.id));
      asked.push(`phone: ${clean(text)}`);
    } else {
      const own = all.filter((n) => n.pkg === PKG && /android:id\/button[123]/.test(n.id));
      if (own.length) {
        const text = all.filter((n) => /android:id\/(message|alertTitle)/.test(n.id)).map((n) => n.text).join(' '), later = own.find((n) => n.id.endsWith('button2')), battery = /battery|no telugu voice|బ్యాటరీ|తెలుగు వాయిస్/i.test(text);
        asked.push(`app: ${clean(text).slice(0, 220)}`);
        if (battery && leaveHints) return [...asked, 'left open']; // the app must take it away by itself when the car moves
        b = battery && later ? later : own.find((n) => n.id.endsWith('button1')) ?? own[0];
      }
    }
    if (b?.at) { if (asked.length === 1) await shot(`asked-${yes ? 'yes' : 'no'}`, true); await press(b); await wait(900); end = Math.max(end, Date.now() + 9000); /* often another one follows */ } else await wait(700);
  }
  return asked;
}
/** A picture, only if nothing on the screen names the account or shows an address. */
async function shot(name, native = false) {
  const text = [];
  try { text.push(await js('return document.documentElement.innerText + " " + document.title + " " + [...document.querySelectorAll("input")].map((i) => i.value).join(" ")', 6000)); } catch { /* no page */ }
  if (native || !text.length) { const x = await window_(); if (x.includes('<node')) text.push(nodes(x).map((n) => n.text).join(' ')); }
  if (!text.length) { report.facts.pictures_held_back = (report.facts.pictures_held_back ?? 0) + 1; return; }
  const all = text.join(' ').toLowerCase();
  if (all.includes(OWNER)) { leaks++; report.facts.name_on_screen = [...(report.facts.name_on_screen ?? []), name]; return; }
  if (/github\.(io|com)|err_[a-z_]+|webpage not available/.test(all)) { report.facts.address_on_screen = [...(report.facts.address_on_screen ?? []), name]; return; }
  const png = await run(ADB, ['exec-out', 'screencap', '-p'], 20_000, true);
  if (png.length < 1000) return;
  writeFileSync(`${out}/${name}.png`, png);
}
const service = async () => { const d = await sh(`dumpsys activity services ${PKG}`); return { runs: /DriveService/.test(d), line: clean(/isForeground=true[^\n]*/.exec(d)?.[0] ?? '').slice(0, 90), foreground: /isForeground=true/.test(d) }; };
async function notice() {
  const d = await sh('dumpsys notification --noredact'), part = d.split('NotificationRecord(').find((x) => x.includes(`pkg=${PKG}`));
  return part ? { title: /android\.title=\w+ \((.*)\)/.exec(part)?.[1] ?? '', text: /android\.text=\w+ \((.*)\)/.exec(part)?.[1] ?? '' } : null;
}
const wakeful = async () => /mWakefulness=(\w+)/.exec(await sh('dumpsys power'))?.[1];
const locks = async () => /_WAKE_LOCK\s+'atlas:drive'/.test(await sh('dumpsys power'));
const talking = async () => { const d = await sh('dumpsys audio'); return { players: (d.match(/USAGE_ASSISTANCE_NAVIGATION_GUIDANCE/g) ?? []).length, started: /state:started[^\n]*USAGE_ASSISTANCE_NAVIGATION_GUIDANCE|USAGE_ASSISTANCE_NAVIGATION_GUIDANCE[^\n]*state:started/.test(d) }; };
const net_ = async (on) => { await sh(`cmd connectivity airplane-mode ${on ? 'disable' : 'enable'}`); await wait(on ? 9000 : 4000); };
const online = async () => /^\d+ (packets|bytes)|1 received/m.test(await sh('ping -c 1 -W 3 8.8.8.8')) ;

// ---------- positions, played into the emulator once a second ----------
class Player {
  constructor(route) { Object.assign(this, route); this.s = 0; this.n = 0; }
  /** The emulator's own interface takes speed and direction; the older console knows no direction and would say north all the time. */
  async connect(plain = false) {
    if (!plain) try {
      this.h = http2.connect('http://127.0.0.1:8554'); this.h.on('error', () => undefined);
      const p = this.at(0); must((await this.set(p, 0)) === '0', 'refused'); this.way = 'grpc'; return;
    } catch { this.h?.destroy(); this.h = null; }
    this.way = 'console, without direction';
    this.c = net.connect(5554, '127.0.0.1'); this.c.on('error', () => undefined); this.c.on('data', () => undefined);
    await wait(800);
    try { this.c.write(`auth ${readFileSync(`${homedir()}/.emulator_console_auth_token`, 'utf8').trim()}\n`); } catch { /* no word needed */ }
    await wait(300);
  }
  at(s) {
    let i = 0; while (i < this.dist.length - 2 && this.dist[i + 1] <= s) i++;
    const a = this.line[i], b = this.line[i + 1], q = Math.min(1, (s - this.dist[i]) / Math.max(0.01, this.dist[i + 1] - this.dist[i]));
    return { lon: a[0] + (b[0] - a[0]) * q, lat: a[1] + (b[1] - a[1]) * q, dir: (Math.atan2((b[0] - a[0]) * Math.cos(a[1] * Math.PI / 180), b[1] - a[1]) * 180 / Math.PI + 360) % 360, v: (this.dist[i + 1] - this.dist[i]) / Math.max(0.01, this.time[i + 1] - this.time[i]) };
  }
  /** Measured: this interface takes the speed in knots, whatever its description says. */
  set(p, v) {
    const b = Buffer.alloc(5 + 9 * 5 + 2); let i = 5;
    for (const [n, x] of [[2, p.lat], [3, p.lon], [4, v * 1.944], [5, p.dir], [6, 20]]) { b[i++] = (n << 3) | 1; b.writeDoubleLE(x, i); i += 8; }
    b[i++] = 7 << 3; b[i++] = 10; b.writeUInt32BE(i - 5, 1);
    return new Promise((ok, no) => {
      const q = this.h.request({ ':method': 'POST', ':path': '/android.emulation.control.EmulatorController/setGps', 'content-type': 'application/grpc', te: 'trailers' }); let s = null;
      const t = setTimeout(() => { q.close(); no(new Error('late')); }, 4000);
      q.on('response', (h) => { s = h['grpc-status'] ?? s; }); q.on('trailers', (h) => { s = h['grpc-status'] ?? s; }); q.on('error', no); q.on('data', () => undefined); q.on('end', () => { clearTimeout(t); ok(s); }); q.end(b);
    });
  }
  say() { const p = this.at(this.s); this.last = p; if (this.h) { this.n++; void this.set(p, this.off ? 0 : p.v).catch(() => { this.lost = (this.lost ?? 0) + 1; }); return p; } this.c.write(`geo fix ${p.lon.toFixed(6)} ${p.lat.toFixed(6)} 20 10 ${this.off ? 0 : (p.v * 1.944).toFixed(1)}\n`); this.n++; return p; }
  begin() { let t = Date.now(); this.timer = setInterval(() => { const now = Date.now(), p = this.say(); if (!this.off) this.s = Math.min(this.metres - 5, this.s + p.v * ((now - t) / 1000)); t = now; }, 1000); }
  end() { clearInterval(this.timer); this.c?.destroy(); this.h?.destroy(); }
}
const A = [80.6238, 16.5192], B = [80.4542, 16.2915]; // middles of two towns
async function route(points) {
  await js(`await window.atlasTravel.go(${JSON.stringify(points)}, 'car'); return true`, 60_000);
  return until(() => js(`const r = window.atlasTravel.get().route; return r ? { line: r.line, dist: [...r.dist], time: [...r.time], metres: r.metres, steps: r.steps.length, engine: r.engine } : null`), 30_000, 'a route');
}
async function begin() {
  await js('window.atlasTravel.open(); return true'); await wait(1500);
  for (begin.pressed = 1; ; begin.pressed++) { // while the phone is busy a press can count as a long one, which presses nothing
    await tap(`document.querySelector('.tv-go')`, 'the button Start');
    if (await until(() => js(`return !!document.querySelector('.nv-honest, .nv')`), 8000, '').catch(() => false) || begin.pressed === 3) break;
  }
  // On a slow machine the words before the start come later than a second: looked at too early, they were never answered (run 52930458724).
  await until(() => js(`return !!document.querySelector('.nv-honest, .nv')`), 20_000, 'the words before the start, or the drive');
  if (await js(`return !!document.querySelector('.nv-honest')`)) { await shot('before-the-drive'); await tap(`document.querySelector('.nv-honest .nv-go')`, 'Understood, start'); }
}
/** What the map says it draws: the route and roads. The colour of the picture is counted in collect.py. */
const drawn = () => js(`const m = window.atlas.map, l = m.getStyle().layers, all = m.queryRenderedFeatures(), id = (f) => f.layer.id, own = l.filter((x) => /^nav/.test(x.id) || /^nav/.test(x.source ?? '')); return { zoom: Math.round(m.getZoom() * 10) / 10, route_layers: own.map((x) => x.id + (x.layout?.visibility === 'none' ? ' hidden' : '')), route_drawn: all.filter((f) => own.some((x) => x.id === id(f))).length, roads: all.filter((f) => /road|street|highway|path/i.test(id(f) + ' ' + (f.sourceLayer ?? ''))).length, all: all.length, context_lost: !!m.painter?.context?.gl?.isContextLost?.() }`);
const ended = () => js(`return !document.querySelector('.nv')`);
async function finish(p = {}) {
  p.end_pressed = 0;
  while (p.end_pressed < 3) {
    await tap(`document.querySelector('.nv-end') ?? document.querySelector('.nv-two:not(.nv-ending) .nv-go')`, 'the button End'); p.end_pressed++;
    if (await until(() => js(`return !document.querySelector('.nv') || !!document.querySelector('.nv-ending')`), 5000, '').catch(() => false)) break; // the press arrived
  }
  await until(ended, 20_000, 'the end of the trip');
}

// ================= the tests =================
// Without hide_error_dialogs a slow start screen of the emulator ("Pixel Launcher isn't responding") lies over the app for the whole test. Our own ANRs are read from the log.
await sh('settings put global hide_error_dialogs 1; settings put global window_animation_scale 0; settings put global transition_animation_scale 0; settings put global animator_duration_scale 0; settings put secure immersive_mode_confirmations confirmed; settings put system screen_off_timeout 1800000; settings put secure location_mode 3; logcat -G 16M; logcat -c');
await sh('settings put global hidden_api_policy 1; input keyevent 82; wm dismiss-keyguard');
report.facts.webview = /versionName=(\S+)/.exec(await sh('dumpsys package com.google.android.webview'))?.[1] ?? /versionName=(\S+)/.exec(await sh('dumpsys package com.android.webview'))?.[1];
report.facts.android = (await sh('getprop ro.build.version.release')).trim();
let player = null, planned = null, region = null;

if (parseInt(report.facts.webview) < 100) {
  await test('WebView too old: the app says so in both languages, no crash', async (p) => {
    p.webview = report.facts.webview; must(/Success/.test(await run(ADB, ['install', '-r', apk], 180_000)), 'not installed'); await start(); await wait(8000);
    p.said = nodes(await window_()).filter((n) => n.pkg === PKG && n.text).map((n) => n.text.slice(0, 420)); await shot('1-too-old', true); p.alive = !!(await sh(`pidof ${PKG}`)).trim();
    must(/too old/i.test(p.said.join(' ')) && /[\u0c00-\u0c7f]/.test(p.said.join(' ')), 'no such note'); must(p.alive, 'the app has ended');
  });
  report.note = 'The page needs Chrome 100; phones get it from the store, this picture of an old phone does not have it.';
} else {
await test('installs and starts', async (p) => {
  p.install = (await run(ADB, ['install', '-r', apk], 180_000)).trim().split('\n').at(-1);
  must(/Success/.test(p.install), p.install);
  // The first start asks GitHub for the address of the site. Without a name GitHub answers 60 questions an hour for one address of the net, and the machines
  // of GitHub share theirs: if none is left, the test writes down the address that the answer would give. Said in the report; the question itself is then not tested.
  p.questions_left = await fetch('https://api.github.com/rate_limit', { headers: { 'user-agent': 'atlas-trial' }, signal: AbortSignal.timeout(10_000) }).then(async (r) => (await r.json()).resources.core.remaining, () => null);
  if (!(p.questions_left > 1)) {
    const [who, what] = process.env.GITHUB_REPOSITORY.split('/'), xml = `<?xml version='1.0' encoding='utf-8' standalone='yes' ?><map><string name="address">https://${who.toLowerCase()}.github.io/${what}/</string></map>`;
    await sh(`run-as ${PKG} sh -c 'mkdir -p shared_prefs; echo ${Buffer.from(xml).toString('base64')} | base64 -d > shared_prefs/atlas.xml'`); p.address_written_by_the_test = true;
  }
  const t = Date.now(); await start();
  await ready(120_000).catch(async (e) => { p.words_of_the_app = nodes(await window_()).filter((n) => n.pkg === PKG && n.text).map((n) => clean(n.text).slice(0, 160));
    // What the phone itself can do in this moment: name, line, clock. No answer is written down, only whether there was one.
    p.asked_for_the_address = (await run(ADB, ['logcat', '-d', '-s', 'Atlas:I'], 20_000)).split('\n').filter((l) => /no address/.test(l)).map((l) => l.replace(/^.*no address: /, '').trim());
    p.clock_wrong_by_s = Math.round(Number((await sh('date +%s')).trim()) - Date.now() / 1000);
    for (const h of ['api.github.com', 'www.google.com', '1.1.1.1']) (p.line ??= {})[h.replaceAll('.', '_')] = /made/.test(await sh(`echo | timeout 8 nc -w 6 ${h} 443 >/dev/null 2>&1 && echo made`, 15_000));
    p.networks = (await sh('dumpsys connectivity | grep "NetworkAgentInfo{" | head -4', 15_000)).split('\n').map((l) => [/(WIFI|CELLULAR|MOBILE)/.exec(l)?.[1], /&VALIDATED/.test(l) ? 'validated' : 'not validated', /created=(\S+)/.exec(l)?.[1]].filter(Boolean).join(' ')).filter((x) => x); throw e; }); p.ready_ms = Date.now() - t;
  await ear(); p.listening = (await heard()).wrapped; await wait(4000); await shot('1-start');
  p.info = JSON.parse(await js('return window.AtlasNative ? AtlasNative.info() : "null"'));
  p.tier = await js('return window.atlas?.quality?.tier');
  must(p.info, 'no AtlasNative in the page');
});
await test('second start is faster, a value in localStorage stays, no service worker', async (p) => {
  await js(`localStorage.setItem('trial-kept', 'yes'); return true`); await wait(1500);
  await stop(); const t = Date.now(); await start(); await ready(); p.ready_ms = Date.now() - t; await ear();
  p.kept = await js(`return localStorage.getItem('trial-kept')`); p.service_worker = await js(`return 'serviceWorker' in navigator`);
  must(p.kept === 'yes', 'localStorage was lost'); must(!p.service_worker, 'the page sees a service worker');
});
const search = async (word, p) => {
  await js(`window.atlas.select(null); window.atlas.openPanel('search'); return true`);
  await until(() => js(`const i = document.querySelector('[role=search] input'); if (!i) return false; i.focus(); return true`), 20_000, 'the search field');
  await wait(800); await sh(`input text ${word}`); await wait(1500);
  const typed = await js(`return document.querySelector('[role=search] input')?.value ?? ''`);
  if (typed !== word) { p.letters_lost = `${typed.length} of ${word.length} arrived`; await js(`const i = document.querySelector('[role=search] input'); i.focus(); i.select(); return true`); for (const c of word) { await sh(`input text ${c}`); await wait(250); } }
  p.first = await until(() => js(`const e = [...document.querySelectorAll('#base-hits li:not(.ask-offer)')].find((x) => /${word}/i.test(x.innerText)); return e ? e.innerText.replace(/\\s+/g, ' ') : null`), 20_000, 'a hit');
  await tap(`[...document.querySelectorAll('#base-hits li:not(.ask-offer)')].find((x) => /${word}/i.test(x.innerText))`, 'the first hit');
  const card = () => js(`return document.querySelector('.card h2')?.innerText || null`);
  p.card = await until(card, 12_000, 'the card').catch(async () => { // a finger that missed because the keyboard closed under it: a person presses once more
    p.pressed_twice = true; await shot(`missed-${word}`); await tap(`[...document.querySelectorAll('#base-hits li:not(.ask-offer)')].find((x) => /${word}/i.test(x.innerText))`, 'the first hit, once more'); return until(card, 25_000, 'the card');
  });
};
await test('search a town and open its card', async (p) => { await search('Guntur', p); await wait(3000); await shot('2-card'); must(/guntur/i.test(p.card), 'another card'); });
await test('voices of the phone', async (p) => {
  await wait(1500); const v = JSON.parse(await js('return AtlasNative.voices()'));
  p.english = v.filter((x) => x.lang.startsWith('en') && x.local).length; p.telugu = v.filter((x) => x.lang.startsWith('te') && x.local).length; p.only_with_net = v.filter((x) => !x.local).length;
  p.page_sees = await js('return speechSynthesis.getVoices().length');
  const lang = p.english ? 'en' : null; if (!lang) return null;
  const before = (await heard()).spoken.end ?? 0;
  await js(`const u = new SpeechSynthesisUtterance('In three hundred metres turn left, then keep right for one kilometre'); u.voice = speechSynthesis.getVoices().find((v) => v.lang.startsWith('en') && v.localService); u.lang = u.voice.lang; window.__end = null; u.onend = () => { window.__end = 'end'; }; u.onerror = (e) => { window.__end = 'error ' + (e.error || ''); }; speechSynthesis.speak(u); return true`);
  for (let i = 0; i < 12 && !p.heard_by_the_phone; i++) { await wait(400); const t = await talking(); if (t.started || t.players) p.heard_by_the_phone = t; }
  p.over = await until(() => js('return window.__end'), 25_000, 'the end of the phrase'); p.events = (await heard()).spoken;
  must(p.over === 'end' && (p.events.end ?? 0) >= before, `the phrase ended with ${p.over}`);
});
await test('position refused: the app says so and goes on', async (p) => {
  await js(`window.__geo = null; navigator.geolocation.getCurrentPosition(() => { window.__geo = 'position'; }, (e) => { window.__geo = 'error ' + e.code; }, { timeout: 60000 }); return true`);
  p.asked = await answer(false, 14_000);
  p.page_was_told = await until(() => js('return window.__geo'), 50_000, 'an answer to the page');
  p.still_works = await js('window.atlas.openPanel("layers"); await new Promise((r) => setTimeout(r, 900)); return !!document.querySelector(".panel, .plate")');
  await shot('3-refused', true);
  must(p.page_was_told === 'error 1', `the page got ${p.page_was_told}`); must(p.asked.length, 'nobody was asked');
});

await test('keeps a region (small)', async (p) => {
  await sh(`pm grant ${PKG} android.permission.ACCESS_COARSE_LOCATION; pm grant ${PKG} android.permission.ACCESS_FINE_LOCATION`);
  await stop(); await start(); await ready(); await ear();
  p.room_mb = Math.round(JSON.parse(await js('return AtlasNative.room()')).free / 1e6);
  await js(`window.atlas.openPanel('packs'); return true`);
  await until(() => js(`const s = document.querySelector('.pk select'); if (!s || ![...s.options].some((o) => o.value === 'd:506')) return false; s.value = 'd:506'; s.dispatchEvent(new Event('change')); return true`), 25_000, 'the list of districts');
  p.button = await until(() => js(`const b = document.querySelector('.pk [data-key=go]'); return b && !b.disabled && !b.hidden ? b.innerText : null`), 120_000, 'the size of the region').catch(async (e) => { p.dialog = clean(await js(`return document.querySelector('.pk')?.innerText ?? 'closed'`)).slice(0, 400); await js(`document.querySelector('.pk')?.close(); return true`).catch(() => undefined); /* it would lie over all tests that follow */ throw e; });
  await wait(500); await shot('4-region-choice'); await tap(`document.querySelector('.pk [data-key=go]')`, 'the button that keeps it');
  const t = Date.now();
  region = await until(async () => { const all = JSON.parse(await js('return AtlasNative.packs()')); p.now = all[0] && { state: all[0].state, part: all[0].part, mb: Math.round(all[0].bytes / 1e6) }; return all.find((x) => x.state === 'ready' && x.id === 'd:506'); }, 8 * 60_000, 'the region', 3000);
  p.seconds = Math.round((Date.now() - t) / 1000); p.mb = Math.round(region.bytes / 1e6);
  await shot('4-region'); await js(`document.querySelector('.pk')?.close(); return true`);
});

await test('a real drive begins', async (p) => {
  planned = await route([A, B]); p.km = Math.round(planned.metres / 100) / 10; p.steps = planned.steps; p.engine = planned.engine;
  await wait(2500); await shot('5-route');
  player = new Player(planned); await player.connect(); player.off = true; player.begin(); await wait(1500);
  await begin();
  p.asked = await answer(true, 20_000, true); p.hint_while_standing = p.asked.at(-1) === 'left open'; await shot('5b-hint-while-standing', true);
  player.off = false; const moving = Date.now();
  if (p.hint_while_standing) { await until(async () => !nodes(await window_()).some((n) => n.pkg === PKG && /android:id\/button[123]/.test(n.id)), 25_000, 'the question gone once the car moves'); p.hint_gone_after_s = Math.round((Date.now() - moving) / 1000); }
  await until(async () => (await trip())?.state === 'on', 40_000, 'the trip on the road').catch(async (e) => { const t = await heard(), q = player.last; p.played_by = player.way; p.speed_direction_accuracy = t.got; p.played = [q.v, q.dir]; p.trip = await trip(); throw e; });
  await wait(25_000);
  const t = await heard(), a = await trip(), q = player.last; p.played_by = player.way; p.speed_direction_accuracy = t.got?.map((x) => x && Math.round(x * 10) / 10); p.played = [Math.round(q.v * 10) / 10, Math.round(q.dir * 10) / 10]; p.trip = a; p.positions = t.positions; p.with_speed = t.speed; p.with_heading = t.heading; p.said = t.said.slice(-3).map((x) => x[1]); p.states = t.states; p.late = t.late; p.busy = t.busy;
  p.service = await service(); p.notice = await notice(); p.lock = await locks(); await shot('6-drive');
  must(p.service.foreground, 'no foreground service'); must(p.positions > 15, 'too few positions'); must(OLD || p.notice, 'no notice');
});
await test(`screen off for ${DARK_MINUTES} minutes`, async (p) => {
  must(player, 'no drive'); await sh('cmd battery unplug; dumpsys battery unplug');
  const a = await trip(), h = await heard(), s0 = player.s; must(a, 'no trip on the screen');
  await sh('input keyevent POWER'); await wait(3000); p.phone = await wakeful(); must(p.phone !== 'Awake', 'the screen is still on');
  await js('window.__t.gap = window.__t.lag = 0; return true'); const from = Date.now(), rows = [], signs = new Set(); let idle = null, sound = 0;
  while (Date.now() - from < DARK_MINUTES * 60_000) {
    await wait(10_000);
    const m = (Date.now() - from) / 60_000;
    if (!idle && m > DARK_MINUTES * 0.45) { idle = (await sh('dumpsys deviceidle force-idle')).trim().slice(0, 80); p.doze_at_minute = Math.round(m * 10) / 10; }
    if (idle && !p.out_of_doze_at && m > DARK_MINUTES * 0.8) { await sh('dumpsys deviceidle unforce'); p.out_of_doze_at = Math.round(m * 10) / 10; }
    const n = await notice(); if (n) signs.add(`${n.title} | ${n.text}`);
    if ((await talking()).started) sound++;
    const now = await trip().catch(() => null); if (now) rows.push([Math.round(m * 10) / 10, now.state, now.left]);
  }
  const b = await trip(), k = await heard(); p.doze = idle; p.before = a.left; p.after = b?.left; p.state = b?.state;
  const first = Math.floor(from / 60_000) + 1, last = Math.floor(Date.now() / 60_000) - 1, line = (o) => Array.from({ length: Math.max(0, last - first + 1) }, (_, i) => o[first + i] ?? 0);
  p.ticks_per_minute = line(k.ticks); p.longest_pause_ms = await js('return window.atlasTrip ? Math.round(window.atlasTrip.longest) : null'); p.positions_per_minute = line(k.pos); p.longest_gap_ms = k.gap; p.oldest_position_ms = k.lag; p.spoken = { start: (k.spoken.start ?? 0) - (h.spoken.start ?? 0), end: (k.spoken.end ?? 0) - (h.spoken.end ?? 0), error: (k.spoken.error ?? 0) - (h.spoken.error ?? 0) };
  p.said = k.said.slice(h.said.length).map((x) => `${Math.round((x[0] - from) / 1000)} s: ${x[1]}`).slice(0, 25); p.sound_seen = sound; p.notices = signs.size; p.notice_examples = [...signs].slice(-3);
  p.driven_m = Math.round(player.s - s0); p.page_m = Math.round((metres(a.left) ?? 0) - (metres(b?.left) ?? 0)); p.states = [...new Set(rows.map((r) => r[1]))]; p.still_off = await wakeful(); p.service = await service();
  await sh('input keyevent WAKEUP; wm dismiss-keyguard; dumpsys battery reset'); await wait(3500); await shot('7-after-the-dark');
  must(p.still_off !== 'Awake', 'the screen went on by itself'); must(p.service.foreground, 'the service had ended');
  must(p.states.includes('on') && p.state === 'on', `the trip was not on the road: ${p.states}`); must(p.page_m > p.driven_m * 0.5, 'the page hardly moved'); must(p.said.length, 'no sign was due or none was given to the voice');
  must(Math.abs(p.page_m - p.driven_m) < Math.max(1100, p.driven_m * 0.15), `the page came ${p.page_m} m, the car ${p.driven_m} m`);
  must(Math.min(...p.positions_per_minute) > 30, 'minutes with too few positions'); must(Math.min(...p.ticks_per_minute) >= 40, 'the beat of the page stood nearly still'); // slowed to one a second is good enough: 60
  must(p.notices > 1, 'the notice did not change'); must(!p.said.length || p.spoken.end > 0, 'nothing was spoken to its end');
});
await test('another app in front', async (p) => {
  must(player && await trip(), 'no trip'); await js('window.__t.gap = window.__t.lag = 0; return true'); const a = await trip(), n = (await heard()).positions, s0 = player.s;
  await sh('am start -a android.settings.SETTINGS'); await wait(3000); p.in_front = /(topResumedActivity|mResumedActivity)[^\n]* ([\w.]+)\//.exec(await sh('dumpsys activity activities'))?.[2];
  await wait(42_000); p.positions = (await heard()).positions - n; p.driven_m = Math.round(player.s - s0); p.before = a.left; p.after = (await trip()).left; p.notice = await notice();
  const g = await heard(); p.longest_gap_ms = g.gap; p.oldest_position_ms = g.lag; const q = Date.now();
  await start(); p.at_once = (await trip())?.state; p.back = await until(async () => (await trip())?.state === 'on' && 'on', 20_000, '').catch(async () => (await trip())?.state); p.on_again_after_s = Math.round((Date.now() - q) / 1000); await shot('8-back-from-another-app');
  must(!(p.in_front ?? '').includes(PKG), 'the app stayed in front'); must(p.positions > 30, 'positions stopped'); must(p.back === 'on', `the trip was ${p.back}`);
});
await test('renderer killed during a trip', async (p) => {
  must(player, 'no drive'); must(await trip(), 'no trip'); p.pid = (await sh(`pidof ${PKG}`)).trim();
  await (await page()).send('Page.crash', {}, 3000).catch(() => undefined); cdp?.ws.close(); cdp = null; await wait(5000);
  p.same_app = (await sh(`pidof ${PKG}`)).trim() === p.pid; const t = Date.now();
  await ready(60_000); p.page_again_s = Math.round((Date.now() - t) / 1000) + 5; await ear(); await wait(6000);
  p.trip = await until(async () => { const t = await trip(); return t?.state === 'on' && t.state; }, 60_000, 'the trip on the road again').catch(async () => (await trip())?.state ?? null); p.service = await service(); p.notice = await notice(); await shot('10-after-a-crash', true);
  must(p.same_app, 'the app died with its page'); p.resumed = !!p.trip;
  if (!p.trip && p.service.runs) throw new Error('no trip on the screen, but the service runs on'); must(p.trip === 'on', `the trip was ${p.trip}`);
});
await test('the service ends with the trip', async (p) => {
  if (!(await trip())) { p.note = 'begun anew'; if (!(await js('return !!window.atlasTravel.get().route'))) await route([player.at(player.s), player.at(player.metres)].map((x) => [x.lon, x.lat])); await begin(); await answer(true, 6000); await until(async () => (await service()).foreground, 15_000, 'the service'); }
  p.before = await service(); await shot('11-before-the-end'); await finish(p); await wait(2500); p.after = await service(); p.notice = await notice(); p.lock = await locks();
  must(p.before.foreground, 'no service before'); must(!p.after.runs, 'the service runs on'); must(!p.notice, 'the notice is still there'); must(!p.lock, 'the wake lock is still held');
});
await test('trip ends from the notice', async (p) => {
  await begin(); await answer(true, 4000); await until(async () => (await service()).foreground, 20_000, 'the service');
  await sh('cmd statusbar expand-notifications'); await wait(2000); const end = async () => nodes(await window_()).find((n) => /^(end|ముగించ)/i.test(n.text) && n.at);
  let b = await end(); // ours is the lowest one: it is a quiet notice
  for (let i = 0; i < 3 && !b; i++) { const x = nodes(await window_()).filter((n) => /expand_button/.test(n.id) && n.at).at(-1); if (!x) break; await press(x); await wait(1500); b = await end(); }
  if (!b) p.seen = nodes(await window_()).map((n) => n.text).filter(Boolean).slice(0, 25); p.button = b?.text ?? null; await shot('12-notice', true);
  if (!b) { await sh('cmd statusbar collapse'); await wait(800); await finish(p); return null; }
  await press(b); await sh('cmd statusbar collapse'); await wait(13_000); p.service = await service(); p.trip = await trip(); must(!p.service.runs && !p.trip, 'it goes on');
});
await test('Telugu: signs and, without a voice, a sound', async (p) => {
  await js(`document.querySelector('button.language')?.click(); return true`); await wait(1200); p.lang = await js('return document.documentElement.lang');
  p.telugu_voice = JSON.parse(await js('return AtlasNative.voices()')).filter((x) => x.lang.startsWith('te') && x.local).length;
  const n = (await heard()).said.length; await begin(); p.asked = await answer(true, 10_000); await wait(12_000); p.trip = await trip(); p.notice = await notice();
  p.said = (await heard()).said.slice(n).map((x) => [x[1], x[2]]); await shot('13-telugu'); await finish(p); await wait(1500); p.back_to = await until(() => js(`if (document.documentElement.lang !== 'en') { document.querySelector('button.language')?.click(); await new Promise((r) => setTimeout(r, 800)); } return document.documentElement.lang === 'en' && 'en'`), 15_000, 'English again');
  must(p.lang === 'te', 'the page is not in Telugu'); must(p.trip, 'no trip'); must(p.said.every((x) => x[1].startsWith('te')), 'a Telugu text was read by another voice'); must(p.telugu_voice || !p.said.length, 'spoken without a voice');
});

await test('a phone that gives no direction (bearing 0): the trip still finds the road', async (p) => {
  if (!OLD) return null; // once is enough
  player?.end(); const r = await route([A, B]); player = new Player(r); await player.connect(true); player.off = true; player.begin(); await wait(2500); await begin(); player.off = false; await answer(true, 5000);
  await ear(); const from = Date.now(), s0 = player.s; let first = null, on = 0, all = 0;
  while (Date.now() - from < 120_000) { await wait(3000); const t = await trip().catch(() => null); all++; if (t?.state === 'on') { on++; first ??= Math.round((Date.now() - from) / 1000); } }
  const t = await heard(), z = await trip(); p.played_by = player.way; p.speed_direction_accuracy = t.got; p.with_direction = `${t.heading} of ${t.positions}`; p.on_after_s = first; p.on_share = `${on} of ${all}`; p.driven_m = Math.round(player.s - s0); p.trip = z; await shot('13b-without-direction');
  await finish(p); must(player.way.startsWith('console'), 'played by the other way'); must(first !== null && z?.state === 'on', `the trip was ${z?.state}`);
});
await test('slow net with a kept region', async (p) => {
  if (!region) return null;
  await run(ADB, ['emu', 'network', 'speed', 'edge']); await run(ADB, ['emu', 'network', 'delay', 'edge']); await stop(); const t = Date.now();
  try { await start(); await ready(120_000); p.ready_ms = Date.now() - t; await ear(); await js(`window.atlas.flyTo({ at: [80.4542, 16.2915], zoom: 12, ms: 0 }); return true`);
    const q = Date.now(); await until(() => js('return window.atlas.map.areTilesLoaded()'), 60_000, 'the map'); p.map_ms = Date.now() - q; await shot('14-slow-net');
  } finally { await run(ADB, ['emu', 'network', 'speed', 'full']); await run(ADB, ['emu', 'network', 'delay', 'none']); }
});
await test('no network: start, search, route and drive', async (p) => {
  await net_(false); p.net = await online();
  try {
    must(!p.net, 'the net is still there'); await stop(); const t = Date.now(); await start(); await ready(120_000); p.ready_ms = Date.now() - t; await ear();
    p.page_knows = await js('return !navigator.onLine'); await js(`window.atlas.flyTo({ at: [80.4542, 16.2915], zoom: 12, ms: 0 }); return true`); const m = Date.now();
    await until(() => js(`return window.atlas.map.queryRenderedFeatures().length > 50`), 25_000, 'the map without a net').catch(() => undefined); p.map_after_s = Math.round((Date.now() - m) / 1000); await wait(2000); p.roads_drawn = await js(`return window.atlas.map.queryRenderedFeatures().length`); await shot('15-no-net-map');
    if (!region) { p.note = 'no region was kept'; return null; }
    p.search_file = await js(`return fetch('./data/search/te.json').then(async (r) => [r.status, (await r.text()).length], (e) => String(e))`); const c = {}; await search('Tenali', c).catch(async (e) => { p.field = await js(`return [document.querySelector('[role=search] input')?.value ?? null, document.querySelector('[role=search]')?.innerText.slice(0, 200) ?? null]`); throw e; }); p.search = c.card; await shot('16-no-net-card'); must(/tenali/i.test(c.card), 'search without net failed');
    const drive = async (o, name) => {
      const r = await route([[80.4542, 16.2915], [80.64, 16.243]]); o.km = Math.round(r.metres / 100) / 10; o.steps = r.steps;
      player?.end(); player = new Player(r); await player.connect(); player.off = true; player.begin(); await wait(2500); await begin(); player.off = false; const q = Date.now(); await fresh(); o.asked = (await answer(true, 9000)).length;
      try { await until(async () => (await trip())?.state === 'on', 60_000, 'the trip on the road'); o.on_after_s = Math.round((Date.now() - q) / 1000); }
      finally { const t = await heard(); o.speed_direction_accuracy = t.got; o.played = [player.last.v, player.last.dir].map((x) => Math.round(x * 10) / 10); o.longest_gap_ms = t.gap; o.oldest_position_ms = t.lag; o.start_pressed = begin.pressed; o.until_on = await stretch(); }
      await fresh(); const a = await trip(), s0 = player.s; await wait(40_000); const b = await trip(); o.before = a.left; o.after = b.left; o.state = b.state; o.driven_m = Math.round(player.s - s0); o.said = (await heard()).said.length; o.drive = await stretch(); o.map = await drawn(); await shot(name); await finish(o);
      must(o.driven_m > 100 && o.before !== o.after, 'the drive stood still');
    };
    await drive(p, '17-no-net-drive');
    // Once more with the drawing of houses off: is it the memory of the graphics that takes the blue line away?
    p.plain = {}; await js(`setTimeout(() => { location.search = '?q=0'; }, 50); return true`); await wait(3000); cdp?.ws.close(); cdp = null; await ready(120_000); await ear(); p.plain.address = await js('return location.search'); p.plain.tier = await js('return window.atlas?.quality?.tier');
    await drive(p.plain, '17b-no-net-drive-q0');
    must(p.roads_drawn > 50, 'an empty map'); must(p.map.route_drawn && p.plain.map.route_drawn, 'the map does not draw the route');
  } finally { await net_(true); }
});
player?.end();
await test('print window for a school sheet', async (p) => {
  await js(`const f = document.createElement('iframe'); f.id = 'trial-sheet'; f.srcdoc = '<!doctype html><title>Sheet</title><div class="page">One sheet</div>'; document.body.append(f); await new Promise((r) => { f.onload = r; }); f.contentWindow.print(); return true`);
  p.window = await until(async () => /printspooler/.test(await sh('dumpsys activity activities | grep -E "topResumedActivity|mResumedActivity"')), 25_000, 'the print window'); await wait(4000); await shot('20-print', true);
  await sh('input keyevent 4'); await wait(2500); await js(`document.getElementById('trial-sheet').remove(); return true`); p.back = /MainActivity/.test(await sh('dumpsys activity activities | grep -E "topResumedActivity|mResumedActivity"')); must(p.back, 'the app did not come back');
});
await test('turned phone, back button', async (p) => {
  p.net = await until(online, 60_000, 'the net again').catch(() => false);
  if (!(await js('return true').catch(() => false))) { await start(); await ready(); }
  await js('window.__same = 1; window.atlas.openPanel("layers"); return true'); await wait(800);
  await sh('settings put system accelerometer_rotation 0; settings put system user_rotation 1'); await wait(3500); p.wide = await js('return innerWidth > innerHeight'); p.page_kept = await js('return window.__same === 1'); await shot('18-turned');
  await sh('settings put system user_rotation 0'); await wait(2500);
  const open = () => js(`return !!document.querySelector('.panel')`); p.panel_before = await open(); const pressed = Date.now(); await sh('input keyevent BACK'); await until(async () => !(await open()), 8000, '').catch(() => undefined); p.closed_after_ms = Date.now() - pressed; p.panel_after = await open(); p.alive = (await service(), /MainActivity/.test(/(topResumedActivity|mResumedActivity)[^\n]*/.exec(await sh('dumpsys activity activities'))?.[0] ?? ''));
  must(p.wide && p.page_kept, 'the page was loaded anew or not turned'); must(p.panel_before && !p.panel_after && p.alive, 'back did not close the panel first');
});
}
await test('no account name in the log or on a screen, no crash of the app', async (p) => {
  const all = await run(ADB, ['logcat', '-d', '-v', 'threadtime'], 150_000), lines = all.split('\n');
  const pids = new Set(lines.flatMap((l) => { const m = new RegExp(`(?:Start proc |ActivityManager: Start proc )(\\d+):${PKG.replaceAll('.', '\\.')}`).exec(l); return m ? [m[1]] : []; }));
  for (const x of (await sh(`pidof ${PKG}`)).trim().split(/\s+/)) if (x) pids.add(x);
  const mine = lines.filter((l) => pids.has(l.trim().split(/\s+/)[2]) || / Atlas *:|FATAL EXCEPTION/.test(l));
  p.lines = mine.length; p.with_name = mine.filter((l) => l.toLowerCase().includes(OWNER)).length; p.tags_with_name = [...new Set(mine.filter((l) => l.toLowerCase().includes(OWNER)).map((l) => l.trim().split(/\s+/)[5]))];
  p.with_address = mine.filter((l) => /github\.io/i.test(l)).length; p.with_position = mine.filter((l) => /\b(1[2-9]\.\d{4,}|8[0-4]\.\d{4,})/.test(l)).length;
  p.crashes = lines.filter((l) => l.includes(`Process: ${PKG}`)).length; p.not_answering = lines.filter((l) => l.includes(`ANR in ${PKG}`)).length;
  p.screens_with_name = report.facts.name_on_screen ?? []; p.screens_with_address = report.facts.address_on_screen ?? [];
  writeFileSync(`${out}/log.txt`, mine.filter((l) => / Atlas *:|AndroidRuntime|FATAL|chromium|ForegroundService| E /.test(l)).slice(-600).map(clean).join('\n'));
  must(p.lines > (parseInt(report.facts.webview) < 100 ? 10 : 50), 'hardly any line of the log could be read: nothing is proven'); must(!p.with_name && !p.screens_with_name.length, 'the account name was seen'); must(!p.crashes, 'the app crashed'); p.ended_by_the_phone = ends; p.of_these_drawing_of_the_emulator = stuck; must(ends <= stuck, 'the whole app died (see app_gone and last_words)');
});
if (!(parseInt(report.facts.webview) < 100)) await test('activity destroyed behind another app ("do not keep activities")', async (p) => {
  if (OLD) return null; // once is enough
  // The phone reads this setting only when it starts.
  await sh('settings put global always_finish_activities 1'); await wait(3000); await adb('reboot'); cdp = null; await wait(8000); await run(ADB, ['wait-for-device'], 120_000);
  await until(async () => (await sh('getprop sys.boot_completed')).trim() === '1', 150_000, 'the phone again', 3000); await wait(25_000); await sh('input keyevent 82; wm dismiss-keyguard'); await wait(4000);
  try {
    await start(); await ready(120_000); await ear(); const r = await route([A, B]); player = new Player(r); await player.connect(); player.off = true; player.begin(); await wait(1500); await begin(); player.off = false; await answer(true, 8000);
    await until(async () => (await service()).foreground, 20_000, 'the service'); await until(async () => (await trip())?.state === 'on', 40_000, 'the trip on the road'); const a = await trip();
    await sh('am start -a android.settings.SETTINGS'); await wait(35_000);
    // The phone keeps the entry of a destroyed activity in its list, so its state counts.
    const list = (await sh('dumpsys activity activities')).split(/(?=Hist +#)/).find((x) => x.startsWith('Hist') && x.slice(0, 200).includes(`${PKG}/.MainActivity`)); p.state = list ? /\bstate=(\w+)/.exec(list)?.[1] ?? 'unknown' : 'not listed'; p.setting = (await sh('settings get global always_finish_activities')).trim(); p.activity = ['DESTROYED', 'DESTROYING', 'not listed'].includes(p.state) ? 'destroyed' : 'still there';
    p.service = await service(); p.page = await heard().then((t) => ({ positions: t.positions, said: t.said.length }), () => 'gone'); await start(); await wait(6000);
    p.before = a.left; p.after = (await trip().catch(() => null))?.left ?? null; await shot('19-activity-destroyed');
    must(p.service.foreground, 'the service had ended'); must(p.after, 'the trip was gone'); must(!(await run(ADB, ['logcat', '-d'], 60_000)).includes(`Process: ${PKG}`), 'the app crashed'); await finish(p); await wait(2000); must(!(await service()).runs, 'the service runs on after the trip');
    if (p.activity !== 'destroyed') { p.note = 'the phone kept the activity: not proven'; return null; }
  } finally { player?.end(); await sh('settings put global always_finish_activities 0'); }
});
report.minutes = Math.round((Date.now() - BEGIN) / 6000) / 10;
save();
console.log(`RESULT API ${API}: ${report.tests.filter((t) => t.ok).length} passed, ${report.tests.filter((t) => t.ok === false).length} failed, ${report.tests.filter((t) => t.ok === null).length} open`);
process.exit(report.tests.some((t) => t.ok === false) ? 1 : 0);

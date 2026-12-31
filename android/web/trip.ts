// Finds out when a drive begins and ends, without a change in the site: the driving screen sets the class `nv-on` on the body.
// During a drive: the phone keeps the page alive, its notice shows the next sign, a Worker keeps time, and a page that was loaded anew takes the drive up again.
import { shape } from '../../app/src/modules/navigate/look';
import type { TurnKind } from '../../app/src/modules/travel/engine/types';
import type { Native } from './native';
import { catchUp, following, lastPosition } from './position';

type On = (type: string, f: (value: any) => void) => () => void;
type Words = readonly [en: string, te: string];
type At = [number, number];
interface Place { name: { en?: string; te?: string }; at: At; here?: boolean }
interface Travel { places: (Place | null)[]; mode: 'car' | 'moto' | 'foot'; avoidTolls?: boolean; vehicle?: unknown; route?: unknown }
/** What `modules/travel/start.tsx` lays on the window. */
interface Page { go(points: At[], mode: string): Promise<void>; set(s: Partial<Travel>): void; get(): Travel; open(): void }
interface Kept { places: Place[]; mode: Travel['mode']; avoidTolls?: boolean; vehicle?: unknown; time: number }

const KEY = 'app-trip', OLD = 2 * 3_600_000, BEAT = 5_000, LOOK = 1_000, PASSED = 250, THERE = 120_000;

// ---- words of the notice

const TURNS: Record<Exclude<TurnKind, 'roundabout' | 'start'> | 'keep-left' | 'keep-right', Words> = {
  'keep-left': ['Keep left', 'ఎడమ పక్కనే ఉండండి'], 'keep-right': ['Keep right', 'కుడి పక్కనే ఉండండి'],
  straight: ['Go straight on', 'నేరుగా వెళ్లండి'], stop: ['Stop', 'ఆగే చోటు'], arrive: ['Your goal', 'గమ్యం'],
  left: ['Turn left', 'ఎడమకు తిరగండి'], right: ['Turn right', 'కుడికి తిరగండి'], 'slight-left': ['Bear left', 'కొద్దిగా ఎడమకు'], 'slight-right': ['Bear right', 'కొద్దిగా కుడికి'],
  'sharp-left': ['Sharp left', 'ఎడమకు బాగా తిరగండి'], 'sharp-right': ['Sharp right', 'కుడికి బాగా తిరగండి'], uturn: ['Turn round', 'వెనక్కి తిరగండి'],
  'ramp-left': ['Take the road on the left', 'ఎడమ వైపు దారి తీసుకోండి'], 'ramp-right': ['Take the road on the right', 'కుడి వైపు దారి తీసుకోండి'], ferry: ['Take the ferry', 'ఫెర్రీ ఎక్కండి'],
};
const ROUND: Words = ['Roundabout', 'సర్కిల్'];
/** The sign says the turn only with its arrow: the drawing tells which one it is. */
const DRAWN = new Map<string, Words>((Object.keys(TURNS) as TurnKind[]).map((k): [string, Words] => [shape(k) ?? k, TURNS[k as keyof typeof TURNS]]));
const START = shape('roundabout').slice(0, 9);
const turnOf = (d: string): Words | undefined => DRAWN.get(d) ?? (d.startsWith(START) ? ROUND : undefined);

/** The words in an element with a blank between its parts: "350" "m", "NH 16" "name". */
export function wordsOf(el: Element | null | undefined): string {
  const out: string[] = [], walk = (n: Node): void => { if (n.nodeType === 3) out.push(n.textContent ?? ''); else n.childNodes.forEach(walk); };
  if (el) walk(el);
  return out.map((x) => x.trim()).filter(Boolean).join(' ').replace(/\s+([,.;:])/g, '$1').replace(/\s+/g, ' ');
}
/** Title and line of the notice from the sign on the screen. */
export function readSign(root: ParentNode): [title: string, line: string] | null {
  const nv = root.querySelector<HTMLElement>('.nv'), sign = nv?.querySelector('.nv-sign');
  if (!nv || !sign) return null;
  const te = nv.getAttribute('lang') === 'te' ? 1 : 0, far = wordsOf(sign.querySelector('.nv-far')), road = [...sign.querySelectorAll('.nv-road')].map(wordsOf).filter(Boolean).join(' · ');
  if (!far) return [wordsOf(sign.querySelector('.nv-word')), road];
  // On the way to the road the arrow is a compass needle, no turn.
  const turn = nv.dataset.state === 'waiting' ? undefined : turnOf(sign.querySelector('.nv-turn path')?.getAttribute('d') ?? '')?.[te];
  const band = wordsOf(nv.querySelector('.nv-band:not(.nv-band-small)'));
  return [turn ? `${far} · ${turn}` : far, [road === turn ? '' : road, band].filter(Boolean).join(' · ')];
}

// ---- time

/** `ticks`, `longest`: how often the 250 ms step of the drive ran, and the longest wait in milliseconds; for the test with the screen off. */
export interface Clock { fast(on: boolean): void; ticks: number; longest: number }
/**
 * With the screen off a browser may let its timers thin out; a Worker goes on. Every short interval of the page keeps its own timer. During a drive the
 * ticks of a Worker look after it too: whichever comes first runs it, and never twice within one step.
 */
export function clock(w: Pick<typeof globalThis, 'setInterval' | 'clearInterval'> = globalThis, worker: () => Worker = ticker): Clock {
  const setReal = w.setInterval.bind(w) as (f: () => void, ms?: number) => number, clearReal = w.clearInterval.bind(w) as (id?: number) => void;
  const short = new Map<number, { run: (share: number) => void; last: number }>();
  let beside: Worker | null = null;
  const me: Clock = {
    ticks: 0, longest: 0,
    fast(on) {
      if (!on) { beside?.terminate(); beside = null; return; }
      if (beside) return;
      me.ticks = me.longest = 0;
      const now = performance.now();
      for (const e of short.values()) e.last = now;
      try {
        beside = worker();
        beside.onmessage = () => { for (const [id, e] of [...short]) if (short.has(id)) try { e.run(0.98); } catch (error) { setTimeout(() => { throw error; }); } };
      } catch { beside = null; /* the page's own timers stay */ }
    },
  };
  const set = (f: unknown, ms = 0, ...args: unknown[]): number => {
    if (typeof f !== 'function' || !(ms >= 100 && ms <= BEAT)) return setReal((typeof f === 'function' ? () => f(...args) : f) as () => void, ms);
    const e = { last: performance.now(), run: (share: number) => {
      const now = performance.now(), gone = now - e.last;
      if (gone < ms * share) return;
      e.last = now;
      if (beside) catchUp(now);
      if (beside && ms === 250) { me.ticks++; me.longest = Math.max(me.longest, gone); }
      f(...args);
    } };
    const id = setReal(() => e.run(0.8), ms);
    short.set(id, e);
    return id;
  };
  const clear = (id?: number): void => { if (id !== undefined) short.delete(id); clearReal(id); };
  w.setInterval = set as unknown as typeof setInterval;
  w.clearInterval = clear as unknown as typeof clearInterval;
  return me;
}
function ticker(): Worker {
  const url = URL.createObjectURL(new Blob(['setInterval(() => postMessage(0), 125)'], { type: 'text/javascript' })), w = new Worker(url);
  URL.revokeObjectURL(url);
  return w;
}

// ---- what is needed to go on after a reload; on this phone only, and only while the drive lasts

const metres = (a: At, b: At): number => Math.hypot((a[0] - b[0]) * Math.cos((a[1] * Math.PI) / 180), a[1] - b[1]) * 111_195;
export function load(now = Date.now()): Kept | null {
  try {
    const k = JSON.parse(localStorage.getItem(KEY) ?? 'null') as Kept | null;
    if (k && now - k.time < OLD && k.places.length > 1) return k;
    if (k) localStorage.removeItem(KEY);
  } catch { /* nothing kept */ }
  return null;
}
/** The site keeps an interrupted trip by itself (`navigate/resume.ts`, since round three) and asks whether to go on: then this script does not ask too. */
const siteKeeps = (): boolean => { try { return localStorage.getItem('atlas-trip') !== null; } catch { return false; } };
const forget = (): void => { try { localStorage.removeItem(KEY); } catch { /* nothing to delete */ } };
const store = (k: Kept): void => { try { localStorage.setItem(KEY, JSON.stringify(k)); } catch { /* then the drive cannot be taken up again */ } };

const pause = (ms: number): Promise<void> => new Promise((done) => { setTimeout(done, ms); });
async function until<T>(f: () => T | null | undefined | false, ms: number): Promise<T | null> {
  for (const end = Date.now() + ms; ; await pause(200)) { const x = f(); if (x) return x; if (Date.now() > end) return null; }
}
const page = (): Page | undefined => (window as unknown as { atlasTravel?: Page }).atlasTravel;
const driving = (): boolean => document.body.classList.contains('nv-on');

/** Finds the way anew from here and presses the page's own buttons. False: the visitor has to press Start. */
export async function resume(k: Kept): Promise<boolean> {
  const travel = await until(page, 60_000);
  if (!travel) return false;
  if (siteKeeps()) { // its own way back keeps more: the same way, the stops
    (await until(() => document.querySelector<HTMLButtonElement>('.rc-go:not(:disabled)'), 15_000))?.click();
    if (await until(driving, 20_000)) return true;
  }
  await until(lastPosition, 8_000);
  const p = lastPosition(), places: Place[] = p ? [{ name: { en: 'My position', te: 'నేను ఉన్న చోటు' }, at: [p.coords.longitude, p.coords.latitude], here: true }, ...k.places.slice(1)] : k.places;
  travel.set({ avoidTolls: k.avoidTolls ?? false, vehicle: k.vehicle });
  await travel.go(places.map((x) => x.at), k.mode);
  if (!travel.get().route) return false;
  travel.set({ places });
  travel.open();
  const start = await until(() => document.querySelector<HTMLElement>('.tv-go:not(:disabled)'), 20_000);
  if (!start) return false;
  start.click();
  // The words before the start were accepted when this drive began.
  await until(() => { document.querySelector<HTMLElement>('.nv-honest .nv-go')?.click(); return driving(); }, 20_000);
  return driving();
}

// ---- all together

export function install(native: Native, on: On): void {
  let info: { probe?: boolean; trip?: boolean } = {};
  try { info = JSON.parse(native.info()) as typeof info; } catch { /* an older app */ }
  const time = clock();
  let trip = false, finished = false, thereSince = 0, sent = '', storedAt = 0, kept: Kept | null = null, seen: unknown = null, look: ReturnType<typeof setInterval> | undefined, beats: ReturnType<typeof setInterval> | undefined;

  const alive = (): void => { native.beat(); clearInterval(beats); beats = setInterval(() => native.beat(), BEAT); };
  const silent = (): void => { clearInterval(beats); beats = undefined; };

  const keep = (): void => {
    if (!following()) return; // an invented drive is not taken up again
    const t = page()?.get(), now = Date.now(), here = lastPosition();
    if (t && t.places !== seen) {
      seen = t.places;
      const places = t.places.filter((x): x is Place => x !== null);
      kept = places.length > 1 ? { places, mode: t.mode, avoidTolls: t.avoidTolls, vehicle: t.vehicle, time: now } : null;
      storedAt = 0;
    }
    if (!kept) return;
    // A stop that was reached must not be driven to again.
    const at: At | null = here && [here.coords.longitude, here.coords.latitude];
    const left = kept.places.filter((x, i, all) => i === 0 || i === all.length - 1 || !at || metres(at, x.at) > PASSED);
    if (left.length === kept.places.length && now - storedAt < 30_000) return;
    kept = { ...kept, places: left, time: now };
    storedAt = now;
    store(kept);
  };
  const step = (): void => {
    if (!trip) return;
    const s = readSign(document);
    if (s && s.join('\n') !== sent) { sent = s.join('\n'); native.notice(...s); }
    if (finished) return;
    keep();
    // Arrived, and nobody presses End: after two minutes the phone may sleep again. The screen stays as it is.
    if (!document.querySelector('.nv-there')) thereSince = 0;
    else if (!thereSince) thereSince = Date.now();
    else if (Date.now() - thereSince > THERE) { finished = true; rest(); }
  };
  const rest = (): void => { forget(); kept = null; time.fast(false); silent(); native.trip(false); };
  const change = (): void => {
    const now = driving();
    if (now) document.querySelector('.app-again')?.remove(); // a drive begun by hand answers the question, and the box would cover "End"
    if (now === trip || (now && !following() && !info.probe)) return;
    trip = now;
    clearInterval(look);
    if (!trip) { if (!finished) rest(); return; }
    finished = false; thereSince = 0; sent = ''; seen = null; storedAt = 0;
    time.fast(true);
    native.trip(true);
    alive();
    look = setInterval(step, LOOK);
    step();
  };

  on('end-trip', () => {
    if (!trip) { rest(); return; }
    // The page's own buttons, so that the drive ends as it always does. Its three seconds for "keep on" stay.
    if (!document.querySelector('.nv-ending')) document.querySelector<HTMLElement>('.nv-end, .nv-two .nv-go')?.click();
    // Somebody pressed "keep on": tell the phone, which would otherwise end the trip by itself. Only if the page was really about to end: on a slow
    // phone it may not have come so far yet, and a "go on" that nobody pressed would start the service again.
    let ending = false;
    const last = Date.now() + 9_000, watch = setInterval(() => {
      const now = document.querySelector('.nv-ending') !== null;
      if (!trip || finished || Date.now() > last) { clearInterval(watch); return; }
      if (now) ending = true;
      else if (ending) { clearInterval(watch); native.trip(true); }
    }, 200);
  });
  on('hidden', ({ hidden }: { hidden: boolean }) => { if (!hidden && trip && !finished) { native.trip(true); alive(); } });

  const begin = (): void => {
    new MutationObserver(change).observe(document.body, { attributes: true, attributeFilter: ['class'] });
    change();
    if (info.probe) Object.assign(window, { atlasTrip: { get on() { return trip; }, get ticks() { return time.ticks; }, get longest() { return time.longest; } } });
    const old = load();
    if (!old) { if (info.trip) native.trip(false); return; }
    if (!info.trip) { if (siteKeeps()) forget(); else offer(old); return; }
    // The page was loaded anew in the middle of a drive.
    alive();
    navigator.geolocation.getCurrentPosition(() => undefined, () => undefined, { enableHighAccuracy: true, maximumAge: 10_000, timeout: 8_000 });
    void resume(old).catch(() => false).then((good) => { if (good || trip) return; silent(); native.trip(false); if (!siteKeeps()) offer(old); });
  };
  if (document.body) begin(); else document.addEventListener('DOMContentLoaded', begin, { once: true });
}

/** One line at the bottom: go on with the drive that was cut off, or not. */
function offer(k: Kept): void {
  const te = document.documentElement.lang === 'te', t = (x: Words): string => x[te ? 1 : 0], goal = k.places.at(-1)!.name, name = (te ? goal.te : goal.en) ?? goal.en ?? '';
  const box = document.createElement('div'), words = document.createElement('p'), yes = document.createElement('button'), no = document.createElement('button');
  box.className = 'app-again';
  box.setAttribute('role', 'dialog');
  box.style.cssText = 'position:fixed;z-index:2147483000;left:12px;right:12px;bottom:calc(12px + env(safe-area-inset-bottom));padding:14px 16px;border-radius:14px;background:#0a2347;color:#fff;font-size:16px;line-height:1.4;box-shadow:0 4px 24px #0006';
  words.style.margin = '0 0 10px';
  words.textContent = name ? t([`Your drive was cut off. Go on? Goal: ${name}`, `మీ ప్రయాణం మధ్యలో ఆగింది. కొనసాగించాలా? గమ్యం: ${name}`]) : t(['Your drive was cut off. Go on?', 'మీ ప్రయాణం మధ్యలో ఆగింది. కొనసాగించాలా?']);
  box.setAttribute('aria-label', words.textContent);
  for (const b of [yes, no]) { b.type = 'button'; b.style.cssText = 'min-height:48px;padding:0 18px;margin-right:10px;border-radius:10px;border:1px solid #fff;font:inherit;'; }
  yes.style.background = '#fff'; yes.style.color = '#0a2347';
  no.style.background = 'transparent'; no.style.color = '#fff';
  yes.textContent = t(['Go on', 'కొనసాగించండి']);
  no.textContent = t(['No', 'వద్దు']);
  yes.onclick = () => {
    box.remove();
    navigator.geolocation.getCurrentPosition(() => undefined, () => undefined, { enableHighAccuracy: true, maximumAge: 10_000, timeout: 30_000 });
    void resume(k).catch(() => undefined);
  };
  no.onclick = () => { box.remove(); forget(); };
  box.append(words, yes, no);
  document.body.append(box);
}

// navigator.geolocation of the app: the same interface, fed by the phone's own LocationManager. Positions stay in the page.
import type { Native } from './native';

type On = (type: string, f: (value: any) => void) => () => void;
interface Raw { n?: number; lat: number; lon: number; accuracy: number; speed: number | null; heading: number | null; altitude: number | null; time: number }
interface Asked { ok: PositionCallback; no?: PositionErrorCallback | null; options: PositionOptions; once: boolean; since: number; got?: number; timer?: ReturnType<typeof setTimeout>; best?: GeolocationPosition; patience?: ReturnType<typeof setTimeout> }

/** One question for an exact position waits this long for something better than the rough first one. */
const PATIENCE = 6_000, GOOD = 100, SLACK = 1_000;
const CODES = { PERMISSION_DENIED: 1, POSITION_UNAVAILABLE: 2, TIMEOUT: 3 } as const;
const WORDS = ['', 'User denied Geolocation', 'Position unavailable', 'Timeout expired'];

const asked = new Map<number, Asked>();
/** Is somebody following exact positions? So a real drive is told from an invented one. */
export const following = (): boolean => [...asked.values()].some((a) => !a.once && a.options.enableHighAccuracy);
let latest: GeolocationPosition | null = null, number = 0, pull: () => void = () => undefined, pulled = -Infinity;
const PULL = 200;
/**
 * Events of the app wait in the queue of a busy page behind drawing; the drive would then see an old position and say "No signal". So whoever is about to
 * look at the position (a step of the drive, a picture) fetches the newest one first.
 */
export function catchUp(now = performance.now()): void {
  if (now - pulled < PULL || !following()) return;
  pulled = now;
  pull();
}
/** The last position the page has got. */
export const lastPosition = (): GeolocationPosition | null => latest;

export function install(native: Native, on: On): void {
  let count = 0, watching: 'no' | 'low' | 'high' = 'no', open = false;
  asked.clear();
  latest = null;
  number = 0; pulled = -Infinity;
  pull = () => {
    try {
      const text = native.where?.();
      if (!text) return;
      const r = JSON.parse(text) as Raw;
      // The same way as an event, for everybody who listens there.
      if ((r.n ?? 0) > number) window.atlasPhone?.on('position', r);
    } catch { /* the event follows */ }
  };

  const error = (code: 1 | 2 | 3): GeolocationPositionError => ({ code, message: WORDS[code]!, ...CODES }) as GeolocationPositionError;
  const wrap = (r: Raw): GeolocationPosition => {
    const coords = { latitude: r.lat, longitude: r.lon, accuracy: r.accuracy, speed: r.speed, heading: r.heading, altitude: r.altitude, altitudeAccuracy: null };
    return { timestamp: r.time, coords: { ...coords, toJSON: () => coords }, toJSON: () => ({ timestamp: r.time, coords }) } as GeolocationPosition;
  };
  const drop = (id: number): void => { const a = asked.get(id); clearTimeout(a?.timer); clearTimeout(a?.patience); asked.delete(id); };
  /** Tells the phone what is wanted now; asks it only when that changes. */
  const settle = (): void => {
    const want = !asked.size ? 'no' : [...asked.values()].some((a) => a.options.enableHighAccuracy) ? 'high' : 'low';
    if (want === watching) return;
    watching = want;
    if (want === 'no') { open = false; native.unwatch(); } else native.watch(want === 'high');
  };
  /** The time limit counts only from the moment when the visitor has allowed it, as in browsers. */
  const limit = (id: number, a: Asked): void => {
    clearTimeout(a.timer);
    const { timeout } = a.options;
    if (!open || timeout === undefined || !Number.isFinite(timeout) || timeout > 0x7fffffff) return;
    a.timer = setTimeout(() => {
      if (a.best) { give(id, a, a.best); return; }
      if (a.once) { drop(id); settle(); }
      a.no?.(error(3));
    }, Math.max(0, timeout));
  };
  const give = (id: number, a: Asked, p: GeolocationPosition): void => {
    if (!asked.has(id)) return;
    if (a.once) { drop(id); settle(); } else limit(id, a);
    a.ok(p);
  };
  const offer = (id: number, a: Asked, p: GeolocationPosition): void => {
    if (p.timestamp < a.since - (a.options.maximumAge ?? 0) - SLACK) return; // older than was asked for
    if (a.once && a.options.enableHighAccuracy && p.coords.accuracy > GOOD) {
      if (!a.best || p.coords.accuracy <= a.best.coords.accuracy) a.best = p;
      a.patience ??= setTimeout(() => give(id, a, a.best!), PATIENCE);
      return;
    }
    give(id, a, p);
  };
  const safely = (f: () => void): void => { try { f(); } catch (e) { setTimeout(() => { throw e; }); } };

  const ask = (ok: PositionCallback, no: PositionErrorCallback | null | undefined, options: PositionOptions | undefined, once: boolean): number => {
    if (typeof ok !== 'function') throw new TypeError('a function is needed');
    const id = ++count, a: Asked = { ok, no, options: { ...options }, once, since: Date.now() };
    asked.set(id, a);
    settle();
    limit(id, a);
    // What is known already is given at once if it is young enough; never before this call has returned.
    const known = latest;
    if (known && (a.options.maximumAge ?? 0) > 0) queueMicrotask(() => { if (asked.get(id) === a) offer(id, a, known); });
    return id;
  };

  const opened = (): void => { if (open) return; open = true; for (const [id, a] of asked) limit(id, a); };
  on('position-on', opened);
  on('position', (r: Raw) => {
    if (r.n !== undefined && r.n < number) return; // overtaken by one that was fetched
    number = r.n ?? number;
    const p = (latest = wrap(r));
    opened();
    for (const [id, a] of [...asked]) {
      if (asked.get(id) !== a || (r.n !== undefined && a.got === r.n)) continue; // fetched and then told: once is enough
      a.got = r.n;
      safely(() => offer(id, a, p));
    }
  });
  on('position-error', ({ code }: { code: 1 | 2 | 3 }) => {
    const all = [...asked];
    // Refused: nothing will come. The next question asks the phone again.
    if (code === 1) { watching = 'no'; open = false; for (const [id] of all) drop(id); }
    else { for (const [id, a] of all) if (a.once) drop(id); settle(); }
    for (const [, a] of all) safely(() => a.no?.(error(code)));
  });

  const geolocation = {
    watchPosition: (ok: PositionCallback, no?: PositionErrorCallback | null, options?: PositionOptions) => ask(ok, no, options, false),
    getCurrentPosition: (ok: PositionCallback, no?: PositionErrorCallback | null, options?: PositionOptions) => { ask(ok, no, options, true); },
    clearWatch: (id: number) => { if (asked.get(id)?.once === false) { drop(id); settle(); } },
  };
  Object.defineProperty(navigator, 'geolocation', { value: geolocation, configurable: true });
  native.unwatch(); // a page before this one may have gone without a word
}

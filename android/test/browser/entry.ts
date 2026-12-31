// A made-up AtlasNative for drive-check.mjs: it only notes what the page tells the app.
import * as p from '../../web/position';
import * as v from '../../web/voice';
import * as a from '../../web/awake';
import * as t from '../../web/trip';
const w = window as any, hear: Record<string, ((x: any) => void)[]> = {};
w.told = [];
const tell = (k: string, x: any) => hear[k]?.forEach((f) => f(x));
w.tell = tell;
let run = false;
const n = new Proxy({} as any, { get: (_, k: string) => (...args: any[]) => {
  if (k === 'info') return JSON.stringify({ probe: w.PROBE, trip: w.RUNNING });
  if (k === 'voices') return JSON.stringify([{ id: 'te1', name: 'te', lang: 'te-IN', local: true, default: false }, { id: 'en1', name: 'en', lang: 'en-IN', local: true, default: true }]);
  if (k !== 'beat') w.told.push([k, ...args]); else w.beats = (w.beats ?? 0) + 1;
  if (k === 'speak') { setTimeout(() => tell('spoken', { id: args[0], what: 'start' })); setTimeout(() => tell('spoken', { id: args[0], what: 'end' }), 300); }
  if (k === 'watch') setTimeout(() => tell('position-on', {}));
} });
const on = (k: string, f: any) => { (hear[k] ??= []).push(f); return () => undefined; };
for (const m of [p, v, a, t]) m.install(n, on);

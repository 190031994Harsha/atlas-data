// Behind another app and with the screen off a drive goes on, but nobody sees the map: drawing waits until the app is back.
import type { On } from './native';
import { catchUp } from './position';

export function install(on: On, w: Window & typeof globalThis = window): void {
  const ask = w.requestAnimationFrame.bind(w), forget = w.cancelAnimationFrame.bind(w);
  const waiting = new Map<number, FrameRequestCallback>(), real = new Map<number, number>();
  let hidden = false, count = 0;
  const pass = (id: number, f: FrameRequestCallback): void => {
    real.set(id, ask((t) => {
      real.delete(id);
      if (hidden) waiting.set(id, f); // asked for before the app went behind
      else { catchUp(); f(t); }
    }));
  };
  w.requestAnimationFrame = (f) => {
    const id = ++count;
    if (hidden) waiting.set(id, f); else pass(id, f);
    return id;
  };
  w.cancelAnimationFrame = (id) => {
    waiting.delete(id);
    const r = real.get(id);
    if (r !== undefined) { forget(r); real.delete(id); }
  };
  on('hidden', (v: { hidden: boolean }) => {
    hidden = v.hidden;
    if (hidden) return;
    const all = [...waiting];
    waiting.clear();
    for (const [id, f] of all) pass(id, f);
  });
}

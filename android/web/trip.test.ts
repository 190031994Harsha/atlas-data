import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { clock, load } from './trip';

beforeEach(() => { vi.useFakeTimers({ now: 1_800_000_000_000 }); });
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

/** Timers as a browser with the screen off may give them: `slow` milliseconds at least. */
function page(slow: { ms: number }) {
  let n = 0;
  const on = new Map<number, true>();
  return {
    setInterval: ((f: () => void, ms: number) => { const id = ++n; on.set(id, true); const go = (): void => { setTimeout(() => { if (on.has(id)) { f(); go(); } }, Math.max(ms, slow.ms)); }; go(); return id; }) as any,
    clearInterval: ((id: number) => { on.delete(id); }) as any,
  };
}
function worker() {
  const w = { onmessage: null as null | (() => void), terminate: () => clearInterval(t) }, t = setInterval(() => w.onmessage?.(), 125);
  return w as unknown as Worker;
}
test('the Worker keeps the step of the drive when timers thin out, and never doubles it', () => {
  const slow = { ms: 0 }, w = page(slow), time = clock(w, worker), f = vi.fn();
  const id = w.setInterval(f, 250);
  vi.advanceTimersByTime(10_000);
  expect(f).toHaveBeenCalledTimes(40);
  time.fast(true);
  f.mockClear();
  vi.advanceTimersByTime(10_000);
  expect(f.mock.calls.length).toBeGreaterThanOrEqual(38);
  expect(f.mock.calls.length).toBeLessThanOrEqual(41);
  slow.ms = 60_000;
  f.mockClear();
  vi.advanceTimersByTime(12 * 60_000);
  expect(f.mock.calls.length).toBeGreaterThan(12 * 60 * 4 * 0.95);
  expect(time.longest).toBeLessThan(500);
  w.clearInterval(id);
  f.mockClear();
  vi.advanceTimersByTime(120_000);
  expect(f).not.toHaveBeenCalled();
});
test('long intervals and arguments are left alone', () => {
  const w = page({ ms: 0 }), f = vi.fn();
  clock(w, worker);
  w.setInterval(f, 60_000, 'a' as any);
  vi.advanceTimersByTime(60_000);
  expect(f).toHaveBeenCalledWith('a');
});
test('a drive is kept two hours at most', () => {
  const box = new Map<string, string>();
  vi.stubGlobal('localStorage', { getItem: (k: string) => box.get(k) ?? null, setItem: (k: string, v: string) => box.set(k, v), removeItem: (k: string) => box.delete(k) });
  expect(load()).toBeNull();
  box.set('app-trip', JSON.stringify({ places: [{ name: {}, at: [80, 16] }, { name: {}, at: [81, 17] }], mode: 'car', time: Date.now() - 7_100_000 }));
  expect(load()?.mode).toBe('car');
  vi.advanceTimersByTime(200_000);
  expect(load()).toBeNull();
  expect(box.size).toBe(0);
});

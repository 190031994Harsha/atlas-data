import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { catchUp, following, install } from './position';

const calls: string[] = [];
let tell: Record<string, (v: any) => void> = {};
const native = { watch: (h: boolean) => calls.push(`watch ${h}`), unwatch: () => calls.push('unwatch') } as any;
const at = (accuracy = 10, time = Date.now(), lat = 16.5) => ({ lat, lon: 80.6, accuracy, speed: null, heading: null, altitude: null, time });
beforeEach(() => {
  vi.useFakeTimers({ now: 1_800_000_000_000 });
  vi.stubGlobal('navigator', {});
  tell = {};
  install(native, (type, f) => { tell[type] = f; return () => undefined; });
  calls.length = 0;
});
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });
const geo = () => navigator.geolocation;

test('watch: positions come until cleared, the phone listens only as long', () => {
  const got: number[] = [], id = geo().watchPosition((p) => got.push(p.coords.latitude), null, { enableHighAccuracy: true, maximumAge: 1000 });
  expect(following()).toBe(true);
  tell['position']!(at()); tell['position']!(at(10, Date.now(), 17));
  geo().clearWatch(id);
  tell['position']!(at());
  expect(got).toEqual([16.5, 17]);
  expect(calls).toEqual(['watch true', 'unwatch']);
  expect(following()).toBe(false);
});
test('time and empty fields are as in browsers', () => {
  let p: GeolocationPosition | undefined;
  geo().watchPosition((x) => { p = x; });
  tell['position']!(at());
  expect(p!.timestamp).toBe(Date.now());
  expect(p!.coords.heading).toBeNull();
  expect(calls).toEqual(['watch false']);
});
test('an old position is not given to somebody who wants a new one', async () => {
  const fresh = vi.fn(), any = vi.fn();
  geo().getCurrentPosition(fresh);
  geo().getCurrentPosition(any, null, { maximumAge: 60_000 });
  tell['position']!(at(10, Date.now() - 30_000));
  expect(fresh).not.toHaveBeenCalled();
  expect(any).toHaveBeenCalledOnce();
  const known = vi.fn();
  geo().getCurrentPosition(known, null, { maximumAge: 60_000 });
  expect(known).not.toHaveBeenCalled(); // not before the call returns
  await Promise.resolve();
  expect(known).toHaveBeenCalledOnce();
});
test('the time limit begins only when the visitor has allowed it', () => {
  const no = vi.fn();
  geo().getCurrentPosition(() => undefined, no, { timeout: 5_000 });
  vi.advanceTimersByTime(60_000);
  expect(no).not.toHaveBeenCalled();
  tell['position-on']!({});
  vi.advanceTimersByTime(5_000);
  expect(no).toHaveBeenCalledOnce();
  expect(no.mock.calls[0]![0]).toMatchObject({ code: 3, TIMEOUT: 3, PERMISSION_DENIED: 1 });
  expect(calls).toEqual(['watch false', 'unwatch']);
});
test('refused: code 1 for all, and the next question asks again', () => {
  const no = vi.fn();
  geo().watchPosition(() => undefined, no, { enableHighAccuracy: true });
  tell['position-error']!({ code: 1 });
  expect(no.mock.calls[0]![0].code).toBe(no.mock.calls[0]![0].PERMISSION_DENIED);
  geo().getCurrentPosition(() => undefined, no, { enableHighAccuracy: true });
  expect(calls).toEqual(['watch true', 'watch true']);
});
test('location switched off: a watch goes on, a question ends', () => {
  const got = vi.fn(), no = vi.fn(), once = vi.fn();
  geo().watchPosition(got, no);
  geo().getCurrentPosition(once, no);
  tell['position-error']!({ code: 2 });
  tell['position']!(at());
  expect(no).toHaveBeenCalledTimes(2);
  expect(got).toHaveBeenCalledOnce();
  expect(once).not.toHaveBeenCalled();
});
test('one exact question waits a moment for something better than a rough place', () => {
  const got = vi.fn(), late = vi.fn();
  geo().getCurrentPosition(got, null, { enableHighAccuracy: true, timeout: 20_000 });
  geo().getCurrentPosition(late, null, { enableHighAccuracy: true, timeout: 3_000 });
  tell['position']!(at(900));
  expect(got).not.toHaveBeenCalled();
  vi.advanceTimersByTime(3_000);
  expect(late.mock.calls[0]![0].coords.accuracy).toBe(900); // rough is better than nothing
  tell['position']!(at(8));
  expect(got.mock.calls[0]![0].coords.accuracy).toBe(8);
  vi.advanceTimersByTime(30_000);
  expect(got).toHaveBeenCalledOnce();
});
test('a page whose events are late fetches the newest position itself, and what was overtaken is dropped', () => {
  const got: number[] = [], late: number[] = [], raw = (n: number, lat: number) => ({ ...at(10, Date.now(), lat), n });
  (native as any).where = () => JSON.stringify(raw(3, 18));
  vi.stubGlobal('window', { atlasPhone: { on: (k: string, v: unknown) => tell[k]!(v) } });
  catchUp(1_000); // nobody follows: nothing is asked
  geo().watchPosition((p) => got.push(p.coords.latitude), null, { enableHighAccuracy: true });
  tell['position']!(raw(1, 16.5));
  catchUp(1_300);
  catchUp(1_400); // too soon after the last time
  tell['position']!(raw(2, 17)); // was on its way
  tell['position']!(raw(3, 18)); // fetched already
  geo().watchPosition((p) => late.push(p.coords.latitude), null, { enableHighAccuracy: true });
  tell['position']!(raw(3, 18)); // the same again, for somebody who asked meanwhile
  catchUp(2_000); // nothing new
  expect(got).toEqual([16.5, 18]);
  expect(late).toEqual([18]);
  delete (native as any).where;
  catchUp(3_000); // an older package
  expect(got.length).toBe(2);
});

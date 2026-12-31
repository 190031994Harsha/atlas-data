import { afterEach, expect, test, vi } from 'vitest';
import { Awake } from '../../app/src/modules/navigate/awake';
import { install } from './awake';

afterEach(() => vi.unstubAllGlobals());
test('the screen stays on from the first lock to the last release, also for the driving screen of the site', async () => {
  const calls: boolean[] = [];
  vi.stubGlobal('navigator', {});
  vi.stubGlobal('document', { hidden: false, addEventListener() {}, removeEventListener() {} });
  install({ awake: (on: boolean) => calls.push(on) } as any, () => () => undefined);
  calls.length = 0;
  const tell = vi.fn(), a = new Awake(tell), other = await navigator.wakeLock.request('screen'), heard = vi.fn();
  other.addEventListener('release', heard);
  a.start();
  await Promise.resolve(); await Promise.resolve();
  expect(tell).toHaveBeenCalledWith(true);
  await other.release(); await other.release();
  expect(heard).toHaveBeenCalledOnce();
  expect(calls).toEqual([true]);
  a.stop();
  expect(calls).toEqual([true, false]);
});

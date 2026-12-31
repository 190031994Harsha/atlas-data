// First script of the packed pages. Gives the page what a WebView or a sleeping phone lacks, under the names the web already has.
// In a browser nothing of this exists: without `AtlasNative` the file does nothing.
import { install as awake } from './awake';
import { back, report } from './back';
import { install as ear } from './ear';
import { install as frames } from './frames';
import type { Info, Native, On } from './native';
import { install as packs } from './packs';
import { install as position } from './position';
import { install as print } from './print';
import { install as share } from './share';
import { install as trip } from './trip';
import { install as voice } from './voice';

declare global {
  interface Window {
    AtlasNative?: Native;
    atlasPhone?: { on(type: string, value: unknown): void; back(): boolean };
  }
}

const native = window.AtlasNative;
if (native && window === window.top) {
  const listeners = new Map<string, Set<(value: unknown) => void>>();
  const on: On = (type, f) => {
    const all = listeners.get(type) ?? new Set();
    listeners.set(type, all.add(f));
    return () => all.delete(f);
  };
  window.atlasPhone = {
    on(type, value) {
      for (const f of [...(listeners.get(type) ?? [])]) { try { f(value); } catch (e) { console.error('app event', type, e); } }
    },
    back,
  };
  const info = JSON.parse(native.info()) as Info;

  // On a slow phone a short press on a button can count as a long one, which would mark its words.
  const style = document.createElement('style');
  style.textContent = 'button,[role=button],.nv{-webkit-user-select:none;user-select:none}';
  document.head.append(style);

  // A service worker would answer beside the packed and the kept files, so the page does not see that there could be one.
  Reflect.deleteProperty(Navigator.prototype, 'serviceWorker');

  const parts: [string, () => void][] = [
    ['frames', () => frames(on)], ['position', () => position(native, on)], ['voice', () => voice(native, on)], ['awake', () => awake(native, on)],
    ['trip', () => trip(native, on)], ['ear', () => ear(native, on, info.ear)], ['share', () => share(native)], ['print', () => print(native)], ['packs', () => packs(native, on)], ['back', () => report(native)],
  ];
  // One broken part must never take the others down.
  for (const [name, start] of parts) { try { start(); } catch (e) { console.error('app part', name, e); } }
}

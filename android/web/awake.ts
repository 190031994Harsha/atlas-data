// navigator.wakeLock of the app: the window keeps the screen on while at least one lock is held.
import type { Native } from './native';

export function install(native: Native, _on: (type: string, f: (value: any) => void) => () => void): void {
  const held = new Set<object>();
  class Lock extends EventTarget {
    readonly type = 'screen';
    released = false;
    onrelease: ((e: Event) => void) | null = null;
    release(): Promise<void> {
      if (this.released) return Promise.resolve();
      this.released = true;
      held.delete(this);
      if (!held.size) native.awake(false);
      const e = new Event('release');
      this.dispatchEvent(e);
      this.onrelease?.(e);
      return Promise.resolve();
    }
  }
  const request = (kind = 'screen'): Promise<Lock> => {
    if (kind !== 'screen') return Promise.reject(new TypeError('only screen'));
    const lock = new Lock();
    held.add(lock);
    if (held.size === 1) native.awake(true);
    return Promise.resolve(lock);
  };
  Object.defineProperty(navigator, 'wakeLock', { value: { request }, configurable: true });
  native.awake(false); // a page before this one may have gone without a word
}

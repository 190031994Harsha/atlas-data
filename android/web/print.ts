// window.print of the app, also for the sheets that the page shows in a frame of its own (school sheets).
import type { Native } from './native';

const sheet = (d: Document): string => `<!doctype html>${d.documentElement.outerHTML}`;

export function install(native: Native, w: Window & typeof globalThis = window): void {
  if (!native.print) return; // an older package
  w.print = () => native.print!('', document.title);
  // A frame has its own window and with it its own print; "load" of a frame does not rise, but it can be caught on its way down.
  document.addEventListener('load', (e) => {
    if (!(e.target instanceof HTMLIFrameElement)) return;
    try {
      const inner = e.target.contentWindow as (Window & typeof globalThis) | null, doc = e.target.contentDocument;
      if (inner && doc) inner.print = () => native.print!(sheet(doc), doc.title);
    } catch { /* a foreign frame */ }
  }, true);
}

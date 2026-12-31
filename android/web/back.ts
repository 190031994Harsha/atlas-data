// The back button of the phone. The page closes whatever is open with the key Escape already; here that key is pressed for the visitor.
import type { Native } from './native';

/** What lies on top comes first. */
const OPEN = [
  'dialog[open]', '[role="dialog"]', '[role="menu"]', '.curtain', '.nv', '.tv-drive', '.sheet', '.pl-top', '.tour',
];

const seen = (e: Element): boolean => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden';
export function top(root: ParentNode = document): Element | null {
  for (const what of OPEN) {
    const all = [...root.querySelectorAll(what)].filter(seen);
    if (all.length) return all[all.length - 1]!;
  }
  return document.documentElement.dataset.walk !== undefined ? document.body : null;
}

const PATIENCE = 1500;
let last: { at: number; what: Element } | null = null;

/** True if there was something to close. A second press on the same thing within 1.5 seconds is not swallowed: nobody gets stuck. */
export function back(now = performance.now()): boolean {
  const what = top();
  if (!what) return false;
  const again = last?.what === what && now - last.at < PATIENCE && !what.matches('.nv, body');
  last = { at: now, what };
  if (again) return false;
  const focus = document.activeElement;
  const at = focus && what.contains(focus) ? focus : what;
  at.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', bubbles: true, cancelable: true }));
  if (what instanceof HTMLDialogElement && what.open) what.close(); // the browser itself does this only for a real key
  return true;
}

/** Tells the app the language of the page and whether "back" has something to close, whenever that changes. */
export function report(native: Native): void {
  let said = '', waiting = false;
  const look = (): void => {
    waiting = false;
    const lang = document.documentElement.lang === 'te' ? 'te' : 'en', open = top() !== null;
    if (said === (said = `${lang} ${open}`)) return;
    native.page(lang, open);
  };
  const soon = (): void => { if (!waiting) { waiting = true; setTimeout(look, 120); } };
  new MutationObserver(soon).observe(document.documentElement, { attributes: true, attributeFilter: ['lang', 'data-walk', 'data-curtain'] });
  const start = (): void => { new MutationObserver(soon).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['open', 'hidden'] }); look(); };
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', start, { once: true }); else start();
}

// The share window of the phone, saving files, and copying: a WebView has none of the three, or refuses it.
import { put, type Native } from './native';

/** Larger files do not fit through the bridge on a phone with little memory. */
const MOST = 40 << 20;

const base64 = (b: Blob): Promise<string> => new Promise((yes, no) => {
  const r = new FileReader();
  r.onload = () => yes(String(r.result).replace(/^[^,]*,/, ''));
  r.onerror = () => no(r.error);
  r.readAsDataURL(b);
});

export function canShare(data?: ShareData): boolean {
  if (!data) return false;
  const files = data.files ?? [];
  if (files.length > 1 || files.some((f) => f.size > MOST)) return false;
  if (data.url !== undefined) { try { if (!/^https?:$/.test(new URL(data.url, document.baseURI).protocol)) return false; } catch { return false; } }
  return files.length > 0 || data.url !== undefined || data.text !== undefined || data.title !== undefined;
}

const ENDING: Record<string, string> = { 'text/calendar': 'ics', 'text/html': 'html', 'image/jpeg': 'jpg', 'image/png': 'png', 'video/mp4': 'mp4', 'application/json': 'json', 'text/csv': 'csv', 'text/plain': 'txt' };

export function install(native: Native): void {
  put(navigator, 'canShare', canShare);
  put(navigator, 'share', async (data?: ShareData): Promise<void> => {
    if (!canShare(data)) throw new TypeError('this cannot be shared');
    const file = data!.files?.[0], url = data!.url === undefined ? '' : new URL(data!.url, document.baseURI).href;
    native.share(data!.title ?? '', data!.text ?? '', url, file?.name ?? '', file?.type ?? '', file ? await base64(file) : '');
  });

  /** `<a href="blob:..." download="name">`, and a blob that wants to open in a tab of its own: there are no tabs, so it is saved too. */
  const save = async (a: HTMLAnchorElement): Promise<void> => {
    const name = a.download;
    const blob = await fetch(a.href).then((r) => r.blob()); // begins at once: the page may take the address back after a moment
    const mime = blob.type.split(';')[0]!;
    if (blob.size > MOST) throw new Error('too large');
    native.save(name || `atlas.${ENDING[mime] ?? 'bin'}`, mime, await base64(blob));
  };
  const ours = (a: HTMLAnchorElement): boolean => /^(blob|data):/.test(a.href);
  const go = (a: HTMLAnchorElement): void => void save(a).catch(() => native.save(a.download, '', '!')); // not base64: the app then says that it could not be saved
  addEventListener('click', (e) => {
    const a = e.target instanceof Element ? e.target.closest('a') : null;
    if (!a || e.defaultPrevented || !ours(a)) return;
    e.preventDefault();
    go(a);
  });
  // A link that is made only to be pressed never stands in the page: its press does not reach the window.
  const press = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function (this: HTMLAnchorElement): void {
    if (!this.isConnected && ours(this)) go(this); else press.call(this);
  };

  const board = navigator.clipboard as Clipboard | undefined;
  if (!board) return;
  const write = board.writeText.bind(board);
  put(board, 'writeText', (text: string) => write(text).catch((error: unknown) => {
    // Some WebViews refuse the new way; the old one works after a press.
    const box = document.createElement('textarea'), before = document.activeElement;
    box.value = text;
    box.style.cssText = 'position:fixed;top:0;opacity:0';
    document.body.append(box);
    box.select();
    const done = document.execCommand('copy');
    box.remove();
    if (before instanceof HTMLElement) before.focus({ preventScroll: true });
    if (!done) throw error;
  }));
}

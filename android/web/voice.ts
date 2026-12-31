// speechSynthesis of the app: a WebView has none. The same interface over the voice of the phone.
import type { Native } from './native';

type On = (type: string, f: (value: any) => void) => () => void;
interface Row { id: string; name: string; lang: string; local: boolean; default: boolean }
type Hear = ((e: any) => void) | null;

export class Utterance extends EventTarget {
  text: string;
  lang = '';
  voice: SpeechSynthesisVoice | null = null;
  rate = 1;
  pitch = 1;
  volume = 1;
  onstart: Hear = null;
  onend: Hear = null;
  onerror: Hear = null;
  onpause: Hear = null;
  onresume: Hear = null;
  onmark: Hear = null;
  onboundary: Hear = null;
  constructor(text = '') { super(); this.text = String(text); }
}

const base = (lang: string): string => lang.toLowerCase().split(/[-_]/)[0]!;

export function install(native: Native, on: On): void {
  let voices: SpeechSynthesisVoice[] = [], text = '', count = 0;
  const queue = new Map<string, { u: Utterance; spoken: boolean }>();
  const mark = Date.now().toString(36); // a new page must not hear the ends of the old one's phrases
  let guard: ReturnType<typeof setTimeout> | undefined;

  const read = (): boolean => {
    let now = '[]';
    try { now = native.voices() || '[]'; } catch { /* none yet */ }
    if (now === text) return false;
    text = now;
    try { voices = (JSON.parse(now) as Row[]).map((v) => ({ voiceURI: v.id, name: v.name, lang: v.lang, localService: v.local, default: v.default })); } catch { voices = []; }
    return true;
  };
  const fire = (u: Utterance, type: 'start' | 'end' | 'error', error?: string): void => {
    const e = Object.assign(new Event(type), { utterance: u, charIndex: 0, elapsedTime: 0, name: '', ...(error ? { error } : {}) });
    u.dispatchEvent(e);
    u[`on${type}`]?.(e);
  };
  /** Should the phone never report an end, the page must not wait for ever. */
  const watch = (): void => {
    clearTimeout(guard);
    const first = queue.entries().next().value;
    if (!first) return;
    const [id, { u }] = first;
    guard = setTimeout(() => over(id, 'error', 'synthesis-failed'), 20_000 + (u.text.length * 200) / Math.max(0.3, u.rate));
  };
  const over = (id: string, type: 'end' | 'error', error?: string): void => {
    const q = queue.get(id);
    if (!q) return;
    queue.delete(id);
    watch();
    fire(q.u, type, error);
  };

  class Synth extends EventTarget {
    onvoiceschanged: Hear = null;
    paused = false;
    get speaking(): boolean { return queue.size > 0; }
    get pending(): boolean { return queue.size > 1; }
    getVoices(): SpeechSynthesisVoice[] { if (!voices.length) read(); return voices.slice(); }
    speak(u: Utterance): void {
      const id = `${mark}-${++count}`, lang = u.lang || u.voice?.lang || document.documentElement.lang || 'en';
      // Without a chosen voice: one of the language on the phone itself, never one of another language.
      const voice = u.voice ?? this.getVoices().filter((v) => base(v.lang) === base(lang) && v.localService).sort((a, b) => Number(/IN$/i.test(b.lang)) - Number(/IN$/i.test(a.lang)))[0];
      queue.set(id, { u, spoken: false });
      if (queue.size === 1) watch();
      if (!voice) { queueMicrotask(() => over(id, 'error', 'language-unavailable')); return; }
      native.speak(id, u.text, voice.voiceURI, u.rate, u.volume);
    }
    cancel(): void {
      if (!queue.size) return;
      const all = [...queue.values()];
      queue.clear();
      clearTimeout(guard);
      native.hush();
      // As in browsers: told after this call has returned.
      queueMicrotask(() => all.forEach((q, i) => fire(q.u, 'error', i === 0 && q.spoken ? 'interrupted' : 'canceled')));
    }
    pause(): void { /* the voices of phones cannot pause within a phrase; the site never asks */ }
    resume(): void {}
  }
  const synth = new Synth();
  const changed = (): void => {
    if (!read()) return;
    const e = new Event('voiceschanged');
    synth.dispatchEvent(e);
    synth.onvoiceschanged?.(e);
  };

  on('voices', changed);
  on('hidden', ({ hidden }: { hidden: boolean }) => { if (!hidden) changed(); }); // perhaps back from installing a voice
  on('spoken', ({ id, what }: { id: string; what: 'start' | 'end' | 'error' }) => {
    if (what !== 'start') { over(id, what, what === 'error' ? 'synthesis-failed' : undefined); return; }
    const q = queue.get(id);
    if (q) { q.spoken = true; fire(q.u, 'start'); }
  });

  Object.defineProperty(globalThis, 'speechSynthesis', { value: synth, configurable: true });
  Object.defineProperty(globalThis, 'SpeechSynthesisUtterance', { value: Utterance, configurable: true, writable: true });
  native.hush();
  read();
}

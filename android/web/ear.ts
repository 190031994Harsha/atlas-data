// Speaking instead of typing: the speech recogniser of the phone under the name the web has for it. A WebView has the name but nothing behind it.
import { put, type Native, type On } from './native';

type Handler = ((e: Event) => void) | null;
class Listening extends EventTarget {
  lang = ''; continuous = false; interimResults = false; maxAlternatives = 1;
  onstart: Handler = null; onresult: Handler = null; onerror: Handler = null; onend: Handler = null;
  onaudiostart: Handler = null; onspeechstart: Handler = null; onspeechend: Handler = null; onaudioend: Handler = null; onnomatch: Handler = null;
}

export function install(native: Native, on: On, there: boolean): void {
  const names = ['SpeechRecognition', 'webkitSpeechRecognition'];
  // The page asks only whether the name exists, so without a recogniser both have to go.
  for (const n of names) { Reflect.deleteProperty(window, n); }
  if (!there) return;

  let now: Recognition | null = null;
  const send = (to: Recognition, type: 'start' | 'result' | 'error' | 'end', more: object = {}): void => {
    const e = Object.assign(new Event(type), more);
    to.dispatchEvent(e);
    to[`on${type}`]?.(e);
  };
  class Recognition extends Listening {
    start(): void {
      if (now === this) throw new DOMException('already started', 'InvalidStateError');
      now?.abort();
      now = this;
      native.listen(this.lang || document.documentElement.lang);
      queueMicrotask(() => { if (now === this) send(this, 'start'); });
    }
    /** What was heard so far still comes. */
    stop(): void { if (now === this) native.listenStop(); }
    abort(): void {
      if (now !== this) return;
      now = null;
      native.listenStop();
      queueMicrotask(() => send(this, 'end'));
    }
  }
  on('heard', (v: { text: string; final: boolean; error: string | null }) => {
    const to = now;
    if (!to) return;
    if (v.final) now = null; // before the listeners: they may start again at once
    if (v.text && (v.final || to.interimResults)) {
      const one = Object.assign([{ transcript: v.text, confidence: 0.9 }], { isFinal: v.final });
      send(to, 'result', { resultIndex: 0, results: [one] });
    }
    if (v.error) send(to, 'error', { error: v.error, message: '' });
    if (v.final) send(to, 'end');
  });
  for (const n of names) put(window, n, Recognition);
}

import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { canSpeak, speak, stopSpeaking } from '../../app/src/modules/ask/speak';
import { Voice } from '../../app/src/modules/navigate/voice';
import { canRead, read } from '../../app/src/modules/play/read';
import { install } from './voice';

let tell: Record<string, ((v: any) => void)[]> = {}, list = '[]', said: { id: string; text: string; voice: string; volume: number }[] = [], hushed = 0;
const native = { voices: () => list, speak: (id: string, text: string, voice: string, _r: number, volume: number) => said.push({ id, text, voice, volume }), hush: () => { hushed++; } } as any;
const send = (type: string, v: unknown): void => tell[type]?.forEach((f) => f(v));
const TE = { id: 'te-local', name: 'te', lang: 'te-IN', local: true, default: false }, EN = { id: 'en-local', name: 'en', lang: 'en-IN', local: true, default: true };
const settle = async (): Promise<void> => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal('window', globalThis);
  vi.stubGlobal('AudioContext', class { resume() { return Promise.resolve(); } });
  vi.stubGlobal('document', { documentElement: { lang: 'te' } });
  tell = {}; said = []; list = '[]';
  install(native, (type, f) => { (tell[type] ??= []).push(f); return () => undefined; });
  hushed = 0;
});
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });
const ready = (...v: unknown[]): void => { list = JSON.stringify(v); send('voices', {}); };

test('the list may come late, and both ways of hearing of it work', () => {
  const a = vi.fn(), b = vi.fn();
  speechSynthesis.addEventListener('voiceschanged', a);
  speechSynthesis.onvoiceschanged = b;
  expect(canRead('te')).toBe(false);
  ready(TE, EN);
  send('voices', {}); // nothing new: no second word
  expect(a).toHaveBeenCalledOnce();
  expect(b).toHaveBeenCalledOnce();
  expect(canRead('te')).toBe(true);
});
test('the voice of the drive: unlock without a sound, an urgent phrase cuts off an ordinary one', async () => {
  ready(TE, EN);
  const v = new Voice('te');
  expect(v.available()).toBe('local');
  v.unlock();
  expect(said.every((x) => x.volume === 0)).toBe(true); // the site may send a silent phrase, or none
  for (const x of said) { send('spoken', { id: x.id, what: 'start' }); send('spoken', { id: x.id, what: 'end' }); }
  said = [];
  v.text({ en: 'Turn left', te: 'ఎడమకు తిరగండి' });
  v.text({ en: 'Second', te: 'రెండవది' });
  expect(said.map((x) => x.text)).toEqual(['ఎడమకు తిరగండి']); // one after the other
  send('spoken', { id: said[0]!.id, what: 'start' });
  v.text({ en: 'Now', te: 'ఇప్పుడు' }, true);
  await settle();
  vi.advanceTimersByTime(200); // the site takes a short breath after a cut
  expect(hushed).toBe(1);
  expect(said).toHaveLength(2);
  expect(said[1]).toMatchObject({ text: 'ఇప్పుడు', voice: 'te-local' });
  send('spoken', { id: said[0]!.id, what: 'error' }); // the late word of the phrase that was cut off
  expect(said).toHaveLength(2);
});
test('Telugu without a Telugu voice stays silent', () => {
  ready(EN);
  const v = new Voice('te');
  expect(v.available()).toBe('none');
  expect(v.text({ en: 'Turn left', te: 'ఎడమకు' })).not.toBe('voice');
  const u = new SpeechSynthesisUtterance('ఎడమకు'), bad = vi.fn();
  u.onerror = bad;
  speechSynthesis.speak(u);
  expect(said).toHaveLength(0);
});
test('reading aloud in pieces, and stopping it', async () => {
  ready(TE, EN);
  expect(await canSpeak('en')).toBe(true);
  const all = speak('The first sentence is here. The second sentence follows.', 'en');
  await settle();
  send('spoken', { id: said[0]!.id, what: 'end' });
  await settle();
  expect(said).toHaveLength(2);
  stopSpeaking();
  await all;
  const done = vi.fn();
  read('Hello', 'en', done);
  send('spoken', { id: said[2]!.id, what: 'error' });
  expect(done).toHaveBeenCalledOnce();
});
test('cancel tells every phrase, after it has returned', async () => {
  ready(EN);
  const errors: string[] = [], make = (): SpeechSynthesisUtterance => { const u = new SpeechSynthesisUtterance('x'); u.lang = 'en-IN'; u.addEventListener('error', (e) => errors.push(e.error)); return u; };
  speechSynthesis.speak(make()); speechSynthesis.speak(make());
  expect([speechSynthesis.speaking, speechSynthesis.pending]).toEqual([true, true]);
  send('spoken', { id: said[0]!.id, what: 'start' });
  speechSynthesis.cancel();
  expect(errors).toEqual([]);
  await settle();
  expect(errors).toEqual(['interrupted', 'canceled']);
  expect(speechSynthesis.speaking).toBe(false);
});
test('a phone that never reports the end does not stop the page', () => {
  ready(EN);
  const u = new SpeechSynthesisUtterance('x'), bad = vi.fn();
  u.lang = 'en-IN'; u.onerror = bad;
  speechSynthesis.speak(u);
  vi.advanceTimersByTime(30_000);
  expect(bad).toHaveBeenCalledOnce();
});

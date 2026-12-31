// The agreement between the page and the app (android/DESIGN.md). Strings, numbers and booleans only.
export interface Native {
  /** {"version","sdk","telugu","ear","probe","trip"} */
  info(): string;
  /** Language of the page, and whether something is open that "back" should close first. */
  page(lang: string, closable: boolean): void;
  watch(high: boolean): void;
  unwatch(): void;
  /** The newest position as in the event `position`, or "": for a page whose events are late. Missing in older packages. */
  where?(): string;
  trip(on: boolean): void;
  beat(): void;
  notice(title: string, text: string): void;
  voices(): string;
  speak(id: string, text: string, voice: string, rate: number, volume: number): void;
  hush(): void;
  listen(lang: string): void;
  listenStop(): void;
  awake(on: boolean): void;
  share(title: string, text: string, url: string, name: string, mime: string, base64: string): void;
  save(name: string, mime: string, base64: string): void;
  /** `html`: a sheet of its own; empty: the page itself. */
  print?(html: string, name: string): void;
  packs(): string;
  packStart(json: string): void;
  packStop(id: string): void;
  packDrop(id: string): void;
  packCatalog(json: string): void;
  room(): string;
}
export interface Info { version: string; sdk: number; telugu: boolean; ear: boolean; probe: boolean; trip: boolean }

/** Registers a listener for an event of the app; gives back a function that ends it. */
// The value is JSON of the app; each file knows its own.
export type On = (type: string, f: (value: any) => void) => () => void;

/** Puts something of ours in the place of something of the browser, also where the browser marks it as fixed on the prototype. */
export function put(target: object, name: string, value: unknown): void {
  Object.defineProperty(target, name, { value, configurable: true, writable: true, enumerable: true });
}

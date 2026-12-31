// The dialog of the kept regions, in plain DOM: the React of the site cannot be shared with this script.
import type { AtlasApi, Lang, Spot, Text } from '../../app/src/shell/types';
import type { Native, On } from './native';
import { circle, good, heightsKept, inside, patiently, plan, Refused, versionOf, versions, type Catalog, type Plan, type Region, type Size, type World, zoomKept } from './packs';
import css from './packs.css?raw';

type At = [number, number];
interface Kept { id: string; name: Text; size?: Size; stamp?: string; at?: At; about?: number; saved: number; bytes: number; state: 'ready' | 'loading' | 'broken'; part: number; why: string | null; fits: boolean }
interface Target { id: string; name: Text; at?: At }
interface Room { free: number; metered?: boolean; online?: boolean }

const w = (en: string, te: string): Record<Lang, string> => ({ en, te });
const WORDS = {
  title: w('Offline maps', 'నెట్ లేకుండా మ్యాప్'),
  action: w('Save offline', 'ఫోన్‌లో సేవ్'),
  what: w('Save a district, or the area around a town or village. There the map, search, cards and routes then work without a network.', 'ఒక జిల్లాను, లేదా ఊరి చుట్టుపక్కల ప్రాంతాన్ని సేవ్ చేయండి. అక్కడ నెట్ లేకపోయినా మ్యాప్, వెతకడం, వివరాలు, దారులు పనిచేస్తాయి.'),
  not: w('Weather, warnings and traffic always need a network.', 'వాతావరణం, హెచ్చరికలు, ట్రాఫిక్‌కు ఎప్పుడూ నెట్ కావాలి.'),
  route: w('In the travel planner, “Keep for use without signal” saves only a strip along one route. Here you save a whole area.', 'ప్రయాణంలోని “సిగ్నల్ లేనప్పుడు వాడేందుకు సేవ్ చేయండి” ఒక దారి వెంట ఉన్న మ్యాప్‌నే సేవ్ చేస్తుంది. ఇక్కడ మొత్తం ప్రాంతం సేవ్ అవుతుంది.'),
  saved: w('On this phone', 'ఈ ఫోన్‌లో ఉన్నవి'), none: w('Nothing saved yet.', 'ఇంకా ఏమీ సేవ్ చేయలేదు.'),
  add: w('Save an area', 'ప్రాంతాన్ని సేవ్ చేయండి'), district: w('Choose a district', 'జిల్లాను ఎంచుకోండి'),
  around: w('{n} and 15 km around it', '{n}, చుట్టూ 15 కి.మీ.'),
  free: w('Free on this phone: {mb}', 'ఫోన్‌లో ఖాళీ: {mb}'),
  small: w('Small', 'చిన్నది'), smallWhat: w('Map, roads, villages, satellite picture, heights, all cards', 'మ్యాప్, రోడ్లు, గ్రామాలు, ఉపగ్రహ చిత్రం, ఎత్తులు, అన్ని వివరాల కార్డులు'),
  full: w('Full', 'పూర్తి'), fullWhat: w('Also houses, the smallest lanes and sharper pictures', 'వీటితో పాటు ఇళ్లు, చిన్న సందులు, మరింత స్పష్టమైన చిత్రాలు'),
  counting: w('Working out the size …', 'పరిమాణం లెక్కిస్తోంది …'), save: w('Save · {mb}', 'సేవ్ చేయండి · {mb}'), mobile: w('Save with mobile data · {mb}', 'మొబైల్ డేటాతో సేవ్ · {mb}'),
  metered: w('You are on mobile data. This uses about {mb}. On Wi-Fi it costs nothing extra.', 'మీరు మొబైల్ డేటాలో ఉన్నారు. దీనికి సుమారు {mb} ఖర్చవుతుంది. Wi-Fi ఉంటే దానితో చేయండి.'),
  tight: w('Not enough room on this phone. {mb} is needed.', 'ఫోన్‌లో చోటు చాలదు. {mb} కావాలి.'),
  offline: w('This needs a network. Try again when you have one.', 'దీనికి నెట్ కావాలి. నెట్ వచ్చాక మళ్లీ ప్రయత్నించండి.'),
  renewed: w('The atlas has been renewed since you opened it. Load it again, then save.', 'మీరు తెరిచిన తర్వాత అట్లాస్ కొత్తగా మారింది. మళ్లీ లోడ్ చేసి, ఆ తర్వాత సేవ్ చేయండి.'), reload: w('Load the atlas again', 'అట్లాస్‌ను మళ్లీ లోడ్ చేయండి'),
  going: w('{a} of {b}', '{b}లో {a}'), wait: w('Waiting for a network. It goes on by itself.', 'నెట్ కోసం ఆగింది. వచ్చాక దానంతట అదే కొనసాగుతుంది.'),
  open: w('Keep the app open; the screen stays on. If you leave, it goes on the next time.', 'యాప్‌ను తెరిచే ఉంచండి; స్క్రీన్ ఆరిపోదు. బయటకు వెళ్తే, తర్వాత తెరిచినప్పుడు కొనసాగుతుంది.'),
  stop: w('Stop', 'ఆపండి'), drop: w('Delete', 'తొలగించండి'), sure: w('Delete now?', 'తొలగించాలా?'), again: w('Try again', 'మళ్లీ ప్రయత్నించండి'), renew: w('Load again', 'మళ్లీ లోడ్ చేయండి'),
  ready: w('{mb} · saved on {day}', '{mb} · {day}న సేవ్ చేశారు'), newer: w('Newer data is there.', 'కొత్త సమాచారం ఉంది.'), old: w('Old: the map has changed since. Load it again.', 'పాతది: ఆ తర్వాత మ్యాప్ మారింది. మళ్లీ లోడ్ చేయండి.'),
  full_: w('The phone is full. Make room, then try again.', 'ఫోన్ నిండిపోయింది. చోటు చేసి మళ్లీ ప్రయత్నించండి.'), gone: w('The atlas was renewed while loading. Load it again.', 'లోడ్ అవుతుండగా అట్లాస్ మారింది. మళ్లీ లోడ్ చేయండి.'), failed: w('Not everything could be loaded.', 'పూర్తిగా లోడ్ కాలేదు.'),
  close: w('Close', 'మూసివేయండి'), back: w('Back', 'వెనక్కి'),
} as const;
type Word = keyof typeof WORDS;

const DOWN = 'M12 4v11M7.5 10.8 12 15.3l4.5-4.5M4.5 19.5h15', CROSS = 'M6 6l12 12M18 6 6 18', LEFT = 'M14.5 5.5 8 12l6.5 6.5';
/** Around these one can save; the card of a village has no room for a seventh button, the dialog offers it there. */
const KINDS = ['district', 'mandal', 'town', 'village'], BUTTON = ['district', 'town'], RADIUS = 15, SPARE = 30_000_000;

/** Anything that is not live: if one of these files was built anew, a kept region can be renewed. */
export function stampOf(c: Catalog): string {
  let h = 5381;
  for (const ch of c.files.filter((f) => !f.path.startsWith('live/')).map((f) => `${f.path}|${versionOf(f)}`).sort().join()) h = (Math.imul(h, 33) + ch.charCodeAt(0)) | 0;
  return (h >>> 0).toString(36);
}
export const megabytes = (n: number): string => (n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : `${n >= 9.95e6 ? Math.round(n / 1e6) : (n / 1e6).toFixed(1)} MB`);

function el<K extends keyof HTMLElementTagNameMap>(tag: K, props: Partial<HTMLElementTagNameMap[K]> & { class?: string } = {}, ...kids: (Node | string | null | false)[]): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag), { class: name, ...rest } = props;
  if (name) e.className = name;
  Object.assign(e, rest);
  e.append(...kids.filter((k): k is Node | string => !!k));
  return e;
}
function icon(path: string): SVGSVGElement {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  for (const [k, v] of Object.entries({ width: '22', height: '22', viewBox: '0 0 24 24', 'aria-hidden': 'true', class: 'icon' })) s.setAttribute(k, v);
  p.setAttribute('d', path); s.append(p);
  return s;
}

class Dialog {
  private box: HTMLDialogElement | null = null;
  private target: Target | null = null;
  private size: Size = 'small';
  private plans = new Map<string, Promise<Plan>>();
  private stop: AbortController | null = null;
  private newest: string | null = null;
  private asking = '';
  private from: Element | null = null;
  private off = (): void => undefined;
  constructor(private native: Native, private atlas: AtlasApi, private base: string) {}

  private t(k: Word, fill: Record<string, string> = {}): string { return Object.entries(fill).reduce((s, [a, b]) => s.replace(`{${a}}`, b), WORDS[k][this.atlas.lang()]); }
  list(): Kept[] { try { return JSON.parse(this.native.packs()) as Kept[]; } catch { return []; } }
  private room(): Room { try { return JSON.parse(this.native.room()) as Room; } catch { return { free: Infinity }; } }
  online(): boolean { return this.room().online !== false; }
  private name(t: Target): string { return t.id.startsWith('d:') ? this.atlas.t(t.name) : this.t('around', { n: this.atlas.t(t.name) }); }

  // ---------- open and close ----------
  open(target: Target | null = null): void {
    // The panel that opens this may be drawn twice; on a slow phone the second call came after the visitor's choice and threw it away.
    if (this.box && !target) return;
    this.target = target; this.asking = '';
    if (!this.box) {
      this.from = document.activeElement;
      const box = this.box = el('dialog', { class: 'pk' });
      box.setAttribute('aria-labelledby', 'pk-title');
      // The site closes its own card with Escape; what is meant for this dialog must not reach it.
      const key = (e: KeyboardEvent): void => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); this.back(); } };
      addEventListener('keydown', key, true);
      this.off = () => removeEventListener('keydown', key, true);
      box.addEventListener('cancel', (e) => { e.preventDefault(); this.back(); });
      box.addEventListener('close', () => { if (this.box === box) this.close(); }); // the back button of the phone
      box.addEventListener('click', (e) => { if (e.target === box) this.close(); });
      document.body.append(box);
      box.showModal();
    }
    this.draw(true);
    void this.look();
  }
  close(): void {
    this.stop?.abort(); this.stop = null; this.plans.clear(); this.shared = null;
    const box = this.box; this.box = null; this.off();
    box?.close(); box?.remove();
    if (this.from instanceof HTMLElement && this.from.isConnected) this.from.focus();
  }
  private back(): void { if (this.target) { this.target = null; this.stop?.abort(); this.stop = null; this.plans.clear(); this.shared = null; this.draw(true); } else this.close(); }

  // ---------- what is there ----------
  private world(): World {
    const fresh = new Map<string, Promise<unknown>>();
    return {
      base: this.base,
      json: <T,>(path: string): Promise<T | null> => {
        if (path !== 'catalog.json') return this.atlas.data.json<T>(path);
        let job = fresh.get(path);
        if (!job) fresh.set(path, job = patiently(async (signal) => good(await fetch(`${this.base}data/${path}`, { cache: 'no-store', signal })).json()).catch((e: unknown) => { if (e instanceof Refused) return null; throw e; }));
        return job as Promise<T | null>;
      },
      load: (url, from, to, stop) => patiently(async (signal) => {
        const r = good(await fetch(url, { signal, cache: 'no-store', /* pieces kept from before a renewal of the site do not fit the new file */ ...(to < 0 ? {} : { headers: { Range: `bytes=${from}-${to - 1}` } }) }));
        const b = await r.arrayBuffer();
        return to >= 0 && r.status === 200 ? b.slice(from, to) : b;
      }, stop),
    };
  }
  /** Is there newer data? One small file, only if something is kept and the net is there. */
  private async look(): Promise<void> {
    if (this.newest || this.room().online === false || !this.list().some((k) => k.state === 'ready')) return;
    const c = await this.world().json<Catalog>('catalog.json').catch(() => null);
    if (c) { this.newest = stampOf(c); this.draw(); }
  }
  /** Outline and districts of what was chosen. */
  private async region(t: Target): Promise<Region> {
    const f = await this.atlas.data.json<{ features: { properties: { id: string }; geometry: { type: string; coordinates: At[][] | At[][][] } }[] }>('units/districts.geojson');
    const all = (f?.features ?? []).map((x) => ({ id: x.properties.id, rings: (x.geometry.type === 'Polygon' ? [x.geometry.coordinates as At[][]] : (x.geometry.coordinates as At[][][])).flat() }));
    if (t.id.startsWith('d:')) {
      const own = all.find((d) => d.id === t.id);
      if (!own) throw new Error('no outline');
      return { id: t.id, name: t.name, rings: own.rings, districts: [t.id] };
    }
    if (!t.at) throw new Error('no place');
    const ring = circle(t.at, RADIUS);
    return { id: t.id, name: t.name, rings: [ring], districts: all.filter((d) => [t.at!, ...ring].some((p) => inside(p, d.rings))).map((d) => d.id) };
  }
  /** What a region at this place has: the fuller one if there are two, 'small' if none holds the place. */
  async sizeAt(at: At): Promise<Size | null> {
    const all = this.list().filter((k) => k.state === 'ready' && k.fits);
    for (const k of all) if (k.size === 'full' && inside(at, (await (this.shapes.get(k.id) ?? this.shape(k))).rings)) return 'full';
    return all.length ? 'small' : null;
  }
  private shapes = new Map<string, Promise<Region>>();
  private shape(k: Target): Promise<Region> { const r = this.region(k); this.shapes.set(k.id, r); r.catch(() => this.shapes.delete(k.id)); return r; }
  /** Both sizes read the same directories: each is fetched once. */
  private shared: World | null = null;
  private planned(t: Target, size: Size): Promise<Plan> {
    const key = `${t.id} ${size}`, signal = (this.stop ??= new AbortController()).signal;
    let job = this.plans.get(key);
    if (!job) { job = this.region(t).then((r) => plan(this.shared ??= this.sharing(this.world()), r, size, { signal })); job.catch(() => this.plans.delete(key)); this.plans.set(key, job); }
    return job;
  }
  private sharing(w: World): World {
    const had = new Map<string, Promise<ArrayBuffer>>();
    return { ...w, load: (url, from, to, signal) => {
      const key = `${url} ${from} ${to}`;
      let job = had.get(key);
      if (!job) { had.set(key, job = w.load(url, from, to, signal)); job.catch(() => had.delete(key)); }
      return job;
    } };
  }
  private busy = false;
  private problem: Word | null = null;
  async start(t: Target, size: Size): Promise<void> {
    if (this.busy) return;
    this.busy = true; this.problem = null; this.draw();
    try {
      const world = this.world(), [now, page] = await Promise.all([world.json<Catalog>('catalog.json'), this.atlas.data.json<Catalog>('catalog.json')]);
      if (!now) throw new Error('no catalogue');
      // The page still reads the older tile files: kept ranges of the two must not meet in one map.
      if (page && JSON.stringify(versions(now)) !== JSON.stringify(versions(page))) { this.problem = 'renewed'; return; }
      const p = await plan(world, await this.region(t), size, { exact: true });
      this.native.packStart(JSON.stringify({ id: t.id, name: t.name, at: t.at, size, stamp: stampOf(now), about: p.bytes, jobs: p.jobs }));
      this.target = null;
    } catch { this.problem = 'offline'; } finally { this.busy = false; this.draw(true); }
  }

  // ---------- drawing ----------
  /** Something came from the app. A drawing for each step of the bar would take the focus away, so only the numbers change. */
  told(v: { id: string; part: number; state: string; bytes: number; why: string | null }): void {
    if (!this.box) return;
    const row = [...this.box.querySelectorAll<HTMLElement>('li[data-id]')].find((r) => r.dataset.id === v.id);
    const k = row && this.list().find((x) => x.id === v.id);
    if (!row || !k || row.dataset.look !== `${k.state} ${k.why}`) { if (!this.target) this.draw(); return; }
    this.advance(row, k);
  }
  private advance(row: HTMLElement, k: Kept): void {
    const bar = row.querySelector<HTMLElement>('.pk-bar'), text = row.querySelector('[data-going]');
    if (bar) { bar.setAttribute('aria-valuenow', String(Math.round(k.part * 100))); (bar.firstChild as HTMLElement).style.transform = `scaleX(${k.part})`; }
    if (text) text.textContent = this.going(k);
  }
  private going(k: Kept): string { const all = k.about ?? 0; return this.t('going', { a: megabytes(Math.min(k.bytes, all || k.bytes)), b: megabytes(Math.max(all, 1)) }); }

  draw(fresh = false): void {
    const box = this.box;
    if (!box) return;
    const lang = this.atlas.lang(), had = document.activeElement instanceof HTMLElement && box.contains(document.activeElement) ? document.activeElement.dataset.key : undefined, scroll = box.querySelector('.pk-body')?.scrollTop ?? 0;
    box.lang = lang;
    const round = (path: string, label: string, act: () => void, key: string): HTMLButtonElement => { const b = this.button('', act, 'pk-round', key); b.append(icon(path)); b.setAttribute('aria-label', label); return b; };
    const body = el('div', { class: 'pk-body' }, ...(this.target ? this.choice(this.target) : this.home()));
    const title = el('h2', { id: 'pk-title', tabIndex: -1 }, this.target ? this.name(this.target) : this.t('title'));
    title.dataset.key = 'title';
    box.replaceChildren(el('header', { class: 'pk-head' }, this.target && round(LEFT, this.t('back'), () => this.back(), 'back'), title, round(CROSS, this.t('close'), () => this.close(), 'close')), body);
    const again = had && box.querySelector<HTMLElement>(`[data-key="${CSS.escape(had)}"]`);
    if (fresh) title.focus(); else { body.scrollTop = scroll; again && again.focus(); }
  }
  private button(text: string, act: () => void, name: string, key: string): HTMLButtonElement {
    const b = el('button', { type: 'button', class: name, onclick: act }, text);
    b.dataset.key = key;
    return b;
  }
  private note(text: string, bad = false): HTMLElement { const n = el('p', { class: bad ? 'pk-note pk-bad' : 'pk-note' }, text); n.setAttribute('role', 'status'); return n; }

  private home(): (Node | null)[] {
    const all = this.list(), { free } = this.room(), spot = this.atlas.selected();
    const here = spot && targetOf(spot);
    const pick = el('select', { onchange: () => { const d = this.districts.find((x) => x.id === pick.value); if (d) { this.target = d; this.problem = null; this.draw(true); } } }, el('option', { value: '' }, this.t('district')),
      ...[...this.districts].sort((a, b) => this.atlas.t(a.name).localeCompare(this.atlas.t(b.name), this.atlas.lang())).map((d) => el('option', { value: d.id }, this.atlas.t(d.name))));
    pick.setAttribute('aria-label', this.t('district')); pick.dataset.key = 'pick';
    if (!this.districts.length) void this.atlas.data.json<{ units: Target[] }>('units/districts.json').then((f) => { if (f) { this.districts = f.units.map(({ id, name }) => ({ id, name })); this.draw(); } }).catch(() => undefined);
    return [
      el('p', {}, this.t('what')),
      this.problem ? this.note(this.t(this.problem), true) : this.busy ? this.note(this.t('counting')) : null,
      this.problem === 'renewed' ? this.button(this.t('reload'), () => location.reload(), 'pk-main', 'reload') : null,
      el('h3', {}, this.t('saved')),
      all.length ? el('ul', {}, ...all.map((k) => this.row(k))) : el('p', { class: 'pk-quiet' }, this.t('none')),
      all.some((k) => k.state === 'loading') ? el('p', { class: 'pk-quiet' }, this.t('open')) : null,
      free ? el('p', { class: 'pk-quiet' }, this.t('free', { mb: megabytes(free) })) : null,
      el('h3', {}, this.t('add')),
      here && !all.some((k) => k.id === here.id) ? this.button(this.name(here), () => { this.target = here; this.problem = null; this.draw(true); }, 'pk-main', 'here') : null,
      pick,
      el('p', { class: 'pk-quiet' }, this.t('not')), el('p', { class: 'pk-quiet' }, this.t('route')),
    ].filter((n): n is HTMLElement => !!n);
  }
  private districts: Target[] = [];

  private row(k: Kept): HTMLElement {
    const target: Target = { id: k.id, name: k.name, at: k.at }, renew = (word: Word): HTMLElement => this.button(this.t(word), () => { void this.start(target, k.size ?? 'small'); }, 'pk-line', `again ${k.id}`);
    const drop = (): HTMLElement => this.button(this.t(this.asking === k.id ? 'sure' : 'drop'), () => {
      if (this.asking === k.id) { this.asking = ''; this.native.packDrop(k.id); } else this.asking = k.id;
      this.draw();
    }, this.asking === k.id ? 'pk-line pk-bad' : 'pk-line', `drop ${k.id}`);
    const li = el('li'), name = el('b', {}, this.name(target));
    li.dataset.id = k.id; li.dataset.look = `${k.state} ${k.why}`;
    if (k.state === 'loading') {
      const bar = el('div', { class: 'pk-bar' }, el('div')), text = el('small');
      bar.setAttribute('role', 'progressbar'); bar.setAttribute('aria-label', this.name(target)); bar.setAttribute('aria-valuemin', '0'); bar.setAttribute('aria-valuemax', '100');
      text.dataset.going = '';
      li.append(el('div', { class: 'pk-row' }, name, this.button(this.t('stop'), () => { this.native.packStop(k.id); this.draw(); }, 'pk-line', `stop ${k.id}`)), bar, text);
      if (k.why === 'net') li.append(this.note(this.t('wait')));
      this.advance(li, k);
    } else if (k.state === 'broken') {
      li.append(name, this.note(this.t(k.why === 'full' ? 'full_' : k.why === 'gone' ? 'gone' : 'failed'), true), el('small', {}, this.going(k)), el('div', { class: 'pk-acts' }, renew('again'), this.button(this.t('drop'), () => { this.native.packStop(k.id); this.draw(); }, 'pk-line', `drop ${k.id}`)));
    } else {
      const day = new Intl.DateTimeFormat(`${this.atlas.lang()}-IN`, { day: 'numeric', month: 'long', year: 'numeric' }).format(k.saved), old = !k.fits, newer = !old && !!this.newest && !!k.stamp && k.stamp !== this.newest;
      li.append(el('div', { class: 'pk-row' }, el('div', {}, name, el('small', {}, `${this.t(k.size === 'full' ? 'full' : 'small')} · ${this.t('ready', { mb: megabytes(k.bytes), day })}`)), drop()));
      if (old || newer) li.append(this.note(this.t(old ? 'old' : 'newer')), el('div', { class: 'pk-acts' }, renew('renew')));
    }
    return li;
  }

  private choice(t: Target): (Node | null)[] {
    const { free, metered, online } = this.room(), sizes: Size[] = ['small', 'full'];
    const go = this.button(this.t('counting'), () => { void this.start(t, this.size); }, 'pk-main', 'go'), note = el('div'), shown = new Map<Size, number>();
    go.disabled = true;
    const update = (): void => {
      const bytes = shown.get(this.size);
      if (bytes === undefined || this.busy) { go.disabled = true; go.textContent = this.t('counting'); return; }
      const mb = megabytes(bytes), tight = free > 0 && free < bytes + SPARE;
      go.disabled = tight; go.textContent = this.t(metered ? 'mobile' : 'save', { mb });
      note.replaceChildren(...(tight ? [this.note(this.t('tight', { mb: megabytes(bytes + SPARE) }), true)] : metered ? [this.note(this.t('metered', { mb }))] : []));
    };
    const labels = new Map<Size, HTMLElement>(), cards = sizes.map((s) => {
      const radio = el('input', { type: 'radio', name: 'pk-size', value: s, checked: s === this.size, onchange: () => { this.size = s; update(); } }), mb = el('i', {}, '…');
      radio.dataset.key = `size ${s}`; labels.set(s, mb);
      return el('label', { class: 'pk-size' }, radio, el('span', {}, el('b', {}, this.t(s)), el('small', {}, this.t(`${s}What`))), mb);
    });
    // Both together: one can only choose when both sizes are known.
    Promise.all(sizes.map((s) => this.planned(t, s))).then((all) => {
      all.forEach((p, i) => { shown.set(sizes[i]!, p.bytes); labels.get(sizes[i]!)!.textContent = megabytes(p.bytes); });
      update();
    }).catch(() => { if (this.target === t && this.box && this.problem !== 'offline') { this.problem = 'offline'; this.draw(); } });
    const failed = this.problem ?? (online === false ? 'offline' : null);
    if (failed) go.hidden = true;
    return [
      el('div', {}, ...cards), note, failed ? this.note(this.t(failed), true) : null, go,
      failed === 'renewed' ? this.button(this.t('reload'), () => location.reload(), 'pk-main', 'reload') : failed ? this.button(this.t('again'), () => { this.problem = null; this.draw(); }, 'pk-line', 'retry') : null,
      free ? el('p', { class: 'pk-quiet' }, this.t('free', { mb: megabytes(free) })) : null, el('p', { class: 'pk-quiet' }, this.t('open')),
    ].filter((n): n is HTMLElement => !!n);
  }
}

function targetOf(s: Spot): Target | null {
  if (!KINDS.includes(s.kind) || (s.kind !== 'district' && !s.at)) return null;
  return { id: s.id, name: { en: s.name.en, te: s.name.te }, at: s.kind === 'district' ? undefined : s.at };
}

/**
 * Near the ground the site shows a sharper picture of another server, and its own fades out. Without a net only the own one is there:
 * it then stays, coarse but better than a dark sheet. With the net everything is as the site has it.
 */
function ownPicture(atlas: AtlasApi, online: () => boolean): () => void {
  const LAYER = 'own-pictures', { map } = atlas;
  let before: unknown;
  return () => {
    if (!map.getLayer(LAYER)) return;
    const now = map.getPaintProperty(LAYER, 'raster-opacity');
    if (!online() && before === undefined && Array.isArray(now)) { before = now; map.setPaintProperty(LAYER, 'raster-opacity', now.slice(0, 7) as never); }
    else if (online() && before !== undefined) { map.setPaintProperty(LAYER, 'raster-opacity', before as never); before = undefined; }
  };
}

/**
 * Close to the ground the map asks for finer squares than a region keeps, and MapLibre looks only three steps up for a coarser one: at the zoom of a
 * drive (19) it asks for 15 four times and never for 14, so roads and names were gone. Without a net each source therefore ends at the zoom that is
 * kept, and its last squares are enlarged, as at the end of any source. With the net the old ends are put back.
 */
function endAtKept(atlas: AtlasApi, dialog: Dialog): () => Promise<void> {
  const { map } = atlas, before = new Map<string, number>();
  type Ends = { maxzoom?: number; url?: string; tiles?: string[] };
  return async () => {
    const c = map.getCenter(), size = dialog.online() ? null : await dialog.sizeAt([c.lng, c.lat]).catch(() => null);
    let changed = false;
    for (const id of Object.keys(map.getStyle()?.sources ?? {})) {
      const s = map.getSource(id) as unknown as Ends | undefined;
      if (!s || typeof s.maxzoom !== 'number') continue;
      const path = /tiles\/[\w-]+\.pmtiles$/.exec(s.url ?? '')?.[0], own = Math.max(before.get(id) ?? 0, s.maxzoom);
      const kept = !size ? undefined : path ? zoomKept(path, size) : s.tiles?.[0]?.startsWith('land://') ? heightsKept(size) : undefined;
      const goal = kept === undefined ? own : Math.min(own, kept);
      if (goal === s.maxzoom) continue;
      before.set(id, own); s.maxzoom = goal; changed = true;
    }
    if (changed) (map as unknown as { _update?(style?: boolean): void })._update?.(); // a map that stands still looks again
  };
}

export function install(native: Native, on: On): void {
  native.packCatalog('[]'); // a new page: what the last one used does not count any more
  const start = (atlas: AtlasApi): void => {
    void atlas.data.json<Catalog>('catalog.json').then((c) => { if (c) native.packCatalog(JSON.stringify(versions(c))); }).catch(() => undefined);
    document.head.append(el('style', {}, css));
    const dialog = new Dialog(native, atlas, new URL('.', location.href.split('#')[0]!).href);
    const action = (): void => atlas.addCardAction?.({
      id: 'offline', order: 45, icon: DOWN, label: WORDS.action, match: (s) => BUTTON.includes(s.kind) && !!targetOf(s), pressed: (s) => dialog.list().some((k) => k.id === s.id && k.state === 'ready'),
      run: (s) => dialog.open(dialog.list().some((k) => k.id === s.id) ? null : targetOf(s)),
    });
    // The panel itself is empty: it closes at once and opens the dialog. Not while React draws.
    atlas.addPanel({ id: 'packs', title: WORDS.title, icon: DOWN, order: 58, inBar: true, Body: ({ close }) => { setTimeout(() => { close(); dialog.open(); }); return null; } });
    action();
    atlas.on('lang', () => dialog.draw());
    on('pack', (v) => { dialog.told(v); if (v.state === 'ready') action(); });
    const picture = ownPicture(atlas, () => dialog.online());
    const ends = endAtKept(atlas, dialog);
    atlas.map.on('idle', picture);
    on('net', () => { dialog.draw(); picture(); void ends(); });
    // By the clock: during a drive the map is never idle. Modules add their sources one after the other.
    let was = true;
    setInterval(() => { const online = dialog.online(); if (!online || !was) { picture(); void ends(); } was = online; }, 1000);
  };
  const timer = setInterval(() => {
    const atlas = (window as unknown as { atlas?: AtlasApi }).atlas;
    if (atlas) { clearInterval(timer); start(atlas); }
  }, 100);
}

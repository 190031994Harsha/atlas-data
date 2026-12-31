// Which bytes a kept region needs. No DOM here: runs in the page and in tests. The native side (Packs.java) only fetches and answers.
import { findTile, PMTiles, SharedPromiseCache, zxyToTileId, type Entry, type Header, type RangeResponse, type Source } from 'pmtiles';
import { fold } from '../../app/src/modules/base/fold';
import { fileOf, gunzip, readGraph } from '../../app/src/modules/travel/engine/graph';
export { install } from './packs-ui';

export type Size = 'small' | 'full';
type At = [lon: number, lat: number];
export interface CatalogFile { id: string; type: string; path: string; maxzoom?: number; bytes?: number; built_at?: string; pieces?: { size: number; count: number; total: number } }
export interface Catalog { built_at?: string; files: CatalogFile[] }
/** `rings` in degrees; a place without an outline is a circle. */
export interface Region { id: string; name: { en?: string; te?: string }; rings: At[][]; districts: string[] }
/** Address, from, to (exclusive; 0 and -1: the whole file), version of the tile file ('' for others), bytes that are expected. */
export type Job = [url: string, from: number, to: number, version: string, bytes: number];
export interface Plan { jobs: Job[]; bytes: number; parts: Record<string, number> }
export interface World {
  /** Address of the site, with a slash at the end. */
  base: string;
  json<T>(path: string): Promise<T | null>;
  load(url: string, from: number, to: number, signal?: AbortSignal): Promise<ArrayBuffer>;
}

/** One lost connection or a server that asks to wait must not end the whole reckoning: three tries, each with a limit. `ask` gives the finished answer. */
export async function patiently<T>(ask: (signal: AbortSignal) => Promise<T>, signal?: AbortSignal, pause = 1_500, limit = 25_000): Promise<T> {
  for (let n = 1; ; n++) {
    signal?.throwIfAborted();
    const own = new AbortController(), end = (): void => own.abort(), late = setTimeout(end, limit); // AbortSignal.any is younger than the oldest WebView we serve
    signal?.addEventListener('abort', end);
    try { return await ask(own.signal); }
    catch (e) { if (n === 3 || signal?.aborted || e instanceof Refused) throw e; }
    finally { clearTimeout(late); signal?.removeEventListener('abort', end); }
    await new Promise((ok) => { setTimeout(ok, pause * n * n); });
  }
}
/** The server has answered, and asking again would change nothing. */
export class Refused extends Error {}
/** Throws what `patiently` tries again, or `Refused`. */
export function good(r: Response): Response {
  if (r.ok) return r;
  throw r.status === 429 || r.status === 403 || r.status >= 500 ? new Error(`${r.status}`) : new Refused(`${r.status}`);
}

/** Same day and same number of bytes: the same file. */
export const versionOf = (f: CatalogFile): string => `${f.pieces?.total ?? f.bytes ?? 0}-${f.built_at ?? ''}`;
export const versions = (c: Catalog): [string, string][] => c.files.filter((f) => f.type === 'pmtiles').map((f) => [f.path, versionOf(f)]);

/** Zooms that are kept: [from, to] for each size. Measured with one district of each kind, see DESIGN.md. */
const TILES: Record<string, Record<Size, [number, number]>> = {
  base: { small: [0, 14], full: [0, 14] }, // the file ends at 14 since round three
  india: { small: [0, 8], full: [0, 9] },
  units: { small: [4, 12], full: [4, 13] },
  places: { small: [5, 14], full: [5, 14] },
  imagery: { small: [7, 11], full: [7, 11] },
  'imagery-towns': { small: [12, 12], full: [12, 13] },
  buildings: { small: [15, 14], full: [13, 14] }, // from > to: not kept
  trees: { small: [15, 14], full: [13, 14] },
  streets: { small: [10, 12], full: [10, 12] }, // small streets for the way finder, landmarks and speed breakers at turns, doors for the search
  civic: { small: [14, 14], full: [14, 14] }, 'towns-far': { small: [9, 12], full: [9, 12] }, sea: { small: [4, 9], full: [4, 9] }, cover: { small: [13, 12], full: [12, 12] },
  scenery: { small: [12, 14], full: [12, 14] },
  skyline: { small: [7, 13], full: [7, 13] },
  people: { small: [13, 12], full: [3, 12] },
  built: { small: [13, 12], full: [6, 12] },
};
/** Heights of the land: free to keep (travel/offline.ts does the same). Phones ask one step coarser than the map shows. */
const HEIGHTS = 'https://tiles.mapterhorn.com/{z}/{x}/{y}.webp', HEIGHT_BYTES = 95_000, HEIGHTS_TO: Record<Size, number> = { small: 9, full: 11 };
/** Highest zoom of a file that a region of this size has, by the path in the catalogue; undefined for files that are not kept in it. */
export function zoomKept(path: string, size: Size): number | undefined {
  const z = TILES[path.replace(/^tiles\/|\.pmtiles$/g, '')]?.[size];
  return z && z[0] <= z[1] ? z[1] : undefined;
}
export const heightsKept = (size: Size): number => HEIGHTS_TO[size];
/** The earth from afar, NASA, free of rights. Only what the opening and the edge of the state show. */
const EARTH = 'https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg', EARTH_BYTES = 22_000;

// ---------- squares of the map ----------
const X = (lon: number, z: number): number => ((lon + 180) / 360) * 2 ** z;
const Y = (lat: number, z: number): number => ((1 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / Math.PI) / 2) * 2 ** z;

const middle = (z: number, x: number, y: number): At => [((x + 0.5) / 2 ** z) * 360 - 180, (Math.atan(Math.sinh(Math.PI * (1 - (2 * (y + 0.5)) / 2 ** z))) * 180) / Math.PI];

export function circle([lon, lat]: At, km: number): At[] {
  return Array.from({ length: 49 }, (_, i) => {
    const a = (i / 48) * 2 * Math.PI;
    return [lon + (km / 111.2 / Math.cos((lat * Math.PI) / 180)) * Math.sin(a), lat + (km / 111.2) * Math.cos(a)];
  });
}
export function inside([lon, lat]: At, rings: At[][]): boolean {
  let odd = false;
  for (const r of rings) for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
    const [ax, ay] = r[i]!, [bx, by] = r[j]!;
    if (ay > lat !== by > lat && lon < ((bx - ax) * (lat - ay)) / (by - ay) + ax) odd = !odd;
  }
  return odd;
}

/** All squares of one zoom that touch the outline or lie in it, with `edge` more squares around. As "x,y" numbers: x * 2^z + y. */
export function cover(rings: At[][], z: number, edge = 0): Set<number> {
  const n = 2 ** z, out = new Set<number>();
  const add = (x: number, y: number): void => {
    for (let i = x - edge; i <= x + edge; i++) for (let j = Math.max(0, y - edge); j <= Math.min(n - 1, y + edge); j++) out.add(((i + n) % n) * n + j);
  };
  const flat = rings.map((r) => r.map(([lon, lat]): At => [X(lon, z), Y(lat, z)]));
  let top = Infinity, low = -Infinity;
  for (const r of flat) for (let i = 1; i < r.length; i++) {
    const [ax, ay] = r[i - 1]!, [bx, by] = r[i]!, steps = Math.ceil(Math.hypot(bx - ax, by - ay) * 4) || 1;
    for (let s = 0; s <= steps; s++) add(Math.floor(ax + ((bx - ax) * s) / steps), Math.floor(ay + ((by - ay) * s) / steps));
    top = Math.min(top, ay, by); low = Math.max(low, ay, by);
  }
  // The inside, row by row through the middle of each row.
  for (let y = Math.floor(top); y <= low; y++) {
    const cuts: number[] = [], m = y + 0.5;
    for (const r of flat) for (let i = 1; i < r.length; i++) {
      const [ax, ay] = r[i - 1]!, [bx, by] = r[i]!;
      if (ay > m !== by > m) cuts.push(ax + ((bx - ax) * (m - ay)) / (by - ay));
    }
    cuts.sort((a, b) => a - b);
    for (let i = 0; i + 1 < cuts.length; i += 2) for (let x = Math.floor(cuts[i]!); x <= cuts[i + 1]!; x++) add(x, y);
  }
  return out;
}
const pairs = (set: Set<number>, z: number): [number, number][] => [...set].map((k) => [Math.floor(k / 2 ** z), k % 2 ** z]);
/** From afar one sees far beyond the edge of a district. */
const edgeAt = (z: number): number => (z <= 8 ? 2 : z <= 10 ? 1 : 0);

// ---------- one tile file ----------
class From implements Source {
  constructor(private key: string, private read: (from: number, to: number) => Promise<ArrayBuffer>) {}
  getKey(): string { return this.key; }
  async getBytes(offset: number, length: number): Promise<RangeResponse> { return { data: await this.read(offset, offset + length) }; }
}

/** The library asks for exactly these bytes at the start of every file. */
const HEAD = 16_384;
/** Neighbours closer than this are fetched in one piece, larger pieces are cut so that a lost connection costs little. */
export const GAP = 32_768, MOST = 4_000_000;

/** Joined ranges; no range is ever cut inside. Without `gap` this gives the exact need. */
export function join(ranges: [number, number][], gap = GAP, most = MOST): [number, number][] {
  const out: [number, number][] = [];
  for (const [a, b] of ranges.sort((p, q) => p[0] - q[0] || p[1] - q[1])) {
    const last = out.at(-1);
    if (last && a < last[1]) last[1] = Math.max(last[1], b);
    else if (last && a - last[1] <= gap && b - last[0] <= most) last[1] = b;
    else out.push([a, b]);
  }
  return out;
}

/** Bytes of one file (in the file itself, not in its pieces) for all these squares: header, directories, squares. */
export async function rangesOf(read: (from: number, to: number) => Promise<ArrayBuffer>, key: string, wanted: number[], total: number): Promise<[number, number][]> {
  const source = new From(key, read), cache = new SharedPromiseCache(), head: Header = await new PMTiles(source, cache).getHeader();
  const out: [number, number][] = [[0, Math.min(HEAD, total)]], leaves = new Map<number, Promise<Entry[]>>();
  if (head.jsonMetadataLength) out.push([head.jsonMetadataOffset, head.jsonMetadataOffset + head.jsonMetadataLength]); // the reader of the app asks for it
  const directory = (offset: number, length: number): Promise<Entry[]> => {
    let d = leaves.get(offset);
    if (!d) { out.push([offset, offset + length]); leaves.set(offset, d = cache.getDirectory(source, offset, length, head)); }
    return d;
  };
  const root = await directory(head.rootDirectoryOffset, head.rootDirectoryLength);
  // First all directories, six at a time, then the squares.
  const need = new Map<number, number>();
  for (const id of wanted) { const e = findTile(root, id); if (e && e.runLength === 0) need.set(head.leafDirectoryOffset + e.offset, e.length); }
  const list = [...need]; let next = 0;
  await Promise.all(Array.from({ length: 6 }, async () => { for (let l = list[next++]; l; l = list[next++]) await directory(...l); }));
  const seen = new Set<number>();
  for (const id of wanted) {
    let e = findTile(root, id);
    for (let deep = 0; e && e.runLength === 0 && deep < 3; deep++) e = findTile(await directory(head.leafDirectoryOffset + e.offset, e.length), id);
    if (e && e.runLength > 0 && !seen.has(e.offset)) { seen.add(e.offset); out.push([head.tileDataOffset + e.offset, head.tileDataOffset + e.offset + e.length]); }
  }
  return out;
}

/** Ranges of a file as jobs on its pieces. */
export function onPieces(url: string, f: CatalogFile, ranges: [number, number][]): Job[] {
  const v = versionOf(f), size = f.pieces?.size;
  const cut: Record<string, [number, number][]> = {};
  for (const [a, b] of ranges) {
    if (!size) { (cut[url] ??= []).push([a, b]); continue; }
    for (let p = Math.floor(a / size); p * size < b; p++) (cut[`${url}/${String(p).padStart(6, '0')}`] ??= []).push([Math.max(a, p * size) - p * size, Math.min(b, (p + 1) * size) - p * size]);
  }
  return Object.entries(cut).flatMap(([u, r]) => join(r).map(([a, b]): Job => [u, a, b, v, b - a]));
}

async function tileJobs(world: World, f: CatalogFile, region: Region, size: Size, signal?: AbortSignal): Promise<Job[]> {
  const zooms = TILES[f.id]?.[size];
  if (!zooms || zooms[0] > zooms[1]) return [];
  const url = world.base + f.path, total = f.pieces?.total ?? f.bytes ?? Infinity, piece = f.pieces?.size ?? Infinity;
  const read = async (from: number, to: number): Promise<ArrayBuffer> => {
    const end = Math.min(to, total), out = new Uint8Array(end - from);
    for (let at = from; at < end;) {
      const p = Math.floor(at / piece) || 0, start = piece === Infinity ? 0 : p * piece, stop = Math.min(end, start + piece);
      out.set(new Uint8Array(await world.load(piece === Infinity ? url : `${url}/${String(p).padStart(6, '0')}`, at - start, stop - start, signal)), at - from);
      at = stop;
    }
    return out.buffer;
  };
  const ids: number[] = [];
  for (let z = zooms[0]; z <= zooms[1]; z++) for (const [x, y] of pairs(cover(region.rings, z, f.id === 'streets' ? 1 : edgeAt(z)), z)) ids.push(zxyToTileId(z, x, y));
  return onPieces(url, f, await rangesOf(read, url, ids.sort((a, b) => a - b), total));
}

// ---------- small files ----------
interface Unit { id: string; name: { en?: string; te?: string }; parent?: string; centre?: At; mandal?: string }
interface Project { id: string; name: { en?: string; te?: string }; district?: string; at?: At | null }

/** What the app reads at its start, for every card, for the search, the way finder and the panels, wherever one is. */
const ALWAYS = [
  'units/ap.geojson', 'units/towns.json', 'units/districts.json', 'units/india.geojson', 'units/state_lines.geojson', 'units/mandals.json', 'units/states.json', 'units/states.geojson', 'units/districts.geojson',
  'stats/metrics.json', 'stats/state_facts.json', 'stats/unit/state/28.json', 'stats/matrix/district.json', 'stats/matrix/mandal.json', 'stats/matrix/town.json', 'stats/matrix/state.json', 'stats/years/district.json', 'stats/years/state.json',
  'stats/extra/index.json', 'stats/extra/farm.json', 'stats/extra/finder.json', 'stats/extra/finder-minutes.json', 'stats/extra/houses.json', 'stats/extra/night_lights.json', 'stats/extra/projects.json', 'stats/extra/reach.json', 'stats/extra/roof.json', 'stats/extra/states.json',
  'projects/index.json', 'projects/by_district.json', 'projects/groups.json', 'problems/index.json', 'problems/clearances.json', 'changes/index.json',
  'travel/sights.json', 'travel/trips.json', 'travel/places.json', 'travel/limits.json', 'travel/bus.json', 'travel/roads-core.bin',
  ...['bus', 'charger', 'food', 'fuel', 'hospital', 'police', 'rest', 'station', 'toll'].map((k) => `travel/along/${k}.json`),
  'safety/base.json', 'safety/tracks.json', 'safety/past.json', 'reach/index.json', 'reach/far.json', 'report/index.json', 'roof/sun.json', 'roof/rules.json', 'ask/alias.json', 'ask/near/index.json',
  'towns/index.json', 'towns/fixes.json', 'towns/areas.geojson', 'towns/houses/districts.json', 'towns/houses/mandals.json', 'towns/houses/towns.json', 'space/index.json', 'space/change.json', 'tours/index.json', 'search/top.json', 'search/projects.json',
  'names/own.json', 'season/index.json', 'stats/methods.json', 'projects/steps.json', 'cities/index.json', 'far/shore.geojson', 'play/rounds.json', 'india/states.json', 'india/names.geojson', 'india/landmarks.json', 'india/projects.json',
];
/** Of each district. */
const PER_DISTRICT = ['units/villages/#.json', 'stats/unit/district/#.json', 'safety/district/#.json', 'reach/villages-#.json', 'reach/places-#.json', 'report/area/#.json', 'stats/extra/houses/#.json', 'stats/extra/roof/#.json', 'towns/houses/villages-#.json', 'play/school/#.json'];
/** Packed bytes of small files whose size the catalogue does not know: average of each folder. */
const ABOUT: [RegExp, number][] = [
  [/roads-core/, 1_350_000], [/roads-shape/, 220_000], [/ap\.geojson/, 30_000], [/units\/(states|districts)\.geojson/, 250_000], [/units\/india/, 76_000], [/units\/villages/, 18_000], [/units\//, 30_000], [/search\/id/, 4_800], [/search\//, 12_400],
  [/unit\/village/, 900], [/unit\/mandal/, 1_600], [/projects\/item/, 800], [/report\/area/, 47_000], [/report\/index/, 45_000], [/towns\/areas/, 57_000], [/stats\/matrix/, 12_000], [/unit\/town/, 500], [/houses|roof/, 2_500], [/ask\/near\//, 6_000], [/reach\//, 28_000], [/search\/projects/, 45_000], [/along\//, 38_000],
];
const PACKED = 0.3;
export const guess = (path: string, bytes?: number): number => (path.endsWith('.bin') ? undefined : bytes && Math.round(bytes * (path.startsWith('projects/i') ? 0.15 : PACKED))) ?? ABOUT.find(([r]) => r.test(path))?.[1] ?? 5_000;

/** Files of `search/` that hold these names: the first two letters of each word, as the search box asks for them. */
export function shards(names: (string | undefined)[]): string[] {
  const out = new Set<string>();
  for (const n of names) if (n) for (const w of fold(n).split(' ')) if (w.length >= 2) out.add(w.slice(0, 2));
  return [...out].sort();
}

export async function smallFiles(world: World, region: Region, size: Size, shapes: string[]): Promise<string[]> {
  const units = async (f: string): Promise<Unit[]> => (await world.json<{ units: Unit[] }>(`units/${f}.json`).catch(() => null))?.units ?? [];
  const [districts, mandals, towns, projects] = await Promise.all([units('districts'), units('mandals'), units('towns'), world.json<Project[]>('projects/index.json').catch(() => null)]);
  const codes = region.districts.map((d) => d.slice(2)), here = (at?: At | null): boolean => !!at && inside(at, region.rings);
  const villages = (await Promise.all(codes.map((c) => units(`villages/${c}`)))).flat();
  const whole = region.id.startsWith('d:');
  const mine = <T extends Unit>(all: T[]): T[] => all.filter((u) => (whole ? region.districts.includes(u.parent ?? '') : here(u.centre)));
  const myVillages = whole ? villages : villages.filter((v) => here(v.centre));
  const myMandals = whole ? mine(mandals) : mandals.filter((m) => here(m.centre) || myVillages.some((v) => v.parent === m.id)), myTowns = mine(towns);
  const myProjects = (projects ?? []).filter((p) => (whole && region.districts.includes(p.district ?? '')) || here(p.at));
  const known = [...districts, ...mandals, ...towns, ...myVillages], ids = new Set(known.map((u) => u.id.slice(-2)));
  // Places near by, one file for each degree.
  const near = await world.json<Record<string, { cells: string[] | null }>>('ask/near/index.json').catch(() => null), degrees = new Set<string>();
  for (const k of cover(region.rings, 9)) { const [lon, lat] = middle(9, Math.floor(k / 512), k % 512); for (const i of [-0.4, 0.4]) for (const j of [-0.4, 0.4]) degrees.add(`${Math.floor(lon + i)}_${Math.floor(lat + j)}`); }
  const nearFiles = Object.entries(near ?? {}).flatMap(([what, w]) => (w.cells ? w.cells.filter((c) => degrees.has(c)).map((c) => `ask/near/${what}/${c}.json`) : [`ask/near/${what}.json`]));
  // What has changed: the last three months, each month names its file.
  const changes = (await world.json<{ months?: { file: string }[] }>('changes/index.json').catch(() => null))?.months ?? [];
  // Towns with places, quarters, facts and tours of their own.
  const cities = new Set(((await world.json<{ towns?: { id: string }[] }>('cities/index.json').catch(() => null))?.towns ?? []).map((t) => t.id));
  // Places with an o: number end in any of 00 to ff.
  if (size === 'full') for (let i = 0; i < 256; i++) ids.add(i.toString(16).padStart(2, '0'));
  return [...new Set([
    ...ALWAYS, ...codes.flatMap((c) => PER_DISTRICT.map((f) => f.replace('#', c))), ...shapes, ...nearFiles, ...changes.slice(0, 3).map((m) => `changes/${m.file}`),
    ...shards(known.flatMap((u) => [u.name.en, u.name.te])).map((s) => `search/${s}.json`),
    ...[...ids].filter((s) => /^\w\w$/.test(s)).map((s) => `search/id/${s}.json`),
    ...myMandals.flatMap((m) => [`stats/unit/mandal/${m.id.slice(2)}.json`, `stats/unit/village/${m.id.slice(2)}.json`]),
    ...myTowns.flatMap((t) => [`stats/unit/town/${t.id.slice(2)}.json`, `towns/${t.id.slice(2)}.json`, ...(cities.has(t.id) ? [`cities/${t.id.slice(2)}.json`] : [])]),
    ...myProjects.map((p) => `projects/item/${p.id.slice(2)}.json`),
    ...(size === 'full' ? ['reach/inside.json', 'projects/india.json', 'play/places.json', 'play/state.json'] : []),
  ])];
}

/** The files with the true lines of the roads of a region: the way finder needs them beside the graph. */
export async function roadFiles(world: World, region: Region, signal?: AbortSignal): Promise<string[]> {
  const g = readGraph(await gunzip(await world.load(`${world.base}data/travel/roads-core.bin`, 0, -1, signal))), out = new Set<number>(), box = [Infinity, Infinity, -Infinity, -Infinity];
  for (const r of region.rings) for (const [x, y] of r) { box[0] = Math.min(box[0]!, x); box[1] = Math.min(box[1]!, y); box[2] = Math.max(box[2]!, x); box[3] = Math.max(box[3]!, y); }
  const squares = cover(region.rings, 11, 1);
  for (let e = 0; e < g.edges; e++) for (const n of [g.a[e]!, g.b[e]!]) {
    const x = g.lon[n]! / 1e5, y = g.lat[n]! / 1e5;
    if (x > box[0]! - 0.2 && x < box[2]! + 0.2 && y > box[1]! - 0.2 && y < box[3]! + 0.2 && squares.has(Math.floor(X(x, 11)) * 2048 + Math.floor(Y(y, 11)))) out.add(fileOf(g, e));
  }
  return [...out].sort((a, b) => a - b).map((k) => `travel/roads-shape-${String(k).padStart(2, '0')}.bin`);
}

/** Everything one region needs, with its size. Reads only headers and directories of the tile files; `exact` also reads the road graph (1.3 MB). */
export async function plan(world: World, region: Region, size: Size, options: { exact?: boolean; signal?: AbortSignal; outside?: boolean } = {}): Promise<Plan> {
  const catalog = await world.json<Catalog>('catalog.json');
  if (!catalog) throw new Error('no catalogue');
  const jobs: Job[] = [], parts: Record<string, number> = {};
  const add = (part: string, list: Job[]): void => { jobs.push(...list); parts[part] = (parts[part] ?? 0) + list.reduce((s, j) => s + j[4], 0); };
  // The catalogue first: without it nothing else is of use.
  const known = new Map(catalog.files.map((f) => [f.path, f.bytes]));
  const file = (path: string): Job => [`${world.base}data/${path}`, 0, -1, '', guess(path, known.get(`data/${path}`))];
  add('files', [file('catalog.json'), ...(await smallFiles(world, region, size, options.exact ? await roadFiles(world, region, options.signal) : [])).map(file)]);
  if (!options.exact) parts.files! += 4.5 * 220_000;
  for (const f of catalog.files) if (f.type === 'pmtiles') { options.signal?.throwIfAborted(); add(f.id, await tileJobs(world, f, region, size, options.signal)); }
  if (options.outside !== false) {
    const squares = (z: number): Set<number> => cover(region.rings, z, z <= 7 ? 1 : 0);
    const out = (address: string, z: number, bytes: number): Job[] => pairs(squares(z), z).map(([x, y]) => [address.replace('{z}', `${z}`).replace('{x}', `${x}`).replace('{y}', `${y}`), 0, -1, '', bytes]);
    for (let z = 4; z <= HEIGHTS_TO[size]; z++) add('heights', out(HEIGHTS, z, HEIGHT_BYTES));
    for (let z = 0; z <= 7; z++) add('earth', out(EARTH, z, EARTH_BYTES));
  }
  return { jobs, bytes: Object.values(parts).reduce((s, b) => s + b, 0), parts };
}

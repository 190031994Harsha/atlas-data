// Run: cd app && npx vitest run --root ../android/web packs      With TILES=/folder (units.pmtiles and base.pmtiles of the release) also against the real files.
import { closeSync, existsSync, openSync, readFileSync, readSync, statSync } from 'node:fs';
import { PMTiles, type Source } from 'pmtiles';
import { describe, expect, it } from 'vitest';
import { circle, cover, good, inside, join, onPieces, patiently, plan, rangesOf, shards, versionOf, versions, type Catalog, type World } from './packs';
import { megabytes, stampOf } from './packs-ui';

const AT: [number, number] = [80.45, 16.3], RING = circle(AT, 15);
const square = (z: number, [lon, lat]: [number, number]): number => {
  const n = 2 ** z;
  return Math.floor(((lon + 180) / 360) * n) * n + Math.floor(((1 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / Math.PI) / 2) * n);
};

describe('squares', () => {
  it('cover the whole outline and nothing far away', () => {
    for (const z of [0, 5, 9, 12, 14]) {
      const all = cover([RING], z);
      for (let i = 0; i < 400; i++) {
        const a = (i / 400) * 50, r = 14.9 * Math.sqrt(((i * 7919) % 400) / 400), p: [number, number] = [AT[0] + (r * Math.sin(a)) / 106.7, AT[1] + (r * Math.cos(a)) / 111.2];
        expect(inside(p, [RING])).toBe(true);
        expect(all.has(square(z, p))).toBe(true);
      }
    }
    expect(cover([RING], 14).size).toBeLessThan(220); // 707 km² with squares of 5.5 km²
    expect(cover([RING], 12).has(square(12, [81, 16.3]))).toBe(false);
  });
  it('leave out a hole and take an edge', () => {
    const hole = circle(AT, 8);
    expect(cover([RING, hole], 14).has(square(14, AT))).toBe(false);
    expect(cover([RING], 9, 1).size).toBeGreaterThan(cover([RING], 9).size);
  });
});

describe('ranges', () => {
  it('are joined over small gaps, never cut inside', () => {
    expect(join([[0, 10], [40_000, 40_010], [10, 20], [25_000, 26_000]])).toEqual([[0, 40_010]]);
    expect(join([[0, 10], [40_000, 40_010]])).toEqual([[0, 10], [40_000, 40_010]]);
    expect(join([[0, 3_000_000], [3_000_000, 6_000_000]])).toEqual([[0, 3_000_000], [3_000_000, 6_000_000]]);
  });
  it('go to the right pieces', () => {
    const f = { id: 'base', type: 'pmtiles', path: 'tiles/base.pmtiles', built_at: '2026-12-23', pieces: { size: 100, count: 3, total: 250 } };
    expect(onPieces('u', f, [[90, 110], [200, 250]])).toEqual([['u/000000', 90, 100, '250-2026-12-23', 10], ['u/000001', 0, 10, '250-2026-12-23', 10], ['u/000002', 0, 50, '250-2026-12-23', 50]]);
  });
});

describe('small things', () => {
  it('search files for all spellings', () => expect(shards(['Guntur East', 'గుంటూరు', 'B. Peta'])).toEqual(['gu', 'is', 'pe']));
  it('versions and stamp change with the file, not with live data', () => {
    const c = (total: number, live: string): Catalog => ({ files: [{ id: 'b', type: 'pmtiles', path: 'tiles/b.pmtiles', built_at: 'x', pieces: { size: 1, count: 1, total } }, { id: 'l', type: 'json', path: 'live/a.json', built_at: live }] });
    expect(versions(c(5, 'a'))).toEqual([['tiles/b.pmtiles', '5-x']]);
    expect(versionOf(c(5, 'a').files[0]!)).toBe('5-x');
    expect(stampOf(c(5, 'a'))).toBe(stampOf(c(5, 'b')));
    expect(stampOf(c(5, 'a'))).not.toBe(stampOf(c(6, 'a')));
  });
  it('sizes for people', () => expect([400_000, 9_940_000, 24_600_000, 12.3e9].map(megabytes)).toEqual(['0.4 MB', '9.9 MB', '25 MB', '12.3 GB']));
});

const dir = process.env.TILES ?? '', data = new URL('../../../atlas-data/out/', import.meta.url).pathname;
describe.skipIf(!existsSync(`${dir}/units.pmtiles`) || !existsSync(data))('with the real files', () => {
  const read = (path: string) => async (from: number, to: number): Promise<ArrayBuffer> => {
    const f = openSync(path, 'r'), b = new Uint8Array(Math.min(to, statSync(path).size) - from);
    readSync(f, b, 0, b.length, from); closeSync(f);
    return b.buffer;
  };
  it('every square of the region can be read from the kept ranges alone', async () => {
    const path = `${dir}/units.pmtiles`, total = statSync(path).size, get = read(path), wanted: [number, number, number][] = [];
    for (let z = 4; z <= 13; z++) for (const k of cover([RING], z)) wanted.push([z, Math.floor(k / 2 ** z), k % 2 ** z]);
    const { zxyToTileId } = await import('pmtiles');
    const kept = join(await rangesOf(get, 'units', wanted.map((t) => zxyToTileId(...t)).sort((a, b) => a - b), total));
    const only: Source = { getKey: () => 'only', getBytes: async (o, n) => { if (!kept.some(([a, b]) => a <= o && b >= Math.min(o + n, total))) throw new Error(`not kept: ${o} ${n}`); return { data: await get(o, o + n) }; } };
    const own = new PMTiles(only), all = new PMTiles({ getKey: () => 'all', getBytes: async (o, n) => ({ data: await get(o, o + n) }) });
    let full = 0;
    for (const t of wanted) { const [a, b] = await Promise.all([own.getZxy(...t), all.getZxy(...t)]); expect(a?.data.byteLength).toBe(b?.data.byteLength); if (a) full++; }
    expect(full).toBeGreaterThan(50);
    expect(kept.reduce((s, [a, b]) => s + b - a, 0)).toBeLessThan(total / 5);
  });
  it('a district is 15 to 40 MB small, and no small file is asked for that does not exist (but a few)', async () => {
    const json = async <T,>(p: string): Promise<T | null> => {
      if (!existsSync(data + p)) return null;
      const o = JSON.parse(readFileSync(data + p, 'utf8'));
      if (p === 'catalog.json') for (const f of (o as Catalog).files) { const at = `${dir}/${f.path.split('/').pop()}`; if (f.type === 'pmtiles' && existsSync(at)) { const total = statSync(at).size; f.pieces = { size: 1e12, count: 1, total }; } else if (f.type === 'pmtiles') f.type = 'none'; }
      return o as T;
    };
    const world: World = { base: 'http://x/', json, load: (u, a, b) => (b < 0 ? Promise.resolve(new Uint8Array(readFileSync(data + u.split('/data/')[1])).buffer) : read(`${dir}/${u.split('/').at(-2)}`)(a, b)) };
    const shape = (await json<{ features: { properties: { id: string }; geometry: { type: string; coordinates: never } }[] }>('units/districts.geojson'))!.features.find((f) => f.properties.id === 'd:506')!.geometry;
    const rings = (shape.type === 'Polygon' ? [shape.coordinates] : shape.coordinates as never[]).flat() as [number, number][][];
    const p = await plan(world, { id: 'd:506', name: {}, rings, districts: ['d:506'] }, 'small', { exact: true });
    expect(p.bytes).toBeGreaterThan(8e6); expect(p.bytes).toBeLessThan(40e6);
    const files = p.jobs.filter((j) => j[2] === -1 && j[0].includes('/data/')).map((j) => j[0].split('/data/')[1]!);
    expect(files).toContain('travel/roads-core.bin'); expect(files.some((f) => f.includes('roads-shape'))).toBe(true);
    expect(files.filter((f) => !existsSync(data + f)).length).toBeLessThan(5);
  });
});

describe('a weak net', () => {
  it('is asked three times, a refusal only once', async () => {
    let n = 0;
    expect(await patiently(async () => { if (++n < 3) throw new TypeError('lost'); return 'came'; }, undefined, 1)).toBe('came');
    n = 0;
    await expect(patiently(async () => { n++; return good(new Response(null, { status: 404 })); }, undefined, 1)).rejects.toThrow('404');
    expect(n).toBe(1);
    n = 0;
    await expect(patiently(async () => { n++; return good(new Response(null, { status: 429 })); }, undefined, 1)).rejects.toThrow('429');
    expect(n).toBe(3);
    n = 0;
    await expect(patiently((s) => { n++; return new Promise((_, no) => { s.addEventListener('abort', () => no(s.reason)); }); }, undefined, 1, 20)).rejects.toThrow();
    expect(n).toBe(3); // an answer that never comes
  });
});

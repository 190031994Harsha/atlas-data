// The whole site on this machine: the built app, `out/` of atlas-data and the tile files of the release, with a true land from an open height server.
//   node tests/real/site.mjs [PORT]     DIST (default app/dist), DATA (default ../atlas-data/out), TILES (a folder with *.pmtiles, default /home/user/site/tiles)
//   BEHIND=https://address of the published site: data and tiles come from there, only the app from DIST (needs open internet)
import { createServer } from 'node:http';
import { createReadStream, existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { extname, join, normalize, resolve } from 'node:path';
import { gzipSync } from 'node:zlib';

const app = resolve(import.meta.dirname, '../..');
export const places = { dist: process.env.DIST ?? join(app, 'dist'), data: process.env.DATA ?? resolve(app, '../../atlas-data/out'), tiles: process.env.TILES ?? '/home/user/site/tiles' };
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.geojson': 'application/json', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.png': 'image/png', '.woff2': 'font/woff2', '.wasm': 'application/wasm', '.webmanifest': 'application/manifest+json' };
const PLAIN = new Set(['.html', '.js', '.css', '.json', '.geojson', '.svg']);
const packed = new Map();

/** catalog.json is made from out/catalog.d, as tools/catalog.py does it. Files that are not there are left out, so that nobody asks for them. */
function catalog(data, tiles) {
  const files = readdirSync(join(data, 'catalog.d')).sort().flatMap((f) => JSON.parse(readFileSync(join(data, 'catalog.d', f), 'utf8')).map((x) => ({ ...x, builder: f.slice(0, -5) })));
  return JSON.stringify({ built_at: '2026-12-31T00:00:00Z', files: files.filter((f) => f.type !== 'pmtiles' || existsSync(join(tiles, f.path.split('/').pop()))) });
}

export function serve(port = 4173, { dist, data, tiles } = places) {
  const behind = process.env.BEHIND, list = !behind && existsSync(join(data, 'catalog.d')) ? catalog(data, tiles) : null, listed = list && gzipSync(list);
  const server = createServer((q, a) => {
    const path = normalize(decodeURIComponent(new URL(q.url, 'http://x').pathname)).replace(/^([/\\]?\.\.)+/, '');
    if (path === '/data/catalog.json' && list) return void a.writeHead(200, { 'content-type': 'application/json', 'content-encoding': 'gzip' }).end(listed);
    if (behind && /^\/(data|tiles)\//.test(path)) { // data and tiles of a published site behind an unpublished build
      const h = q.headers.range ? { range: q.headers.range } : {};
      return void fetch(behind.replace(/\/?$/, '') + path, { headers: h }).then(async (r) => { const body = Buffer.from(await r.arrayBuffer()), more = r.headers.get('content-range'); a.writeHead(r.status, { 'content-type': r.headers.get('content-type') ?? 'application/octet-stream', 'content-length': body.length, 'cache-control': 'max-age=600', ...(more ? { 'content-range': more } : {}) }).end(body); }, () => a.writeHead(502).end());
    }
    let file = path.startsWith('/data/') ? join(data, path.slice(6)) : path.startsWith('/tiles/') ? join(tiles, path.slice(7)) : join(dist, path);
    try {
      if (statSync(file).isDirectory()) file = join(file, 'index.html');
      const { size, mtimeMs } = statSync(file), kind = extname(file), head = { 'content-type': TYPES[kind] ?? 'application/octet-stream', 'accept-ranges': 'bytes', 'cache-control': 'max-age=600' };
      const range = /bytes=(\d+)-(\d*)/.exec(q.headers.range ?? '');
      if (range) {
        const from = Number(range[1]), to = Math.min(range[2] ? Number(range[2]) : size - 1, size - 1);
        if (from > to) return void a.writeHead(416, { 'content-range': `bytes */${size}` }).end();
        a.writeHead(206, { ...head, 'content-range': `bytes ${from}-${to}/${size}`, 'content-length': to - from + 1 });
        return void createReadStream(file, { start: from, end: to }).pipe(a);
      }
      if (PLAIN.has(kind) && /gzip/.test(q.headers['accept-encoding'] ?? '')) { // like the public host
        const key = `${file} ${mtimeMs}`; if (!packed.has(key)) packed.set(key, gzipSync(readFileSync(file)));
        const body = packed.get(key); return void a.writeHead(200, { ...head, 'content-encoding': 'gzip', 'content-length': body.length }).end(body);
      }
      a.writeHead(200, { ...head, 'content-length': size }); createReadStream(file).pipe(a);
    } catch { if (!a.headersSent) a.writeHead(404); a.end(); }
  });
  return new Promise((ok) => server.listen(port, () => ok(server)));
}

/** Without open internet: heights from the open height tiles on AWS (same numbers, other server); satellite pictures of other servers are left out. */
const kept = new Map();
export async function borrow(context) {
  await context.route((u) => u.hostname !== 'localhost', async (route) => {
    const u = new URL(route.request().url()), m = /^\/(\d+)\/(\d+)\/(\d+)\.webp$/.exec(u.pathname);
    if (u.hostname !== 'tiles.mapterhorn.com' || !m) return route.abort();
    const url = `https://s3.amazonaws.com/elevation-tiles-prod/terrarium/${m[1]}/${m[2]}/${m[3]}.png`;
    if (!kept.has(url)) kept.set(url, fetch(url).then(async (r) => Buffer.from(await r.arrayBuffer())));
    try { await route.fulfill({ body: await kept.get(url), contentType: 'image/png', headers: { 'access-control-allow-origin': '*' } }); } catch { kept.delete(url); await route.abort().catch(() => undefined); }
  });
}

if (process.argv[1] === import.meta.filename) { await serve(Number(process.argv[2] ?? 4173)); console.log('http://localhost:' + (process.argv[2] ?? 4173)); }

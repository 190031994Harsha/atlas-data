// Makes app/src/main/assets/site from the finished web app: a copy of dist, android.js, and one line first in the head of every page.
//   ACCOUNT_NAMES="name-one name-two" node android/build-web.mjs [folder of dist]
// ACCOUNT_NAMES: names that may stand in no file of the package (never written down here). The result with one of them is deleted, and the script fails.
// ANDROID_JS=file takes a ready android.js instead of making it, for machines without app/node_modules.
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const app = resolve(here, '../app');
const dist = resolve(process.argv[2] ?? process.env.DIST ?? join(app, 'dist'));
const site = join(here, 'app/src/main/assets/site');
const names = (process.env.ACCOUNT_NAMES ?? '').split(/[\s,]+/).filter((n) => n.length > 2);
const stop = (why) => { rmSync(site, { recursive: true, force: true }); console.error(`build-web: ${why}`); process.exit(1); };

// Nothing has been touched yet: a wrong call leaves the last result alone.
const refuse = (why) => { console.error(`build-web: ${why}`); process.exit(1); };
if (!names.length) refuse('ACCOUNT_NAMES is empty: nothing could be checked');
if (!existsSync(join(dist, 'index.html'))) refuse('no finished web app: run "npm run build" in app/ first');

/** `import text from './file.css?raw'`, as Vite has it. */
const raw = {
  name: 'raw',
  resolveId: (id, from) => (id.endsWith('?raw') ? resolve(dirname(from), id) : null),
  load: (id) => (id.endsWith('?raw') ? { code: `export default ${JSON.stringify(readFileSync(id.slice(0, -4), 'utf8'))}`, moduleType: 'js' } : null),
};

async function script() {
  if (process.env.ANDROID_JS) return readFileSync(process.env.ANDROID_JS, 'utf8');
  const need = createRequire(join(app, 'package.json'));
  let where;
  try { where = need.resolve('rolldown'); } catch { stop('no app/node_modules: run "npm ci" in app/, or give ANDROID_JS'); }
  const { rolldown } = await import(pathToFileURL(where).href);
  const bundle = await rolldown({ input: join(here, 'web/main.ts'), platform: 'browser', plugins: [raw], resolve: { modules: [join(app, 'node_modules')] }, logLevel: 'warn' });
  const { output } = await bundle.generate({ format: 'iife', minify: true, codeSplitting: false });
  await bundle.close();
  if (output.length !== 1) stop('android.js has to be one file');
  return output[0].code;
}

const js = await script();
rmSync(site, { recursive: true, force: true });
mkdirSync(site, { recursive: true });
// The service worker would answer beside the package; source maps and the page for lost addresses are of no use here.
cpSync(dist, site, { recursive: true, filter: (f) => !/(^|\/)(sw\.js|404\.html|\.DS_Store)$|\.map$/.test(relative(dist, f)) });
writeFileSync(join(site, 'android.js'), js);

const all = readdirSync(site, { recursive: true, withFileTypes: true }).filter((e) => e.isFile()).map((e) => join(e.parentPath, e.name));
let pages = 0;
for (const file of all.filter((f) => f.endsWith('.html'))) {
  const page = readFileSync(file, 'utf8'), up = '../'.repeat(relative(site, file).split(/[\\/]/).length - 1) || './';
  const with_ = page.replace(/<head(\s[^>]*)?>/i, (head) => `${head}<script src="${up}android.js"></script>`);
  if (with_ === page) stop(`${relative(site, file)} has no <head>`);
  writeFileSync(file, with_);
  pages++;
}

const bad = [];
let bytes = 0;
for (const file of all) {
  const b = readFileSync(file), text = b.toString('latin1').toLowerCase(), name = relative(site, file);
  bytes += statSync(file).size;
  if (names.some((n) => text.includes(n.toLowerCase()) || name.toLowerCase().includes(n.toLowerCase()))) bad.push(name);
}
if (bad.length) stop(`an account name stands in ${bad.join(', ')}`);
console.log(`build-web: ${all.length} files, ${(bytes / 2 ** 20).toFixed(1)} MB, ${pages} pages, android.js ${(js.length / 1024).toFixed(1)} KB`);

// The speller for names without a sourced Telugu form. Needs both repositories side by side (the reading side of the model is part of the app).
//   node pipelines/names/train.mjs measure   -> ten parts, each spelled by a model that has not seen it: pipelines/names/measure.json
//   node pipelines/names/train.mjs table     -> learns from all pairs, writes app/src/modules/base/spell/table.json
//   node pipelines/names/train.mjs spell < names.json > telugu.json   (names of villages; used by own.py)
import { registerHooks } from 'node:module';
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { habits, learn, letters, pairs, sounds } from './learn.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const SPELL = resolve(process.env.ATLAS_APP ?? resolve(ROOT, '../atlas/app'), 'src/modules/base/spell');
// The app writes './model' without the ending; Node wants './model.ts'.
registerHooks({ resolve: (what, context, next) => next(/^\.\/\w+$/.test(what) ? `${what}.ts` : what, context) });
const app = (file) => import(pathToFileURL(resolve(SPELL, file)).href);
const { open, pairsOf, sound, spellWord, stacksOf, write } = await app('model.ts'), { SURE_UNIT } = await app('spell.ts');
const folder = resolve(ROOT, 'out/units/villages');
const villages = readdirSync(folder).sort().flatMap((f) => JSON.parse(readFileSync(resolve(folder, f), 'utf8')).units).map((u) => u.name);
const sourced = villages.filter((n) => n.te);

/** What at least three of the learned words have: three, because one or two are English or a slip of the source ("Walfordpeta", "Stafordpeta"). */
function common(good, partsOf) {
  const count = new Map();
  for (const x of good) for (const y of new Set(partsOf(x))) count.set(y, (count.get(y) ?? 0) + 1);
  return [...count].filter(([, n]) => n >= 3).map(([y]) => y).sort().join(' ');
}
/** Table of the app: the n-grams, what a name may look like, and the words with a fixed habit that the n-grams would write otherwise. */
function tableOf(list) {
  const { table, good, dropped } = learn(list, { least: [1, 2, 2, 2, 2] });
  table.pairs = common(good, ([w]) => pairsOf(w));
  table.stacks = common(good, ([, t]) => stacksOf(write(t)));
  const model = open(table);
  table.words = habits(good).filter(([w, t]) => sound(model, w)?.sounds !== t).map(([w, t]) => `${w}=${write(t)}`).join(' ');
  return { table, good, dropped };
}

/** For comparison: one fixed Telugu sound for each English spelling, the longest first, no learning. */
const RULES = Object.entries({
  ksh: 'కష', chh: 'చఛ', sree: 'శరఈ', sri: 'శరఈ', palle: 'పఅలలఎ', palli: 'పఅలలఇ', puram: 'పఉరఅం', peta: 'పఏటఅ', padu: 'పఆడఉ', palem: 'పఆలఎం', konda: 'కఒండఅ', varam: 'వఅరఅం', gudem: 'గఊడఎం', kota: 'కఓటఅ', uru: 'ఊరఉ', ur: 'ఊరఉ',
  ch: 'చ', th: 'త', dh: 'ధ', bh: 'భ', kh: 'ఖ', gh: 'ఘ', ph: 'ఫ', sh: 'శ', aa: 'ఆ', ee: 'ఈ', oo: 'ఊ', ai: 'ఐ', au: 'ఔ', ou: 'ఔ', a: 'అ', i: 'ఇ', u: 'ఉ', e: 'ఎ', o: 'ఒ', y: 'య',
  k: 'క', g: 'గ', c: 'క', j: 'జ', t: 'ట', d: 'డ', n: 'న', p: 'ప', f: 'ఫ', b: 'బ', m: 'మ', r: 'ర', l: 'ల', v: 'వ', w: 'వ', s: 'స', h: 'హ', z: 'జ', q: 'క', x: 'కస' }).sort((a, b) => b[0].length - a[0].length);
function plain(word) {
  let out = '';
  for (let i = 0; i < word.length;) {
    const [en, te] = RULES.find(([k]) => word.startsWith(k, i));
    out += /[nm]/.test(en) && (i + 1 === word.length || (/[^aeiouyhnm]/.test(word[i + 1]))) ? 'ం' : te;
    i += en.length;
  }
  return out;
}

const loose = (s) => s.replace(/[ఆఈఊఏఓటఠడఢణళ]/g, (c) => ({ ఆ: 'అ', ఈ: 'ఇ', ఊ: 'ఉ', ఏ: 'ఎ', ఓ: 'ఒ', ట: 'త', ఠ: 'థ', డ: 'ద', ఢ: 'ధ', ణ: 'న', ళ: 'ల' })[c]);
const palle = (s) => s.replace(/పఅలలఇ$/, 'పఅలలఎ');
function distance(a, b) {
  let row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const next = [i];
    for (let j = 1; j <= b.length; j++) next[j] = Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    row = next;
  }
  return row[b.length];
}
const key = (n) => letters(n.en).replace(/[^a-z]/g, '');
/** The same spelling always falls into the same part: no name is on both sides. */
const part = (k) => { let x = 2166136261; for (const c of k) x = Math.imul(x ^ c.charCodeAt(0), 16777619) >>> 0; return x % 10; };

function measure() {
  const usable = sourced.filter((n) => !/[/([\d]/.test(n.en)), sum = {};
  const add = (who, got, ref) => {
    const s = (sum[who] ??= { names: 0, exact: 0, exact_palle: 0, exact_loose: 0, edits: 0, sounds: 0, none: 0 });
    if (got === null) { s.none++; return; }
    s.names++; s.exact += got === ref; s.exact_palle += palle(got) === palle(ref); s.exact_loose += loose(palle(got)) === loose(palle(ref)); s.edits += distance(got, ref); s.sounds += ref.length;
  };
  for (let fold = 0; fold < 10; fold++) {
    const model = open(tableOf(sourced.filter((n) => part(key(n)) !== fold)).table);
    for (const n of usable.filter((x) => part(key(x)) === fold)) {
      const ref = sounds(n.te), words = letters(n.en).split(/[^a-z]+/).filter(Boolean);
      const told = words.map((w) => spellWord(model, w, SURE_UNIT)), got = told.includes(null) ? null : sounds(told.join(''));
      add('model', got, ref);
      add('rules', words.map(plain).join(''), ref);
      if (fold) add('model, parts 1 to 9 (part 0 was used to choose the settings)', got, ref);
    }
    console.error(fold, sum.model);
  }
  // how far the sources agree with themselves: two villages with the same English name
  const same = new Map();
  for (const n of usable) same.set(key(n), [...(same.get(key(n)) ?? []), sounds(n.te)]);
  let two = 0, agree = 0;
  for (const g of same.values()) if (g.length > 1) for (let i = 0; i < g.length; i++) { two++; agree += g.filter((x, j) => j !== i && x === g[i]).length / (g.length - 1); }
  const share = (x, n) => Math.round((1000 * x) / n) / 1000;
  const out = Object.fromEntries(Object.entries(sum).map(([who, s]) => [who, { names: s.names, left_out: s.none, exact: share(s.exact, s.names), exact_palle_either: share(s.exact_palle, s.names), exact_but_length_and_retroflex: share(s.exact_loose, s.names), edits_per_name: share(s.edits, s.names), edits_per_sound: share(s.edits, s.sounds) }]));
  out.sources_agree_with_themselves = { names: two, share: share(agree, two) };
  mkdirSync(resolve(ROOT, 'work/names'), { recursive: true });
  writeFileSync(resolve(ROOT, 'pipelines/names/measure.json'), JSON.stringify(out, null, 1));
  console.log(JSON.stringify(out, null, 1));
}

const what = process.argv[2];
if (what === 'measure') measure();
else if (what === 'table') {
  const { table, good, dropped } = tableOf(sourced), model = open(table);
  // Mandals and towns stand in many names of stops and shops: their sourced form, where the model alone would write another one.
  const more = new Map(table.words.split(' ').map((x) => x.split('=')));
  for (const file of ['mandals', 'towns']) for (const { name } of JSON.parse(readFileSync(resolve(ROOT, `out/units/${file}.json`), 'utf8')).units) {
    const w = letters(name.en);
    if (/^[a-z]{3,}$/.test(w) && /^[\u0c00-\u0c7f]+$/.test(name.te ?? '') && spellWord(model, w) !== name.te) more.set(w, name.te);
  }
  table.words = [...more].map((x) => x.join('=')).join(' ');
  writeFileSync(resolve(SPELL, 'table.json'), JSON.stringify(table));
  console.log(good.length, 'words learned,', dropped, 'pairs left out as faults of the source,', pairs(sourced).length, 'pairs,', table.words.split(' ').length, 'fixed words');
} else if (what === 'spell') {
  const { speller } = await app('spell.ts'), { unit } = speller(JSON.parse(readFileSync(resolve(SPELL, 'table.json'), 'utf8')));
  console.log(JSON.stringify(JSON.parse(readFileSync(0, 'utf8')).map((en) => unit(en))));
} else throw new Error('measure, table or spell?');

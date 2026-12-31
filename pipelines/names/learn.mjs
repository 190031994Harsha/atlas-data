// Learns the speller from pairs "English name, sourced Telugu name". No packages. Used by train.mjs (all pairs) and by its measurement (nine tenths).
const SIGN = { 'ా': 'ఆ', 'ి': 'ఇ', 'ీ': 'ఈ', 'ు': 'ఉ', 'ూ': 'ఊ', 'ృ': 'ఋ', 'ె': 'ఎ', 'ే': 'ఏ', 'ై': 'ఐ', 'ొ': 'ఒ', 'ో': 'ఓ', 'ౌ': 'ఔ' };
const consonant = (c) => c >= 'క' && c <= 'హ';

/** Telugu letters to sounds: every vowel as a full letter, also the "a" that is not written. గొల్ల = గఒలలఅ */
export function sounds(text) {
  let out = '';
  const s = [...text.normalize('NFC').replace(/[^\u0c00-\u0c7f]/g, '')];
  s.forEach((c, i) => {
    if (consonant(c)) out += c + (SIGN[s[i + 1]] || s[i + 1] === '్' ? '' : 'అ');
    else if (SIGN[c]) out += SIGN[c];
    else if (c !== '్') out += c;
  });
  return out;
}
export const letters = (en) => en.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

/** Pairs of words. Names whose parts do not match one to one (blanks set differently) are taken as one word; names with brackets, "/" or figures teach nothing. */
export function pairs(list) {
  const out = [];
  for (const { en, te } of list) {
    if (!te || /[^\u0c00-\u0c7f\s.\-\u200c]/.test(te) || /[/([\d]/.test(en)) continue;
    const a = letters(en).split(/[^a-z]+/).filter(Boolean), b = te.replace(/\u200c/g, '').split(/[\s.-]+/).filter(Boolean);
    if (a.length === b.length) a.forEach((w, i) => out.push([w, sounds(b[i])]));
    else if (!a.some((x) => x.length === 1)) out.push([a.join(''), sounds(b.join(''))]);
  }
  return out.filter(([w]) => w.length > 1);
}

// Which sounds a letter can stand for at all: the start of the alignment, not its result.
const CLASS = Object.fromEntries(Object.entries({
  k: 'కఖ', c: 'చఛక', g: 'గఘ', j: 'జఝ', t: 'టఠతథ', d: 'డఢదధ', n: 'నణంఞఙ', p: 'పఫ', f: 'ఫ', b: 'బభ', m: 'మం', y: 'యఇఈఎఏ', r: 'రఱఋ', l: 'లళ', v: 'వఉ', w: 'వఉ',
  s: 'సశష', z: 'జ', q: 'క', h: 'హ', a: 'అఆఐఔఎఏ', i: 'ఇఈఐఋ', u: 'ఉఊఋఔఅ', e: 'ఎఏఈఐ', o: 'ఒఓఊఔ', x: 'కషస' }).map(([k, v]) => [k, new Set(v)]));
const LONGEST = 3;
function before(letter, part) {
  if (!part) return 0.05;
  const wrong = [...part].filter((c) => !CLASS[letter]?.has(c)).length;
  return 0.002 ** wrong * [1, 0.05, 0.005][part.length - 1];
}

/** Which letter stands for which sounds: expectation and maximisation over all ways to divide each word. */
export function aligner(words, rounds = 5) {
  let table = null;
  const p = (l, part) => (table ? table[l]?.get(part) ?? 1e-7 * before(l, part) : before(l, part));
  const grid = (n, m, x) => Array.from({ length: n + 1 }, () => new Float64Array(m + 1).fill(x));
  for (let round = 0; round < rounds; round++) {
    const count = {};
    for (const [w, t] of words) {
      const n = w.length, m = t.length, F = grid(n, m, 0), B = grid(n, m, 0);
      F[0][0] = 1; B[n][m] = 1;
      for (let i = 0; i < n; i++) for (let j = 0; j <= m; j++) if (F[i][j]) for (let k = 0; k <= LONGEST && j + k <= m; k++) F[i + 1][j + k] += F[i][j] * p(w[i], t.slice(j, j + k));
      if (!(F[n][m] > 0)) continue;
      for (let i = n - 1; i >= 0; i--) for (let j = 0; j <= m; j++) for (let k = 0; k <= LONGEST && j + k <= m; k++) if (B[i + 1][j + k]) {
        const part = t.slice(j, j + k), x = B[i + 1][j + k] * p(w[i], part), g = (F[i][j] * x) / F[n][m];
        B[i][j] += x;
        if (g > 1e-4) { const c = (count[w[i]] ??= new Map()); c.set(part, (c.get(part) ?? 0) + g); }
      }
    }
    table = Object.fromEntries(Object.entries(count).map(([l, c]) => { const all = [...c.values()].reduce((a, b) => a + b); return [l, new Map([...c].map(([o, x]) => [o, x / all]))]; }));
  }
  return (w, t) => {
    const n = w.length, m = t.length, S = grid(n, m, -Infinity), K = grid(n, m, 0);
    S[0][0] = 0;
    for (let i = 0; i < n; i++) for (let j = 0; j <= m; j++) if (S[i][j] > -Infinity) for (let k = 0; k <= LONGEST && j + k <= m; k++) {
      const x = S[i][j] + Math.log(p(w[i], t.slice(j, j + k)));
      if (x > S[i + 1][j + k]) { S[i + 1][j + k] = x; K[i + 1][j + k] = k; }
    }
    if (S[n][m] === -Infinity) return null;
    const parts = [];
    for (let i = n, j = m; i > 0; i--) { const k = K[i][j]; parts.unshift(t.slice(j - k, j)); j -= k; }
    return { parts, score: S[n][m] / n };
  };
}

/** Pairs below this score do not say the same name (a missing "East", a namesake): faults of the source, they do not teach. */
const FAULT = -1.6;
const START = 1, END = 2, FIRST = 3;
/** One sign for each part, the frequent ones short: printable ASCII without quote and backslash, then Latin letters. The reading side has the same list. */
const SIGNS = Array.from({ length: 600 }, (_, i) => String.fromCharCode(i < 95 ? 0x20 + i : 0xa1 + i)).filter((c) => !/["\\]/.test(c));
export const step = (n) => Math.min(31, Math.round(2 * Math.log2(n)));

/** The table of the app (form: app/src/modules/base/spell/model.ts). `least[k]`: how often a sequence of k + 1 parts must stand in the sources to be kept. */
export function learn(list, { depth = 5, least = [1, 2, 2, 2, 2] } = {}) {
  const words = pairs(list), align = aligner(words);
  const good = words.flatMap(([w, t]) => { const a = align(w, t); return a && a.score > FAULT ? [[w, t, a.parts]] : []; });
  const seen = new Map();
  for (const [w, , parts] of good) [...w].forEach((l, i) => seen.set(l + parts[i], (seen.get(l + parts[i]) ?? 0) + 1));
  const tokens = [...seen].filter(([, n]) => n > 2).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).map(([t]) => t), number = new Map(tokens.map((t, i) => [t, i + FIRST]));
  const root = { n: 0, next: new Map() };
  for (const [w, , parts] of good) {
    const s = [START, ...[...w].map((l, i) => number.get(l + parts[i]) ?? 0), END];
    for (let i = 0; i < s.length; i++) for (let at = root, k = 0; k < depth && i + k < s.length && s[i + k]; k++) {
      const c = s[i + k];
      if (!at.next.has(c)) at.next.set(c, { n: 0, next: new Map() });
      at = at.next.get(c); at.n++;
    }
  }
  let trie = '', counts = '';
  const pack = (node, k) => {
    for (const [c, x] of [...node.next].filter(([, y]) => y.n >= least[k]).sort((a, b) => a[0] - b[0])) {
      const inner = [...x.next.values()].some((y) => y.n >= least[k + 1]);
      trie += SIGNS[c]; counts += String.fromCharCode((inner ? 0x30 : 0x50) + step(x.n));
      if (inner) { pack(x, k + 1); counts += '!'; }
    }
  };
  pack(root, 0);
  return { table: { tokens: tokens.join(' '), trie, counts, words: '', pairs: '', stacks: '' }, good, dropped: words.length - good.length, pairs: words.length };
}
/** Words that at least three sourced names write in one same way (three of four times or more). */
export function habits(good) {
  const by = new Map();
  for (const [w, t] of good) { const m = by.get(w) ?? by.set(w, new Map()).get(w); m.set(t, (m.get(t) ?? 0) + 1); }
  return [...by].flatMap(([w, m]) => { const all = [...m.values()].reduce((a, b) => a + b), [t, n] = [...m].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1))[0]; return n >= 3 && n / all >= 0.75 ? [[w, t]] : []; });
}

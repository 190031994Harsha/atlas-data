// Offline: the app itself, and the parts of the map and of the data that were looked at last (keep.js: at most 60 MB). Never live feeds, nothing of other
// servers. The build fills in version, list of files and keep.js.
const CACHE = 'atlas-' + "ldqzko";
const FILES = ["./","./assets/check-BuFwEkli.js","./assets/index-C0YJvS06.js","./assets/Area-Bazu4JoZ.js","./assets/CameraPanel-Dj65mBbB.js","./assets/Card-D5qYcF2C.js","./assets/Card-Dlt-bf2d.js","./assets/CardStory-saV3HYuu.js","./assets/Copy-Di5LlMqX.js","./assets/Demo-DS0gEeAJ.js","./assets/Examples-DObCmBBi.js","./assets/Farthest-ClLl-pXV.js","./assets/Legend-_QzXPTIx.js","./assets/Mic-BxyYyVBE.js","./assets/Minutes-DnC9Rz5Q.js","./assets/Money-DcT5fTsL.js","./assets/NowLine-AAR7ck5N.js","./assets/Panel-BilDx40M.js","./assets/Panel-BzRmfbir.js","./assets/Panel-CBrmzuCa.js","./assets/Panel-DX6hHsQr.js","./assets/Panel-HcPWa-2g.js","./assets/Panel-WSPVOyV0.js","./assets/PhotoCard-DWSd4q4m.js","./assets/School-C0SBlPLd.js","./assets/Start-BQo9MkzX.js","./assets/StateStory-HH445D7A.js","./assets/Story-ByPLyJA-.js","./assets/Talk-CEGG6jO1.js","./assets/Use-BoONot5o.js","./assets/View-B-i85K4C.js","./assets/Wrong-BXZAprJT.js","./assets/_virtual_sources-Bg02RIsl.js","./assets/act-DRX3e2CD.js","./assets/address-GIOSxF9O.js","./assets/answer-Bb66mjCI.js","./assets/base-CbFbHx4A.js","./assets/bits-DBTcbDWv.js","./assets/bits-DrkmBsyF.js","./assets/calc-CcXg3RqA.js","./assets/capital-BqTbZCgv.js","./assets/card-BDZ8ZvQ0.js","./assets/card-BOHJ-a64.js","./assets/card-CU5eD5dX.js","./assets/card-O0uhBHNY.js","./assets/card-uP-Lapgd.js","./assets/changed-dgECZ0_r.js","./assets/check-DlGYyGnv.js","./assets/curtain-BunpgMa4.js","./assets/data-Ckk54rbF.js","./assets/decode-J1NeMF9D.js","./assets/details-CEFU1Of3.js","./assets/embed-CJK3lizQ.js","./assets/engine-C-S4pgKe.js","./assets/feeds-DHGGEtDX.js","./assets/files-WRlftgcO.js","./assets/film-DkuVDny6.js","./assets/finder-D5JNEhan.js","./assets/first-list-DyWSttKu.js","./assets/fold-BNBBgLlc.js","./assets/follow-eCIuGocW.js","./assets/frame-DybLdkpO.js","./assets/gl-Blnsjzbc.js","./assets/glb-CUQn2Ylu.js","./assets/greeting-CuZOGNEa.js","./assets/india-E7TtOI3F.js","./assets/invest-DGfr-Igi.js","./assets/landmarks-DDKHG2Up.js","./assets/late-C_m5Om-7.js","./assets/layer-DUCU3XQJ.js","./assets/layer-ojEgX5tv.js","./assets/list-CH71kxxf.js","./assets/mesh-3vtF7Xd7.js","./assets/model-DgRbCqd3.js","./assets/module-0Z9b835-.js","./assets/module-B29Me4hd.js","./assets/module-B9Kc_FQI.js","./assets/module-BH7YMWVR.js","./assets/module-BUn2dwz5.js","./assets/module-BV_2VeqJ.js","./assets/module-BpzPZUrI.js","./assets/module-ByS78H_k.js","./assets/module-BytrKfXF.js","./assets/module-C03XdR1X.js","./assets/module-CHu-U92a.js","./assets/module-CZvLRKXk.js","./assets/module-Ci4NTgsH.js","./assets/module-Cim4fBEM.js","./assets/module-Csgp751z.js","./assets/module-D-jJ4SYO.js","./assets/module-DSbvEnTI.js","./assets/module-DXKbf9O5.js","./assets/module-DwHB4gSK.js","./assets/module-Mg4z8W8y.js","./assets/module-O-HPYJv4.js","./assets/module-cN7q0BJO.js","./assets/module-nhi-YNiE.js","./assets/module-sV4nmmXe.js","./assets/moneyWords-DlHVqB3r.js","./assets/names-DZFksKnq.js","./assets/open-DtbldZiC.js","./assets/page-ed4_rb8Q.js","./assets/paint-CXyzbxCP.js","./assets/panel-BumnCbBM.js","./assets/parse-C1w4EQuK.js","./assets/parts-LvhHsjj8.js","./assets/pick-DiPgKtpm.js","./assets/pictures-DpChkI2j.js","./assets/pins-BfO_uyOQ.js","./assets/places-B3QoL64W.js","./assets/press-DgVXyA5P.js","./assets/print-CjPSKrMu.js","./assets/profile-CNy31AXe.js","./assets/projects-D0XOCjmC.js","./assets/quality-ClqHZcWL.js","./assets/read-C08F3rXu.js","./assets/rolldown-runtime-BLXQ4ufn.js","./assets/ruler-CFTtuF7q.js","./assets/sights-BGHhoCeP.js","./assets/sights-CvV3Ijk1.js","./assets/size-DFDTdORr.js","./assets/skyline-DJlyVotx.js","./assets/speak-CoYwPiL5.js","./assets/star-CtBwx6dE.js","./assets/start-BpUvxrk6.js","./assets/start-CBP85qfV.js","./assets/start-DF8gt5HA.js","./assets/start-T8lrsejq.js","./assets/start-m2NYBscD.js","./assets/start-vs3NDuA_.js","./assets/state-CboexFTe.js","./assets/store-C2lpRBkT.js","./assets/store-YxFWeeAx.js","./assets/store-rB41XX4e.js","./assets/story-BjzcLWqr.js","./assets/story-D01gIw2h.js","./assets/storyWords-CTI2Kh4q.js","./assets/tabs-BtrpVExi.js","./assets/takes-BApDEQRx.js","./assets/today-BMMBl_CW.js","./assets/tomtom-BOXtk-7G.js","./assets/tourVoice-B4O1OlXU.js","./assets/traffic-B8yJCbfl.js","./assets/units-DLPecrOB.js","./assets/useStory-Do06rBmk.js","./assets/words-BHvytrrs.js","./assets/words-BppxzQHP.js","./assets/words-D7zPXj6S.js","./assets/words-DG8bSuyV.js","./assets/words-DNzE1TZx.js","./assets/words-LPEF6uWE.js","./assets/words-TPgYriGm.js","./assets/words-TqzoKkTG.js","./assets/words-u4SWJAyb.js","./assets/words-v-QaMNA4.js","./assets/world-DRshkGWh.js","./assets/Area-CJhjtERu.css","./assets/Minutes-CIw0-k0E.css","./assets/Panel-B1bQsdwl.css","./assets/Panel-DPeIrZCP.css","./assets/School-Bf9GjxUC.css","./assets/act-DNhSZ0jJ.css","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/bits-BckLeOMz.css","./assets/card-CNu-4YyW.css","./assets/check-DE1aLBU4.css","./assets/curtain-cis7BAzx.css","./assets/finder-DYUd_1hX.css","./assets/frame-BTK_kW4E.css","./assets/gaps-08pqQXFj.css","./assets/groundWorker-DT4XraXL.js","./assets/index-Bp8PX4d-.css","./assets/module-CFz_b7Ih.css","./assets/module-COWZU_bm.css","./assets/module-CxWlcpLw.css","./assets/module-D8twmTlC.css","./assets/module-DYYe86LV.css","./assets/module-DbRvvUC2.css","./assets/module-DxMPj-42.css","./assets/open-4PT4zi9r.css","./assets/open-DdniXayx.css","./assets/power-BFSFwJMu.js","./assets/print-DYO0sB79.css","./assets/start-BrDiW4_l.css","./assets/start-CjrvlDHK.css","./assets/start-Deko-grD.css","./assets/style-Cnjong0J.css","./assets/tourVoice-CA3D-NFi.css","./assets/useStory-DIZdQLRY.css","./assets/words-Dced-KFE.css","./assets/worker-DSxDkFAz.js","./assets/worker-DZNNn7pk.js","./assets/worker-h03NyJhM.js","./assets/worker-pNrkRbZK.js","./about.html","./check.html","./downloads.html","./index.html","./privacy.html","./sure.html","./icons/mark.svg","./manifest.webmanifest"];
const KEPT = 'kept-places-1'; // survives a new version of the app: the tile files change by themselves
// What the service worker keeps of the last visited places, and what it throws away. Plain functions without a browser, so that they can be tested
// (tests/keep.test.ts). The build puts this file into sw.js, without the word `export`.
//
// A cache does not take partial answers (206), and a tile file is always read in parts. Each part is therefore stored whole under a made-up
// address: the file, and which bytes. Parts of two versions of one file must never meet: the first bytes of a tile file (its head and first list of
// contents) are asked from the network at every visit; if they differ from the kept ones, everything kept of this file is thrown away.

/** At most this much, the longest unused first. A part larger than 4 MB is not kept at all. */
const LIMIT = 60e6;
const LARGEST = 4e6;

/** What the worker does with a request: 'tiles' (parts of a tile file), 'data' (small files with numbers and names) or null: not ours. Never live feeds. */
function kindOf(address, range) {
  const { pathname } = new URL(address);
  if (/\/live\//.test(pathname)) return null;
  if (/\/tiles\/[^/]+\.pmtiles(\/\d{6})?$/.test(pathname)) return partOf(range) ? 'tiles' : null;
  return !range && /\/data\/.+\.(json|geojson)$/.test(pathname) ? 'data' : null;
}

/** 'bytes=0-99' as [0, 99]; null for anything else, also for open ends. */
function partOf(range) {
  const m = /^bytes=(\d+)-(\d+)$/.exec(range ?? '');
  return m && Number(m[2]) >= Number(m[1]) ? [Number(m[1]), Number(m[2])] : null;
}

/** The file without the number of its piece. */
const fileOf = (address) => address.split(/[?#]/)[0].replace(/(\.pmtiles)\/\d{6}$/, '$1');
/** The first bytes of the whole file: here one sees whether it is a new version. */
const isHead = (address, range) => partOf(range)?.[0] === 0 && !/\.pmtiles\/(?!0{6}$)\d{6}$/.test(address.split(/[?#]/)[0]);
const keyOf = (address, range) => { const p = partOf(range); return address.split(/[?#]/)[0] + (p ? `?kept=${p[0]}-${p[1]}` : ''); };

/** The list of what is kept: `parts` by key with file, bytes and the time of the last use; `files` with the mark of the version. */
const emptyList = () => ({ parts: {}, files: {} });

/** Notes the version of a file. Returns the keys that belong to another one and must go. */
function seen(list, file, mark) {
  if (list.files[file] === mark) return [];
  list.files[file] = mark;
  const old = Object.keys(list.parts).filter((k) => list.parts[k].file === file);
  for (const k of old) delete list.parts[k];
  return old;
}

/** Notes a new part. Returns the keys that must go so that all stays below the limit; the new one is among them if it is too large itself. */
function added(list, key, file, bytes, now, limit = LIMIT) {
  if (bytes > LARGEST || bytes > limit) return [key];
  list.parts[key] = { file, bytes, used: now };
  let sum = Object.values(list.parts).reduce((n, p) => n + p.bytes, 0);
  const gone = [];
  for (const [k, p] of Object.entries(list.parts).sort((a, b) => a[1].used - b[1].used)) {
    if (sum <= limit) break;
    if (k === key) continue;
    gone.push(k); sum -= p.bytes; delete list.parts[k];
  }
  return gone;
}


self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => (k.startsWith('atlas-') && k !== CACHE) || (k.startsWith('kept-places-') && k !== KEPT)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== location.origin) return;
  const range = request.headers.get('range');
  if (request.mode === 'navigate') {
    // Newest page first; the kept one only without internet.
    event.respondWith(
      fetch(request).catch(async () => {
        const cache = await caches.open(CACHE);
        return (await cache.match(request, { ignoreSearch: true, ignoreVary: true })) ?? (await cache.match('./', { ignoreVary: true })) ?? Response.error();
      }),
    );
  } else if (/\/(assets|icons)\/[^/]+$/.test(url.pathname)) {
    event.respondWith(caches.match(request, { ignoreVary: true }).then((kept) => kept ?? fetch(request)));
  } else {
    const kind = kindOf(request.url, range);
    if (kind) event.respondWith(answer(event, kind, range));
  }
});

// The list of what is kept lies in the same cache; a worker may be stopped at any time and reads it again.
const LIST = new URL('./kept-list', location.href).href;
let list = null;
const readList = () => {
  if (!list) {
    list = caches.open(KEPT).then((c) => c.match(LIST)).then((r) => (r ? r.json() : emptyList())).catch(emptyList);
    // A worker that was stopped before the list was written leaves parts that nobody counts: away with them.
    list.then(async (now) => { const c = await caches.open(KEPT); for (const { url } of await c.keys()) if (url !== LIST && !Object.keys(now.parts).some((k) => new URL(k, location.href).href === url)) await c.delete(url); }).catch(() => undefined);
  }
  return list;
};
let writing = null;
const writeList = () => (writing ??= new Promise((r) => setTimeout(r, 1500)).then(async () => {
  writing = null;
  await (await caches.open(KEPT)).put(LIST, new Response(JSON.stringify(await readList())));
}).catch(() => undefined));

const markOf = async (body, total) => {
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', body));
  return `${total} ${Array.from(hash.slice(0, 10), (b) => b.toString(16).padStart(2, '0')).join('')}`;
};

async function fromKept(key) {
  const kept = await (await caches.open(KEPT)).match(key).catch(() => undefined);
  if (!kept) return null;
  const now = await readList();
  if (!now.parts[key]) return null; // not in the list: of an unknown version
  now.parts[key].used = Date.now();
  const status = Number(kept.headers.get('x-status') ?? 200);
  return new Response(kept.body, { status, headers: kept.headers });
}

async function keep(key, file, response, head, mine) {
  const body = await response.arrayBuffer();
  const now = await readList(), cache = await caches.open(KEPT);
  let gone = [];
  if (head) gone = seen(now, file, await markOf(body, response.headers.get('content-range')?.split('/')[1] ?? ''));
  else if (mine !== undefined && now.files[file] !== mine) return; // a new version came while this part was on its way
  gone.push(...added(now, key, file, body.byteLength, Date.now()));
  await Promise.all(gone.map((k) => cache.delete(k)));
  if (now.parts[key]) {
    const headers = new Headers(response.headers);
    headers.set('x-status', String(response.status));
    headers.delete('content-encoding'); // the bytes are unpacked already
    headers.set('content-length', String(body.byteLength));
    await cache.put(key, new Response(body, { headers })).catch(() => { delete now.parts[key]; }); // the device is full
  }
}

// The head of a file may still be on its way into the list when the page already asks for the next part: that part waits until the version is known.
const heads = new Map();

/** Parts of tiles from what is kept, all else from the network first; what is kept helps when the network does not answer. */
async function answer(event, kind, range) {
  const { request } = event, key = keyOf(request.url, range), file = fileOf(request.url), head = kind === 'data' || isHead(request.url, range);
  if (!head) await heads.get(file);
  const mine = head ? undefined : (await readList()).files[file];
  if (!head && mine && request.cache !== 'reload') {
    const kept = await fromKept(key);
    if (kept) { event.waitUntil(writeList()); return kept; }
  }
  try {
    const response = await fetch(request);
    // A host that sends the whole file instead of the part: nothing to keep under the name of the part.
    if (kind === 'data' ? response.status === 200 : response.status === 206 && (head || mine)) {
      const job = keep(key, file, response.clone(), head, mine).catch(() => undefined);
      if (head) heads.set(file, job);
      event.waitUntil(job.then(writeList));
    }
    return response;
  } catch (error) {
    if (request.signal?.aborted) throw error;
    const kept = head ? await fromKept(key) : null;
    if (kept) return kept;
    throw error;
  }
}

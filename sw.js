// Offline: the app itself, and the parts of the map and of the data that were looked at last (keep.js: at most 60 MB). Never live feeds, nothing of other
// servers. The build fills in version, list of files and keep.js.
const CACHE = 'atlas-' + "qikds9";
const FILES = ["./","./assets/check-CeXoMF7C.js","./assets/index-C-QzGx8i.js","./assets/report-DJv15sF1.js","./assets/Area-D_KhySeT.js","./assets/CameraPanel-CQidD-97.js","./assets/Card-BtUsyyUR.js","./assets/Card-CR0gWQWt.js","./assets/Card-pYFHxgJ-.js","./assets/CardStory-r1kN2yuq.js","./assets/Cards-DyQlZ1p9.js","./assets/Copy-DfTJZd6o.js","./assets/Demo-DA5nqtlm.js","./assets/District-CTZpm1ra.js","./assets/DriveStrip-CgKDu43m.js","./assets/Evening-BINknzBR.js","./assets/Examples-CtCXf9UE.js","./assets/Farthest-CZ0MFb-b.js","./assets/Flow-BBRqv4nK.js","./assets/Go-CePXNlao.js","./assets/Legend-Gz7dpzJV.js","./assets/Legend-_BG6Jnnq.js","./assets/Mic-BNpTgU0D.js","./assets/Minutes-DxijEm_R.js","./assets/Money-BcIKiQTC.js","./assets/NowLine-DI7iMIHM.js","./assets/Offline-C-Ef9UQp.js","./assets/OrderList-ClQU-ngs.js","./assets/Own-2waDRSr-.js","./assets/Panel-1UmJCEMa.js","./assets/Panel-87S32bUN.js","./assets/Panel-Bb5Mb4T9.js","./assets/Panel-CRR7_pD0.js","./assets/Panel-CiSK3GW6.js","./assets/Panel-Dx2oEJoC.js","./assets/Panel-i2-BzdCd.js","./assets/PhotoCard-C9GLWEzy.js","./assets/Pin-fCt_crHp.js","./assets/Planner-B1m3yPDn.js","./assets/PointCard-D4788Chx.js","./assets/Profile-s5D8rOQd.js","./assets/Record-COQZv5je.js","./assets/Result-CZRkQA7_.js","./assets/Resume-BjlcRF2J.js","./assets/SightCard-Ch_4FlNc.js","./assets/Start-D5EB-emt.js","./assets/StateMap-A1H2tB8f.js","./assets/StateStory-Bm55EI6D.js","./assets/Stops-DBKQtmWv.js","./assets/StormView-ChL4Dsi7.js","./assets/Story-gsda4FyO.js","./assets/SunMoon-CJHyV4Or.js","./assets/Talk-BS-dC-XY.js","./assets/Tides-NKKO3gwc.js","./assets/TourEnd-BCig42w_.js","./assets/Towns-Ch9Pu78d.js","./assets/Trend-DwP9N7Fx.js","./assets/Trips-CiZbKnUn.js","./assets/Use-tTdq0a3Y.js","./assets/View-BYa5pqSH.js","./assets/WindLegend-qZ4fQBzB.js","./assets/Wrong-dHx5HvoG.js","./assets/_virtual_sources-BVyKUiXc.js","./assets/_virtual_sources-te-DGB2wHhM.js","./assets/act-Cf_zjIGd.js","./assets/address-QdRc9yKt.js","./assets/advice-D322cUrW.js","./assets/aim-VnM-NiYM.js","./assets/aim-vwAcBXpD.js","./assets/answer-ydidkg1f.js","./assets/arrive-Im8_HWAx.js","./assets/base-vTrL3nDU.js","./assets/bits-BicuA-3P.js","./assets/bits-CSwaQS1m.js","./assets/calc-D5Y4wKuG.js","./assets/capital-eCHLhxZT.js","./assets/card-B-nT_s8D.js","./assets/card-Bj1DR4Ar.js","./assets/card-CzJ66ewv.js","./assets/card-DLZKrcOQ.js","./assets/card-DO3SsO9B.js","./assets/changed-CI-rNfRm.js","./assets/check-TeokcQzB.js","./assets/choose-BXyxNfH_.js","./assets/columns-DdymP-3a.js","./assets/curtain-B1yLO2s_.js","./assets/data-CMP8ifRJ.js","./assets/data-DLmMzjTG.js","./assets/days-Bij0XJ2r.js","./assets/decode-BBQAy0_k.js","./assets/details-lAGX6fI9.js","./assets/district-Crgv5NVM.js","./assets/embed--s2Lqr0U.js","./assets/engine-Bnlw6Tga.js","./assets/extra-Bq5nx1rp.js","./assets/feeds-BTTN_SsO.js","./assets/files-BhM7h8I_.js","./assets/film-CGkdeQ__.js","./assets/finder-D9YLXyuM.js","./assets/fold-BNBBgLlc.js","./assets/follow-Cn61qW_C.js","./assets/frame-QaR6l_jE.js","./assets/gaps-DD6h6Snt.js","./assets/gl-Blnsjzbc.js","./assets/glass-B6ocvBfa.js","./assets/glb-BjWW68NE.js","./assets/greeting-CGiRVovR.js","./assets/hands-Cyi7F97b.js","./assets/hospital-CJBxIuMz.js","./assets/icon-DSYw_bBi.js","./assets/icons-DDRqOy3G.js","./assets/india-BdO70Z7B.js","./assets/indiaLegend-um6EmlCx.js","./assets/invest-BEgq57GW.js","./assets/jsx-runtime-CI-1oTGG.js","./assets/keep-BPorUQZ9.js","./assets/kinds-Cp7v9OIu.js","./assets/lamps-BccpQ5RK.js","./assets/landmarks-921w85_i.js","./assets/late-BPM3PfKA.js","./assets/layer-5pk84F2z.js","./assets/layer-BBQr6V5y.js","./assets/layers-HwlpKf_N.js","./assets/lines-DuMcnArY.js","./assets/list-BNwMFaLd.js","./assets/mesh-3vtF7Xd7.js","./assets/method-DiZC-fP5.js","./assets/model-Clr24Quv.js","./assets/model-DhESrbWM.js","./assets/module-4zlNciu6.js","./assets/module-8w-XudUN.js","./assets/module-BLMPHaoD.js","./assets/module-Bd1r2r9A.js","./assets/module-BlSOkQxn.js","./assets/module-BzAAGexg.js","./assets/module-C6Bfc5Tz.js","./assets/module-C9u99UeN.js","./assets/module-CA8xh9f9.js","./assets/module-CJB4Awm4.js","./assets/module-CRR2NebB.js","./assets/module-CVPv-aBD.js","./assets/module-CjTM-Opj.js","./assets/module-ClOP2bjC.js","./assets/module-CyoCDdR2.js","./assets/module-D2gGWxb1.js","./assets/module-D74KT-00.js","./assets/module-DFnC6X1M.js","./assets/module-DTr-FRKM.js","./assets/module-DrbZ8khu.js","./assets/module-DvJWqefs.js","./assets/module-QkEuaEhJ.js","./assets/module-Um8sqzwO.js","./assets/module-Vkd8bR8T.js","./assets/module-lDGPX_or.js","./assets/money-CcJmd8zg.js","./assets/moneyWords-DxQt2QKM.js","./assets/mvt-DeJDWSwi.js","./assets/names-BIN4fk2B.js","./assets/names-CIeKLZs7.js","./assets/names-CgcrlQqQ.js","./assets/names-DG5dEnJj.js","./assets/offline-CYaVPdkT.js","./assets/one-Q1F_Z2DZ.js","./assets/open-BN31z3_f.js","./assets/open-Bc6fLyp1.js","./assets/open-CCH9OCM7.js","./assets/open-e99yBsPu.js","./assets/own-B8Sgfnu2.js","./assets/own-CpsV5GXO.js","./assets/page-D5ctEMFU.js","./assets/paint-CXyzbxCP.js","./assets/panel-DLUIw_1a.js","./assets/parse-BMoCbl_z.js","./assets/parts-CFuwIVpB.js","./assets/pbf-D5VweSkG.js","./assets/pick-C3JPabuZ.js","./assets/pictures-DpChkI2j.js","./assets/pins-D13oaAtk.js","./assets/pins-DK7xTh4l.js","./assets/place-Bc5rYQaz.js","./assets/place-D8898WJ4.js","./assets/places-CKQ4wd4Y.js","./assets/places-oKilrcFT.js","./assets/plan-CASwmAg9.js","./assets/plans-DzZPSiXb.js","./assets/points-Dw0glJm6.js","./assets/press-DY0P16O5.js","./assets/print-_4DNLqSV.js","./assets/profile-CNy31AXe.js","./assets/projects-ufug4nN-.js","./assets/quality-C6EjHYHm.js","./assets/read-0e6axfke.js","./assets/read-CS4Sphk0.js","./assets/record-B6SahSeS.js","./assets/record-UGNZ6x00.js","./assets/resume-D8NHqdDm.js","./assets/ride-C3-L_yCa.js","./assets/rock-BlhZRmqe.js","./assets/rolldown-runtime-BLXQ4ufn.js","./assets/ruler-Yb1VrNJM.js","./assets/rules-CKJQ2ypL.js","./assets/sights-BAZr_qc6.js","./assets/sights-tW7RcymC.js","./assets/size-Bmofnjr5.js","./assets/skyline-QoSmqSi2.js","./assets/sources-Ck-ZSqde.js","./assets/speak-E45mIAKX.js","./assets/spell-CDA0MbT6.js","./assets/star-CHixTcYP.js","./assets/start-BAXtOmyc.js","./assets/start-Bz5sdYvK.js","./assets/start-CFoPnK7e.js","./assets/start-Ciu9mTOB.js","./assets/start-D4h6XQtH.js","./assets/start-DFWULA_x.js","./assets/start-ISvkk5lF.js","./assets/start-jAB-CvgP.js","./assets/start-kLpsBCAT.js","./assets/state-Jy2c6pJj.js","./assets/steps-B2aDK35d.js","./assets/store-BY6i81Hb.js","./assets/store-D-J-Q846.js","./assets/store-Dad0y_T6.js","./assets/store-DkT1vuMx.js","./assets/story-DNLKaHqh.js","./assets/story-DTWHZPMI.js","./assets/storyWords-CEjR68Dm.js","./assets/style-DaSi9ctf.js","./assets/sunlight-DaK3kwTF.js","./assets/tabs-BtrpVExi.js","./assets/takes-BApDEQRx.js","./assets/time-F2Jt6Pso.js","./assets/today-eETVywJr.js","./assets/tomtom-D7PvCKJk.js","./assets/tourVoice-Dhz8SlyI.js","./assets/traffic-YQj8YVVU.js","./assets/units-DZSKUVTL.js","./assets/useStory-kBWQoKJH.js","./assets/voice-BvOA2nQA.js","./assets/water-DcgV7-m_.js","./assets/when-BOebkDEz.js","./assets/wide-DONtlpPj.js","./assets/wind-C7SOy48_.js","./assets/words-B2_0Ro9b.js","./assets/words-B4BtglVv.js","./assets/words-BUGKXWko.js","./assets/words-BylzNZZX.js","./assets/words-CRbDfsgz.js","./assets/words-Cdw2OvnW.js","./assets/words-D2cDu9Ye.js","./assets/words-DVv0ld5O.js","./assets/words-M6akXphk.js","./assets/words-ig7dr88a.js","./assets/words-trip-CBN42YMj.js","./assets/Area-CJhjtERu.css","./assets/Flow-Bb9vOwIS.css","./assets/Minutes-CIw0-k0E.css","./assets/NowLine-CLj2jx-G.css","./assets/Offline-DYlBAMcD.css","./assets/Panel-Dm0UIdSA.css","./assets/Stops-c0AZrhda.css","./assets/StormView-oGEH4zza.css","./assets/act-DsDE-e1K.css","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/card-C4B_DG8P.css","./assets/check-DE1aLBU4.css","./assets/cities-2DmVHliq.css","./assets/curtain-cis7BAzx.css","./assets/door-lsakBcrX.css","./assets/finder-Cd7G4X-V.css","./assets/frame-Cslhr0ry.css","./assets/gaps-DHH_X28T.css","./assets/groundWorker-M-_3KoC-.js","./assets/hands-Cb8GbeyY.css","./assets/index-Bp8PX4d-.css","./assets/module-Bp-quqI-.css","./assets/module-Bxq9rmww.css","./assets/module-CDIl1--C.css","./assets/module-CH5DAdVh.css","./assets/module-Cfmg-bkU.css","./assets/module-D8twmTlC.css","./assets/module-DbRvvUC2.css","./assets/open-4PT4zi9r.css","./assets/open-B-8IWHEM.css","./assets/open-Bnv3T-Wh.css","./assets/open-D5vDjBau.css","./assets/play-DHHBt7oc.css","./assets/power-BFSFwJMu.js","./assets/print-CJ26rmtY.css","./assets/record-B5tXOptr.css","./assets/report-lzr6zF1s.css","./assets/rockWorker-6Z3EkobK.js","./assets/start-B-Hcwpu2.css","./assets/start-BrDiW4_l.css","./assets/style-BCF6ql78.css","./assets/style-Dm0eRTlI.css","./assets/style-Y2z1LAnx.css","./assets/styles-CnApqUVg.css","./assets/tourVoice-CA3D-NFi.css","./assets/travel-vcMpyiL2.css","./assets/useStory-BEbDyfRf.css","./assets/worker-Cxs-O_s5.js","./assets/worker-Djrjaq4-.js","./assets/worker-DxW_9mfs.js","./assets/worker-pNrkRbZK.js","./about.html","./check.html","./downloads.html","./index.html","./privacy.html","./report.html","./sure.html","./icons/mark.svg","./manifest.webmanifest"];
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

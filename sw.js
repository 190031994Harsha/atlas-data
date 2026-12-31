// Offline: the app itself, and the parts of the map and of the data that were looked at last (keep.js: at most 60 MB). Never live feeds, nothing of other
// servers. The build fills in version, list of files and keep.js.
const CACHE = 'atlas-' + "1timig7";
const FILES = ["./","./assets/check-CXK8nBnj.js","./assets/index-CiDFnaBf.js","./assets/report-KTzZ-M1Z.js","./assets/Area-DyMVnLGD.js","./assets/CameraPanel-CXD15cuL.js","./assets/Card-B9HG1GbE.js","./assets/Card-BYwn7rnO.js","./assets/Card-CqcGFsgt.js","./assets/CardStory-bSy7l0OI.js","./assets/Cards-B3XKSloa.js","./assets/Copy-n0bmekbM.js","./assets/Demo-VDJfnV5F.js","./assets/District-Q1JzrKWx.js","./assets/DriveStrip-eisGD4D4.js","./assets/Evening-B6lsxSKv.js","./assets/Examples-yUtMbkp2.js","./assets/Farthest-DRPJ203H.js","./assets/Flow-DyQd-4qm.js","./assets/Go-DASeEfG4.js","./assets/Legend-CBXJNna4.js","./assets/Mic-CeUcxb6m.js","./assets/Minutes-6H7M3THi.js","./assets/Money-bk3zKDLM.js","./assets/NowLine-BtwEeOWB.js","./assets/Offline-Be9hMKw1.js","./assets/OrderList-DXKeaEVV.js","./assets/Own-9HUtJJEr.js","./assets/Panel-BVOVwHN_.js","./assets/Panel-CAFwcGWR.js","./assets/Panel-CQlCXESU.js","./assets/Panel-D-sSbXQV.js","./assets/Panel-DV1OVCMa.js","./assets/Panel-LAOb0wuc.js","./assets/Panel-fucZngFU.js","./assets/PhotoCard-B8o_MA8D.js","./assets/Pin-BEATaWJP.js","./assets/Planner-CanKiacM.js","./assets/PointCard-Da1ZBToS.js","./assets/Profile-D8EBCkAk.js","./assets/Record-C5C-qu1P.js","./assets/Result-CQXrQGUz.js","./assets/Resume-COyKHF9s.js","./assets/SightCard-B4i28utm.js","./assets/Start-BtC3Lpkm.js","./assets/StateMap-CrmkbsSi.js","./assets/StateStory-COsoRvqv.js","./assets/Stops-EvHzoKeH.js","./assets/StormView-BFP21bhs.js","./assets/Story-mdPC2Hdo.js","./assets/SunMoon-CZ3sy73n.js","./assets/Talk-BRPXcuiP.js","./assets/Tides-Vzp1Fvrq.js","./assets/TourEnd-CPWRE0n6.js","./assets/Towns-CQ1gJJVV.js","./assets/Trend-DVFOwQXy.js","./assets/Trips-BCmEuooL.js","./assets/Use-Bxs340PT.js","./assets/View-BU6W87vC.js","./assets/WindLegend-BVGQVXac.js","./assets/Wrong-DEje3Fpp.js","./assets/_virtual_sources-CL946Tnd.js","./assets/_virtual_sources-te-Cn5WRJ42.js","./assets/act-BajKMMof.js","./assets/address-QdRc9yKt.js","./assets/advice-D322cUrW.js","./assets/aim-03231MGI.js","./assets/aim-QbPhLDjg.js","./assets/answer-fWtvmFDf.js","./assets/arrive-DWe3X0zS.js","./assets/base-CbFbHx4A.js","./assets/bits-2cSq8w2n.js","./assets/bits-D4BvM0pK.js","./assets/calc-D5Y4wKuG.js","./assets/capital-CmC-Nz08.js","./assets/card-B-nT_s8D.js","./assets/card-B-p-rNsK.js","./assets/card-BIBZhNrr.js","./assets/card-D-vvxNfU.js","./assets/card-V5rLdOAm.js","./assets/changed-Ba_Exazu.js","./assets/check-TN0Uv6hg.js","./assets/choose-CBloCVVM.js","./assets/columns-C_lWTxbW.js","./assets/curtain-B1yLO2s_.js","./assets/data-CLEkxQDD.js","./assets/days-Bij0XJ2r.js","./assets/decode-BBQAy0_k.js","./assets/details-wJWn0uGS.js","./assets/district-B270ByxM.js","./assets/embed-Dv2uurhQ.js","./assets/engine-CD1wql1W.js","./assets/extra-Bq5nx1rp.js","./assets/feeds-DWsRL3j7.js","./assets/files-DLIAmm9h.js","./assets/film-Bd2-LEIG.js","./assets/finder-Oi_OCBhe.js","./assets/fold-BNBBgLlc.js","./assets/follow-Cn61qW_C.js","./assets/frame-Cdgsh4Gy.js","./assets/gaps-C8zNY5a0.js","./assets/gl-Bdac5zhg.js","./assets/glass-DCzs9KLm.js","./assets/glb-BjWW68NE.js","./assets/greeting-DXO8Mazc.js","./assets/hands-BDX0OfKY.js","./assets/heads-B_THr5ne.js","./assets/hospital-BPelrUvF.js","./assets/icon-DSYw_bBi.js","./assets/icons-CnjmIszC.js","./assets/india-BzkRYEs1.js","./assets/invest-LBcUHyyk.js","./assets/jsx-runtime-DXDBslp2.js","./assets/keep-BPorUQZ9.js","./assets/kinds-Cp7v9OIu.js","./assets/lamps-Cm0-Sqz7.js","./assets/landmarks-BHbId6Rd.js","./assets/late-BPM3PfKA.js","./assets/layer-BSid1vnn.js","./assets/layer-DZMn01us.js","./assets/layers-DQ8-QdwV.js","./assets/lines-vZk0oNzz.js","./assets/list-dISb3z4N.js","./assets/mesh-3vtF7Xd7.js","./assets/method-Dc6KG6fh.js","./assets/model-Bc2XvJ2I.js","./assets/model-CocxrIwW.js","./assets/module-9vMDuHF3.js","./assets/module-B3cxaXXG.js","./assets/module-B4DI7HGj.js","./assets/module-B6ICGpkp.js","./assets/module-B9mglArm.js","./assets/module-BAxAzGhx.js","./assets/module-BDrbbDOF.js","./assets/module-BEZw7H85.js","./assets/module-BFQmh9oH.js","./assets/module-BMtySpDz.js","./assets/module-Baj3H2Ty.js","./assets/module-BpRXtyMO.js","./assets/module-C0fyjyop.js","./assets/module-CF73jIcF.js","./assets/module-CZeuLvrU.js","./assets/module-CyKXVetJ.js","./assets/module-DMh91eQj.js","./assets/module-DNpzwuV4.js","./assets/module-Dbsc16j2.js","./assets/module-Dc6ZlHG2.js","./assets/module-Ijly0xOQ.js","./assets/module-VLfPY1jZ.js","./assets/module-ZhyjeAjP.js","./assets/module-uvDbBzhU.js","./assets/module-zFMO3igV.js","./assets/money-CcJmd8zg.js","./assets/moneyWords-DdToKbGP.js","./assets/mvt-DeJDWSwi.js","./assets/names-CbNCbd1n.js","./assets/names-CgcrlQqQ.js","./assets/names-DI6LQc9y.js","./assets/names-DOXe_qYk.js","./assets/offline-BoxV4ffS.js","./assets/one-YEHxzhgm.js","./assets/open-BmlxzkUC.js","./assets/open-CQsnkRM3.js","./assets/open-ClB1gvHK.js","./assets/open-DNLP-zUU.js","./assets/own-DrIf2yD5.js","./assets/own-jg97u5F0.js","./assets/page-CoqevB-T.js","./assets/paint-CXyzbxCP.js","./assets/panel-fYPCxtD2.js","./assets/parse-BMoCbl_z.js","./assets/parts--a8DOZJl.js","./assets/pbf-D5VweSkG.js","./assets/pick-C3JPabuZ.js","./assets/pictures-DpChkI2j.js","./assets/pins-B-baPHCz.js","./assets/pins-X-yzaDzQ.js","./assets/place-CXKf-MKO.js","./assets/place-DCOQr-ML.js","./assets/places-CKQ4wd4Y.js","./assets/places-DSe_Z77U.js","./assets/plan-B_DGgzXP.js","./assets/plans-IQVEOLrw.js","./assets/points-CLNXyuui.js","./assets/press-DPcX7lZT.js","./assets/print-QwOrH-gN.js","./assets/profile-CNy31AXe.js","./assets/projects-BTKc8VTV.js","./assets/quality-VrL1kHgT.js","./assets/read-0e6axfke.js","./assets/read-Co8vCZvN.js","./assets/record-B6SahSeS.js","./assets/record-UGNZ6x00.js","./assets/resume-TN7NBLkE.js","./assets/ride-DSHy1ySZ.js","./assets/rock-CsIdai5N.js","./assets/rolldown-runtime-BLXQ4ufn.js","./assets/ruler-BoGds1ie.js","./assets/rules-CKJQ2ypL.js","./assets/sights-BnQA2Bwu.js","./assets/sights-tW7RcymC.js","./assets/size-Bmofnjr5.js","./assets/skyline-QoSmqSi2.js","./assets/sources-DYsTNuBW.js","./assets/speak-E45mIAKX.js","./assets/spell-CDA0MbT6.js","./assets/star-Cwnwvpqi.js","./assets/start-0UBBXAGP.js","./assets/start-BFBbHhX9.js","./assets/start-BFuhlZML.js","./assets/start-BPsZfMj8.js","./assets/start-BSQrj03e.js","./assets/start-Bdg61t1C.js","./assets/start-BfYjtNpl.js","./assets/start-Cu2oXRib.js","./assets/start-DbN0-flK.js","./assets/state-DIB05aF4.js","./assets/steps-Br421jxb.js","./assets/store-C8roFbcz.js","./assets/store-Chm7_0S4.js","./assets/store-CtZI0kEd.js","./assets/store-jhW0t2kv.js","./assets/store-wSEgYtUZ.js","./assets/story-DNLKaHqh.js","./assets/story-DOVtWGEB.js","./assets/storyWords-CEjR68Dm.js","./assets/style-CYEtX34w.js","./assets/sunlight-DaK3kwTF.js","./assets/tabs-BtrpVExi.js","./assets/takes-BApDEQRx.js","./assets/time-CLJRPnOy.js","./assets/today-CzqbRMBy.js","./assets/tomtom-D7PvCKJk.js","./assets/tourVoice-CsP64ji2.js","./assets/traffic-C_5EzQf1.js","./assets/units-DyTJQD_K.js","./assets/useStory-B344nF84.js","./assets/voice-BvOA2nQA.js","./assets/water-C0eNqEK0.js","./assets/when-BOebkDEz.js","./assets/wide-GTP1Qfot.js","./assets/wind-qs51iAUa.js","./assets/words-B2_0Ro9b.js","./assets/words-CDpS1GBe.js","./assets/words-CEtyNZVO.js","./assets/words-CRbDfsgz.js","./assets/words-Cebdq1r5.js","./assets/words-Cg6XXGt0.js","./assets/words-D2cDu9Ye.js","./assets/words-DM6ln-2E.js","./assets/words-IK9UNvwl.js","./assets/words-trip-DlrP34oe.js","./assets/words-xUlzkZ_c.js","./assets/years-CFflazMu.js","./assets/Area-CJhjtERu.css","./assets/Flow-Bb9vOwIS.css","./assets/Minutes-CIw0-k0E.css","./assets/NowLine-CLj2jx-G.css","./assets/Offline-DYlBAMcD.css","./assets/Panel-Dm0UIdSA.css","./assets/Stops-CX9bvouK.css","./assets/StormView-oGEH4zza.css","./assets/act-DsDE-e1K.css","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/card-C4B_DG8P.css","./assets/check-DE1aLBU4.css","./assets/cities-2DmVHliq.css","./assets/curtain-cis7BAzx.css","./assets/door-lsakBcrX.css","./assets/finder-CssRxQ7p.css","./assets/frame-Crb98sO7.css","./assets/gaps-DHH_X28T.css","./assets/groundWorker-BUyVfrhu.js","./assets/hands-Cb8GbeyY.css","./assets/index-Bp8PX4d-.css","./assets/module-Bp-quqI-.css","./assets/module-Bxq9rmww.css","./assets/module-CclqsWQn.css","./assets/module-Cfmg-bkU.css","./assets/module-D8twmTlC.css","./assets/module-DVuW3jhX.css","./assets/module-DYYe86LV.css","./assets/module-DbRvvUC2.css","./assets/open-4PT4zi9r.css","./assets/open-B-8IWHEM.css","./assets/open-Bnv3T-Wh.css","./assets/open-DUW5A7MC.css","./assets/play-Csr3yHbx.css","./assets/power-BFSFwJMu.js","./assets/print-CJ26rmtY.css","./assets/record-B5tXOptr.css","./assets/report-lzr6zF1s.css","./assets/rockWorker-6Z3EkobK.js","./assets/start-B-Hcwpu2.css","./assets/start-BrDiW4_l.css","./assets/style-Dm0eRTlI.css","./assets/style-Y2z1LAnx.css","./assets/styles-32hzmciA.css","./assets/tourVoice-CA3D-NFi.css","./assets/travel-vcMpyiL2.css","./assets/useStory-BEbDyfRf.css","./assets/worker-BHObFYyu.js","./assets/worker-Djrjaq4-.js","./assets/worker-DxW_9mfs.js","./assets/worker-pNrkRbZK.js","./about.html","./check.html","./downloads.html","./index.html","./privacy.html","./report.html","./sure.html","./icons/mark.svg","./manifest.webmanifest"];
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


const SAME = { ignoreVary: true };
const PATIENCE = 4000; // milliseconds for opening a page: with one bar of signal nothing fails and nothing comes

// The names of the files in assets/ change with their content; page, icon and manifest keep their name, so the browser's own memory may hold the ones of
// yesterday: the host is asked. A page that names files of another version (published this minute) is refused, and the installation is tried again later.
// './' comes last: a cache that has it is complete.
async function install() {
  const had = await caches.has(CACHE), cache = await caches.open(CACHE);
  try {
    const named = FILES.filter((f) => f.startsWith('./assets/')), known = new Set(named.map((f) => f.slice(9)));
    await cache.addAll(named);
    const others = await Promise.all(FILES.filter((f) => !f.startsWith('./assets/')).map(async (f) => {
      const answer = await fetch(f, { cache: 'no-cache' }), body = await answer.blob();
      if (!answer.ok) throw new Error(`${f}: ${answer.status}`);
      if (f === './' || f.endsWith('.html')) for (const [, name] of (await body.text()).matchAll(/\.\/assets\/([\w.-]+\.(?:js|css|woff2))/g)) if (!known.has(name)) throw new Error(`${f} is of another version`);
      return [f, new Response(body, { headers: answer.headers })]; // new: a page that came by a redirect may not be shown
    }));
    for (const [f, answer] of others.sort(([a], [b]) => (a === './') - (b === './'))) {
      answer.headers.delete('content-encoding'); // the bytes are unpacked already
      answer.headers.delete('content-length');
      await cache.put(f, answer);
    }
  } catch (error) {
    if (!had) await caches.delete(CACHE);
    throw error;
  }
}
self.addEventListener('install', (event) => { event.waitUntil(install().then(() => self.skipWaiting())); });

// The version before stays: a page of it may be open and still ask for its parts, which the host has no longer.
async function tidy() {
  const keys = await caches.keys();
  let before = null;
  for (const k of keys.filter((k) => k.startsWith('atlas-') && k !== CACHE).reverse()) {
    if (!before && await caches.match('./', { cacheName: k, ...SAME })) before = k;
    else await caches.delete(k);
  }
  await Promise.all(keys.filter((k) => k.startsWith('kept-places-') && k !== KEPT).map((k) => caches.delete(k)));
}
self.addEventListener('activate', (event) => { event.waitUntil(tidy().then(() => self.clients.claim())); });

/** Newest page first; the kept one without internet, or when nothing has come after four seconds. What comes later is dropped: page and parts are of one version. */
async function openPage(request) {
  const cache = caches.open(CACHE);
  const own = cache.then((c) => c.match(request, { ignoreSearch: true, ...SAME })).catch(() => undefined);
  // A page that is kept counts as there with its last byte, for the line may break in the middle.
  const net = fetch(request).then(async (answer) => { if (answer.ok && await own) await answer.clone().arrayBuffer(); return answer; });
  let timer;
  const late = new Promise((ok) => { timer = setTimeout(() => own.then((page) => page && ok(page)), PATIENCE); });
  try {
    return await Promise.race([net, late]);
  } catch {
    const page = await own;
    if (page) return page;
    // The app stands in only where its parts are found beside it, not in /places/...
    const beside = new URL('./', request.url).href === new URL('./', location.href).href;
    return (beside && await cache.then((c) => c.match('./', SAME)).catch(() => undefined)) || Response.error();
  } finally {
    clearTimeout(timer);
  }
}

/** Files of the app: of this version, else of the one before or of a kept trip, else from the host. */
async function openFile(request) {
  const kept = await caches.open(CACHE).then((c) => c.match(request, SAME)).then((r) => r ?? caches.match(request, SAME)).catch(() => undefined);
  return kept ?? fetch(request);
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== location.origin) return;
  const range = request.headers.get('range');
  if (request.mode === 'navigate') event.respondWith(openPage(request));
  else if (/\/(assets|icons)\/[^/]+$|\/manifest\.webmanifest$/.test(url.pathname)) event.respondWith(openFile(request));
  else {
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

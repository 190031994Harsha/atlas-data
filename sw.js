// Offline: the app itself, and the parts of the map and of the data that were looked at last (keep.js: at most 60 MB). Never live feeds, nothing of other
// servers. The build fills in version, list of files and keep.js.
const CACHE = 'atlas-' + "14f8joh";
const FILES = ["./","./assets/check-BoTQHGwq.js","./assets/index-nz2svciY.js","./assets/report-CR01e7Wz.js","./assets/Area-D5urlyK3.js","./assets/CameraPanel-Dm8NXP5A.js","./assets/Card-BeYSFP4K.js","./assets/Card-WP-ANX6D.js","./assets/Card-e-TuF6XB.js","./assets/CardStory-BHTyed8U.js","./assets/Cards-C8_T6nJj.js","./assets/Copy-CA_DtMO5.js","./assets/Demo-C_JkyvPm.js","./assets/District-CuIlk5mH.js","./assets/DriveStrip-3NqAX0Ww.js","./assets/Evening-DI4unoR4.js","./assets/Examples-C4Bg2YYZ.js","./assets/Farthest-TELZq6in.js","./assets/Flow-C7yBQYYP.js","./assets/Go-BT_6Ki_h.js","./assets/Legend-BDRtTwG2.js","./assets/Legend-DE9Wjl1w.js","./assets/Mic-f12bhao1.js","./assets/Minutes-BtQx71MK.js","./assets/Money-RhND1imu.js","./assets/Now-KwRQIOUJ.js","./assets/NowLine-BJFxbqja.js","./assets/Offline-DSVArvoK.js","./assets/OrderList-DVcK0tzD.js","./assets/Own-DK8ZZR91.js","./assets/Panel-BVCww-G6.js","./assets/Panel-CD1gMg_f.js","./assets/Panel-Ca-fYygg.js","./assets/Panel-D48W2clN.js","./assets/Panel-mpnA8qSr.js","./assets/Panel-njD-T7-O.js","./assets/Panel-pG8qG9W0.js","./assets/PhotoCard-P727vfjT.js","./assets/Pin-DcgxlJZt.js","./assets/Planner-C8FONmDQ.js","./assets/PointCard-DkmPZi3B.js","./assets/Profile-znNs9A22.js","./assets/Record-Bhx3I1TG.js","./assets/Result-C3HLvVGv.js","./assets/Resume-BZ9M-3kp.js","./assets/SightCard-BHqLVHUf.js","./assets/Start-CvGIfKLt.js","./assets/StateMap-A1H2tB8f.js","./assets/StateStory-CZ4o2iBI.js","./assets/Stops-BZF9qJ1f.js","./assets/StormView-DP4lSi13.js","./assets/Story-CD_qwyNs.js","./assets/SunMoon-Cs5RNASR.js","./assets/Talk-sU-TRQo_.js","./assets/Tides-CjpcKJ9N.js","./assets/TourEnd-B-WjlO6t.js","./assets/Towns-D0bmMykI.js","./assets/Trend-DwP9N7Fx.js","./assets/Trips-CciA3_oE.js","./assets/Use-C9E0FrXS.js","./assets/View-DRuWjDTR.js","./assets/WindLegend-B0h9urNy.js","./assets/Wrong-BJQKub4q.js","./assets/_virtual_sources-DStH8rdT.js","./assets/_virtual_sources-te-DGB2wHhM.js","./assets/act-Babjcb6_.js","./assets/address-QdRc9yKt.js","./assets/advice-D322cUrW.js","./assets/aim-DXRM9z_A.js","./assets/aim-DdtGyzXd.js","./assets/answer-BLpZPYPh.js","./assets/api-Sx3UTvis.js","./assets/arrive-C9xjWee-.js","./assets/base-Bu0zybza.js","./assets/bits-BicuA-3P.js","./assets/bits-DWF3dQDW.js","./assets/calc-D5Y4wKuG.js","./assets/capital-DYVR7bNn.js","./assets/card-B-nT_s8D.js","./assets/card-Bj1DR4Ar.js","./assets/card-C_Q2XwjP.js","./assets/card-DLZKrcOQ.js","./assets/card-DTvfBxIu.js","./assets/changed-By_HnQ0h.js","./assets/check-CjEZNaWb.js","./assets/choose-BTfTeL9Z.js","./assets/columns-hD0gSeWy.js","./assets/curtain-B1yLO2s_.js","./assets/data-DLmMzjTG.js","./assets/data-Z94qSMBM.js","./assets/days-Bij0XJ2r.js","./assets/decode-BBQAy0_k.js","./assets/details-CR2ekeev.js","./assets/district-DOEKHRNN.js","./assets/embed-r7Bc79NA.js","./assets/engine-CJL3q4s2.js","./assets/extra-FrRDc-zs.js","./assets/feeds-R1EIxKTm.js","./assets/files-DMRF9GMu.js","./assets/film-D0wH3fMd.js","./assets/finder-BS81QMrj.js","./assets/flagship-C9cPZuvH.js","./assets/fold-BNBBgLlc.js","./assets/follow-Cn61qW_C.js","./assets/frame-QaR6l_jE.js","./assets/gaps-NEJdlWHR.js","./assets/gl-Bdac5zhg.js","./assets/glass-DdQ5Yf-8.js","./assets/glb-BjWW68NE.js","./assets/greeting-fG09fGQr.js","./assets/hands-C1uKSfJE.js","./assets/heads-DzAG8aqp.js","./assets/hospital-5o6u8CJr.js","./assets/icon-DSYw_bBi.js","./assets/icons-DDRqOy3G.js","./assets/india-id4iBxgK.js","./assets/indiaLegend-QkNqTZAD.js","./assets/invest-DDXNu0Q5.js","./assets/jsx-runtime-CI-1oTGG.js","./assets/keep-BPorUQZ9.js","./assets/kinds-Cp7v9OIu.js","./assets/lamps-BLhOtfpw.js","./assets/landmarks-BHbId6Rd.js","./assets/late-BPM3PfKA.js","./assets/layer-BSid1vnn.js","./assets/layer-C4Mndh5U.js","./assets/layers-BIab9hTj.js","./assets/lines-B0sTu_K5.js","./assets/lines-Bvb_hnQZ.js","./assets/lines-DjVVQ3Qn.js","./assets/list-BKOY56wi.js","./assets/logic-mGD1UoNx.js","./assets/mesh-3vtF7Xd7.js","./assets/method-DiZC-fP5.js","./assets/model-BGNDZOfk.js","./assets/model-Bhuph48k.js","./assets/module-3HZLZzqU.js","./assets/module-B1gl3zpK.js","./assets/module-BDlGVkPb.js","./assets/module-BHsR9A3q.js","./assets/module-BM0MHb8k.js","./assets/module-BMxyorbR.js","./assets/module-BPd1h4N9.js","./assets/module-BlMG5o8E.js","./assets/module-BrueQDXz.js","./assets/module-Bxd3MbNT.js","./assets/module-CCGWgAlH.js","./assets/module-CFd3T8cB.js","./assets/module-CHFLrgBy.js","./assets/module-CW5HorV5.js","./assets/module-CZvNB7yM.js","./assets/module-C_GRKvix.js","./assets/module-CzO7JV6j.js","./assets/module-D0Zu1Htq.js","./assets/module-DVGdyIXQ.js","./assets/module-FlprORBq.js","./assets/module-I2vLY-j6.js","./assets/module-OYevm_Fo.js","./assets/module-h83gWbHf.js","./assets/module-o6i4c9YB.js","./assets/module-uuq3T2cK.js","./assets/money-CcJmd8zg.js","./assets/moneyWords-DxQt2QKM.js","./assets/mvt-DeJDWSwi.js","./assets/names-BvRpV4oz.js","./assets/names-C_xOswnb.js","./assets/names-CgcrlQqQ.js","./assets/names-DG5dEnJj.js","./assets/offline-Bf5vQSza.js","./assets/one-Ja641jaU.js","./assets/open-B3AQB_ph.js","./assets/open-C6Py861Z.js","./assets/open-Dacwv1C_.js","./assets/open-Db1wXEzI.js","./assets/own-Cj7Q9Wpu.js","./assets/own-DsR9lhBU.js","./assets/page-BRtKZzhK.js","./assets/paint-CXyzbxCP.js","./assets/panel-D_MDfEh7.js","./assets/parse-_-iFj-vF.js","./assets/parts-BBt_GrbX.js","./assets/pbf-D5VweSkG.js","./assets/pick-C3JPabuZ.js","./assets/pictures-DpChkI2j.js","./assets/pins-BlCj06ix.js","./assets/pins-RSC7iBpG.js","./assets/place-Bc5rYQaz.js","./assets/place-yikRWQ6m.js","./assets/places-B6v2MYDn.js","./assets/places-CKQ4wd4Y.js","./assets/plan-DdDVWJLY.js","./assets/plans-BDVCKtCv.js","./assets/points-DyQlqlWi.js","./assets/press-D6WhrI_t.js","./assets/print-_4DNLqSV.js","./assets/profile-CNy31AXe.js","./assets/projects-B4tH9LcU.js","./assets/projects-CjpogucN.js","./assets/quality-0f3Lruj0.js","./assets/read-0e6axfke.js","./assets/read-CAp7d-3J.js","./assets/record-B6SahSeS.js","./assets/record-UGNZ6x00.js","./assets/resume-Dgm7tM3j.js","./assets/ride-BUR1dbun.js","./assets/rock-D8CBCnM2.js","./assets/rolldown-runtime-BLXQ4ufn.js","./assets/ruler-DrZqznZN.js","./assets/rules-CKJQ2ypL.js","./assets/sea-DnxJYtZt.js","./assets/sights-DhCrjKMC.js","./assets/sights-tW7RcymC.js","./assets/size-Bmofnjr5.js","./assets/skyline-QoSmqSi2.js","./assets/sources-DJW_Yt_w.js","./assets/speak-E45mIAKX.js","./assets/spell-CDA0MbT6.js","./assets/spots-Bac8uWqj.js","./assets/star-BnHh_1B5.js","./assets/start-BLdOaS1q.js","./assets/start-BYn1exE3.js","./assets/start-Bb4KVO1g.js","./assets/start-BrccuFSw.js","./assets/start-BsSEaDSK.js","./assets/start-CHFalnOp.js","./assets/start-D6IX8DNB.js","./assets/start-DBw_LpSS.js","./assets/start-DYhWzagy.js","./assets/start-c8djdeRh.js","./assets/state-Bio-DT3Y.js","./assets/steps-BWyIyeFl.js","./assets/store-Cf3CZmBp.js","./assets/store-DqlDj3Cb.js","./assets/store-Gwua8fYk.js","./assets/store-UJAMBwEU.js","./assets/store-UtdgjYhq.js","./assets/story-DNLKaHqh.js","./assets/story-DRwPF1qW.js","./assets/storyWords-CEjR68Dm.js","./assets/style-C1D60E5F.js","./assets/sunlight-DaK3kwTF.js","./assets/tabs-BtrpVExi.js","./assets/takes-BApDEQRx.js","./assets/time-F2Jt6Pso.js","./assets/today-DkLTgF5x.js","./assets/tomtom-D7PvCKJk.js","./assets/tourVoice-BxUsgmKA.js","./assets/traffic-C8AV9zdi.js","./assets/units-DYevReDF.js","./assets/useStory-BD26BmBJ.js","./assets/voice-BGdzbzLr.js","./assets/water-BzFVG7TF.js","./assets/when-BOebkDEz.js","./assets/wide-BpnmdHW_.js","./assets/wind-CTzWCoPK.js","./assets/words-B2_0Ro9b.js","./assets/words-B4BtglVv.js","./assets/words-BUGKXWko.js","./assets/words-BXN4nfxD.js","./assets/words-Btk2Dcv0.js","./assets/words-CRbDfsgz.js","./assets/words-CWIlbc_5.js","./assets/words-CtFuJsGQ.js","./assets/words-DmQ7eXoR.js","./assets/words-GYQJ6LsB.js","./assets/words-T63Ap0MR.js","./assets/words-trip-Boaq01b_.js","./assets/years-CFflazMu.js","./assets/Area-CJhjtERu.css","./assets/Flow-Bb9vOwIS.css","./assets/Minutes-CIw0-k0E.css","./assets/NowLine-CLj2jx-G.css","./assets/Offline-DYlBAMcD.css","./assets/Panel-Dm0UIdSA.css","./assets/Stops-c0AZrhda.css","./assets/StormView-oGEH4zza.css","./assets/act-DsDE-e1K.css","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/card-C4B_DG8P.css","./assets/check-DE1aLBU4.css","./assets/cities-B8acZIKU.css","./assets/curtain-cis7BAzx.css","./assets/door-lsakBcrX.css","./assets/finder-Cd7G4X-V.css","./assets/frame-Cslhr0ry.css","./assets/gaps-DHH_X28T.css","./assets/groundWorker-DkgibYUr.js","./assets/hands-Cb8GbeyY.css","./assets/index-Bp8PX4d-.css","./assets/module-Bp-quqI-.css","./assets/module-Bxq9rmww.css","./assets/module-CDIl1--C.css","./assets/module-CH5DAdVh.css","./assets/module-Cfmg-bkU.css","./assets/module-D8twmTlC.css","./assets/module-DbRvvUC2.css","./assets/open-4PT4zi9r.css","./assets/open-B-8IWHEM.css","./assets/open-Bnv3T-Wh.css","./assets/open-D5vDjBau.css","./assets/play-DHHBt7oc.css","./assets/power-BFSFwJMu.js","./assets/print-CJ26rmtY.css","./assets/record-B5tXOptr.css","./assets/report-lzr6zF1s.css","./assets/rockWorker-6Z3EkobK.js","./assets/start-B-Hcwpu2.css","./assets/start-BrDiW4_l.css","./assets/style-BW_BTW7a.css","./assets/style-Dm0eRTlI.css","./assets/style-Y2z1LAnx.css","./assets/styles-DqE5nfgc.css","./assets/tourVoice-CA3D-NFi.css","./assets/travel-vcMpyiL2.css","./assets/useStory-BEbDyfRf.css","./assets/worker-DFPXtzgN.js","./assets/worker-Djrjaq4-.js","./assets/worker-DxW_9mfs.js","./assets/worker-pNrkRbZK.js","./about.html","./check.html","./downloads.html","./index.html","./privacy.html","./report.html","./sure.html","./icons/mark.svg","./manifest.webmanifest"];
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

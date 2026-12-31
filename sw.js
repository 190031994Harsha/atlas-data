// Offline: the app itself, and the parts of the map and of the data that were looked at last (keep.js: at most 60 MB). Never live feeds, nothing of other
// servers. The build fills in version, list of files and keep.js.
const CACHE = 'atlas-' + "chhj4g";
const FILES = ["./","./assets/check-DaOpOEwv.js","./assets/index-BHYTQhoK.js","./assets/report-DDBh5l-Y.js","./assets/Area-CE9l5-OQ.js","./assets/CameraPanel-BQL-Nw3r.js","./assets/Card-Bq0AeA0K.js","./assets/Card-DNjfLa5s.js","./assets/Card-Dp9SX2Wu.js","./assets/CardStory-CoEC4xc4.js","./assets/Cards-DtsK5ET6.js","./assets/Copy-CEg1UTMc.js","./assets/Demo-oJOjY3Tu.js","./assets/District-NfBMONxp.js","./assets/DriveStrip-CoHAq6Zm.js","./assets/Evening-DI4unoR4.js","./assets/Examples-DHrMzTdu.js","./assets/Farthest-CQLfYwse.js","./assets/Flow-pWMF1j25.js","./assets/Go-Dhzaev2t.js","./assets/Legend-BXV-cw4_.js","./assets/Legend-Cif8TuxE.js","./assets/Mic-f12bhao1.js","./assets/Minutes-CdZPy4Mj.js","./assets/Money-RhND1imu.js","./assets/Now-BwB7-L0S.js","./assets/NowLine-C3Mej4A6.js","./assets/Offline-Cx0tctYP.js","./assets/OrderList-D7AxyS_H.js","./assets/Own-DK8ZZR91.js","./assets/Panel-B_jO8Ti7.js","./assets/Panel-Bh2CrDVt.js","./assets/Panel-C7tNaNuU.js","./assets/Panel-CEY0YOCz.js","./assets/Panel-DU6zFMzo.js","./assets/Panel-DVVrEY9p.js","./assets/Panel-cX-E5AkE.js","./assets/PhotoCard-BjQxSPo2.js","./assets/Pin-Mxi9YbJL.js","./assets/Planner-DYe7fe-M.js","./assets/PointCard-c7Ytu56R.js","./assets/Profile-BQVeiKfK.js","./assets/Record-BSfSBbvR.js","./assets/Result-CA9d_x5S.js","./assets/Resume-FiJi2Vff.js","./assets/SightCard-DqxTlxox.js","./assets/Start-Z4ApssVV.js","./assets/StateMap-A1H2tB8f.js","./assets/StateStory-BWyrpxKC.js","./assets/Stops-D1EkWsh4.js","./assets/StormView-SJ1EJuKa.js","./assets/Story-QV8uaRnL.js","./assets/SunMoon-B8Skd7hY.js","./assets/Talk-Tl23skWi.js","./assets/Tides-BH6d6bFN.js","./assets/TourEnd-D4PAE1UJ.js","./assets/Towns-Cf0h3zvs.js","./assets/Trend-DwP9N7Fx.js","./assets/Trips-BSO67OGM.js","./assets/Use-gSVyNiPo.js","./assets/View-FM7oykOg.js","./assets/WindLegend-C6qo_zmD.js","./assets/Wrong-CKnXuYwP.js","./assets/_virtual_sources-DStH8rdT.js","./assets/_virtual_sources-te-DGB2wHhM.js","./assets/act-DMV1o1HX.js","./assets/address-QdRc9yKt.js","./assets/advice-D322cUrW.js","./assets/aim-DnvVuY5p.js","./assets/aim-vPHUk2nL.js","./assets/answer-2kG1R3CE.js","./assets/api-LlYPWwy2.js","./assets/arrive-Cep6MzPB.js","./assets/base-Bu0zybza.js","./assets/bits-BicuA-3P.js","./assets/bits-lLRgFoNr.js","./assets/calc-D5Y4wKuG.js","./assets/capital-DjD4giaZ.js","./assets/card-B-nT_s8D.js","./assets/card-BP9MoZZO.js","./assets/card-Bj1DR4Ar.js","./assets/card-CUSb-pSl.js","./assets/card-DLZKrcOQ.js","./assets/changed-BXQ6fImn.js","./assets/check-B-TeH_sz.js","./assets/choose-Dq8hLNVV.js","./assets/columns-nIk_AwHr.js","./assets/curtain-B1yLO2s_.js","./assets/data-DLmMzjTG.js","./assets/data-DNePkKE0.js","./assets/days-Bij0XJ2r.js","./assets/decode-BBQAy0_k.js","./assets/details-Ad88jstQ.js","./assets/district-DAoflydV.js","./assets/embed-COKXWwro.js","./assets/engine-ChN5pAgs.js","./assets/extra-FrRDc-zs.js","./assets/feeds-DuIR6OIt.js","./assets/files-CHusP3in.js","./assets/film-RuTP6NAz.js","./assets/finder-CoMXh_Jh.js","./assets/first-step-DA4RtzMI.js","./assets/flagship-jVej42Y0.js","./assets/fold-BNBBgLlc.js","./assets/follow-Cn61qW_C.js","./assets/frame-QaR6l_jE.js","./assets/gaps-BS1E_9vG.js","./assets/gl-Bdac5zhg.js","./assets/glass-Cv8ehJLn.js","./assets/glb-BjWW68NE.js","./assets/greeting-BkTSVhK7.js","./assets/hands-FQLw2-hw.js","./assets/heads-DlsmOJbL.js","./assets/hospital-COWXIW97.js","./assets/icon-DSYw_bBi.js","./assets/icons-DDRqOy3G.js","./assets/india-DJPgzM6h.js","./assets/indiaLegend-B1nEYGXB.js","./assets/invest-fFeU1gy6.js","./assets/jsx-runtime-CI-1oTGG.js","./assets/keep-BPorUQZ9.js","./assets/kinds-Cp7v9OIu.js","./assets/lamps-CS8tMVMp.js","./assets/landmarks-BHbId6Rd.js","./assets/late-BPM3PfKA.js","./assets/layer-BSid1vnn.js","./assets/layer-Dl6RXTfT.js","./assets/layers-zO2YiTsp.js","./assets/lines-B0sTu_K5.js","./assets/lines-CxfZ4Ba6.js","./assets/lines-DlAu7MzK.js","./assets/list-BKOY56wi.js","./assets/logic-DpyRm3x-.js","./assets/mesh-3vtF7Xd7.js","./assets/method-DiZC-fP5.js","./assets/model-Cv2YmnjT.js","./assets/model-D61111xU.js","./assets/module-3HZLZzqU.js","./assets/module-B-X-vZus.js","./assets/module-B3hMSSom.js","./assets/module-B54pnr4X.js","./assets/module-BDZliMg7.js","./assets/module-BLxTJmHi.js","./assets/module-BSWbvcrE.js","./assets/module-BkkZ-VbP.js","./assets/module-BlWF1mic.js","./assets/module-Bnj_k3N_.js","./assets/module-Bxd3MbNT.js","./assets/module-CFSpflvn.js","./assets/module-CUip5BXf.js","./assets/module-CX3mFAcE.js","./assets/module-CjTr7CFT.js","./assets/module-CmIMM3Yz.js","./assets/module-D04Vxaj4.js","./assets/module-D6KtFTUB.js","./assets/module-DCLAdJdK.js","./assets/module-DWdnNfRK.js","./assets/module-DZ1gF5vG.js","./assets/module-DmaRDx1X.js","./assets/module-p13JtPMS.js","./assets/module-pcu0dCwn.js","./assets/module-qMWfbPCJ.js","./assets/money-CcJmd8zg.js","./assets/moneyWords-DxQt2QKM.js","./assets/mvt-DeJDWSwi.js","./assets/names-BGF2zprX.js","./assets/names-CgcrlQqQ.js","./assets/names-Di2xlckR.js","./assets/names-e3MD0N7V.js","./assets/offline-DYe0GihH.js","./assets/one-CzXH14o2.js","./assets/open-BvwTO5fm.js","./assets/open-C5jE2W9P.js","./assets/open-CRSIKHNH.js","./assets/open-Dt9izFI0.js","./assets/own-BZyyGty1.js","./assets/own-BeJ7Owxm.js","./assets/page-yMeJHqN1.js","./assets/paint-CXyzbxCP.js","./assets/panel-B3osjQqB.js","./assets/parse-y4ZSunWl.js","./assets/parts-BK_6NLS7.js","./assets/pbf-D5VweSkG.js","./assets/pick-C3JPabuZ.js","./assets/pictures-DpChkI2j.js","./assets/pins-CTT6YQng.js","./assets/pins-DFtT4N9M.js","./assets/place-Bc5rYQaz.js","./assets/place-DrKqXr7M.js","./assets/places-C3AR300i.js","./assets/places-CKQ4wd4Y.js","./assets/plan-BEpwLREm.js","./assets/plans-C3nqWplG.js","./assets/points-DfFy77eu.js","./assets/press-BQzfAAKH.js","./assets/print-_4DNLqSV.js","./assets/profile-CNy31AXe.js","./assets/projects-17GHIY64.js","./assets/projects-CAireuaH.js","./assets/quality-DZRDuRbz.js","./assets/read-0e6axfke.js","./assets/read-kpIUaWBa.js","./assets/record-B6SahSeS.js","./assets/record-UGNZ6x00.js","./assets/resume-_4R_WS8B.js","./assets/ride-4kb4IR_h.js","./assets/rock-Cog8oBVD.js","./assets/rolldown-runtime-BLXQ4ufn.js","./assets/ruler-Dd5VIMUV.js","./assets/rules-CKJQ2ypL.js","./assets/sea-C-oVDuvc.js","./assets/sights-D-SEL5vr.js","./assets/sights-tW7RcymC.js","./assets/size-Bmofnjr5.js","./assets/skyline-QoSmqSi2.js","./assets/sources-DJW_Yt_w.js","./assets/speak-E45mIAKX.js","./assets/spell-CDA0MbT6.js","./assets/spots-BJRfpnR4.js","./assets/star-D15NGX8n.js","./assets/start-2cQhEN0h.js","./assets/start-B1E6zU7j.js","./assets/start-BX6_kQnK.js","./assets/start-BXNLW-UK.js","./assets/start-CA_TgvD3.js","./assets/start-CjQlyj0f.js","./assets/start-CzazKuHZ.js","./assets/start-DO8jG4Nb.js","./assets/start-DmY9Zo-f.js","./assets/start-Dsn6M1AA.js","./assets/state-E4ocYUz0.js","./assets/steps-BJcOVn6M.js","./assets/store-BnA6-hWt.js","./assets/store-Cc3u6BF5.js","./assets/store-D620Hcyn.js","./assets/store-DT2G58sa.js","./assets/store-nnec7cRa.js","./assets/story-DNLKaHqh.js","./assets/story-eMfR4Nqt.js","./assets/storyWords-CEjR68Dm.js","./assets/style-Bh46Wnsl.js","./assets/sunlight-DaK3kwTF.js","./assets/tabs-BtrpVExi.js","./assets/takes-BApDEQRx.js","./assets/time-F2Jt6Pso.js","./assets/today-DV83VUt4.js","./assets/tomtom-D7PvCKJk.js","./assets/tourVoice-BCm9w2wY.js","./assets/traffic-DMWkkAI9.js","./assets/units-BwUPRtdJ.js","./assets/useStory-BbrBXfbT.js","./assets/voice-BGdzbzLr.js","./assets/water-XVJwVJvz.js","./assets/when-BOebkDEz.js","./assets/wide-CaptTW2h.js","./assets/wind-BvomcmRB.js","./assets/words-B2_0Ro9b.js","./assets/words-B4BtglVv.js","./assets/words-B8X9DIm5.js","./assets/words-BUGKXWko.js","./assets/words-Bpp8f3y_.js","./assets/words-Btk2Dcv0.js","./assets/words-BuBbvtq0.js","./assets/words-CRbDfsgz.js","./assets/words-CtFuJsGQ.js","./assets/words-DmQ7eXoR.js","./assets/words-GYQJ6LsB.js","./assets/words-trip-0MzDO3R9.js","./assets/years-CFflazMu.js","./assets/Area-CJhjtERu.css","./assets/Flow-Bb9vOwIS.css","./assets/Minutes-CIw0-k0E.css","./assets/NowLine-CLj2jx-G.css","./assets/Offline-DYlBAMcD.css","./assets/Panel-Dm0UIdSA.css","./assets/Stops-c0AZrhda.css","./assets/StormView-oGEH4zza.css","./assets/act-DsDE-e1K.css","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/card-C4B_DG8P.css","./assets/check-DE1aLBU4.css","./assets/cities-B8acZIKU.css","./assets/curtain-cis7BAzx.css","./assets/door-lsakBcrX.css","./assets/finder-Cd7G4X-V.css","./assets/frame-Cslhr0ry.css","./assets/gaps-DHH_X28T.css","./assets/groundWorker-DkgibYUr.js","./assets/hands-EakF3cv2.css","./assets/index-Bp8PX4d-.css","./assets/module-Bp-quqI-.css","./assets/module-Bxq9rmww.css","./assets/module-CDIl1--C.css","./assets/module-CH5DAdVh.css","./assets/module-Cfmg-bkU.css","./assets/module-D8twmTlC.css","./assets/module-DbRvvUC2.css","./assets/open-4PT4zi9r.css","./assets/open-B-8IWHEM.css","./assets/open-Bnv3T-Wh.css","./assets/open-D5vDjBau.css","./assets/play-DHHBt7oc.css","./assets/power-BFSFwJMu.js","./assets/print-CJ26rmtY.css","./assets/record-B5tXOptr.css","./assets/report-lzr6zF1s.css","./assets/rockWorker-6Z3EkobK.js","./assets/start-B-Hcwpu2.css","./assets/start-BrDiW4_l.css","./assets/style-BW_BTW7a.css","./assets/style-Dm0eRTlI.css","./assets/style-Y2z1LAnx.css","./assets/styles-B7XPFlu5.css","./assets/tourVoice-CA3D-NFi.css","./assets/travel-vcMpyiL2.css","./assets/useStory-BEbDyfRf.css","./assets/worker-DFPXtzgN.js","./assets/worker-Djrjaq4-.js","./assets/worker-DxW_9mfs.js","./assets/worker-pNrkRbZK.js","./about.html","./check.html","./downloads.html","./index.html","./privacy.html","./report.html","./sure.html","./icons/mark.svg","./manifest.webmanifest"];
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

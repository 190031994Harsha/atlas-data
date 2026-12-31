// Offline: the app itself, and the parts of the map and of the data that were looked at last (keep.js: at most 60 MB). Never live feeds, nothing of other
// servers. The build fills in version, list of files and keep.js.
const CACHE = 'atlas-' + "10iioqz";
const FILES = ["./","./assets/check-DhX9i7sH.js","./assets/index-m3emXOoO.js","./assets/report-DgxdNBfD.js","./assets/Area-DOiM0GbZ.js","./assets/CameraPanel-Ci7NYnCZ.js","./assets/Card-BsiwwW1S.js","./assets/Card-DS6SFbCL.js","./assets/Card-ziS60eku.js","./assets/CardStory-aDeUCtzF.js","./assets/Cards-SkMF8eCy.js","./assets/Copy-Dt6fhnhr.js","./assets/Demo-90PvLWyn.js","./assets/District-CDPGAi0a.js","./assets/DriveStrip-BDdSeilU.js","./assets/Evening-B6lsxSKv.js","./assets/Examples-BDYKAyxL.js","./assets/Farthest-BJntuZDG.js","./assets/Flow-8LY9-Imb.js","./assets/Go-Bfj5UG9S.js","./assets/Legend-e9KpbwZ4.js","./assets/Mic-CeUcxb6m.js","./assets/Minutes-c9LFNp4s.js","./assets/Money-8UKWDCxC.js","./assets/NowLine-Bs2caaFX.js","./assets/Offline-nRMpOIOT.js","./assets/OrderList-BDJ-gAqx.js","./assets/Own-9HUtJJEr.js","./assets/Panel-B0EIlQKL.js","./assets/Panel-BJKpkaIg.js","./assets/Panel-BTeuF7Gm.js","./assets/Panel-D8UlEg1F.js","./assets/Panel-DPUCyb_n.js","./assets/Panel-DXG-vWhU.js","./assets/Panel-OPRHKbvG.js","./assets/PhotoCard-DFjTMQhg.js","./assets/Pin-DFE0Exsw.js","./assets/Planner-Dp59E1RG.js","./assets/PointCard-BuzWK-Hf.js","./assets/Profile-CRRzm7lw.js","./assets/Record-DkM9zTWU.js","./assets/Result-CekKuhIt.js","./assets/Resume-BZmiSKHY.js","./assets/SightCard-Cj-ttXSc.js","./assets/Start-BKyvFsUp.js","./assets/StateMap-CrmkbsSi.js","./assets/StateStory-DE0VJc9i.js","./assets/Stops-BQvWZrwd.js","./assets/StormView-DEeJsvbj.js","./assets/Story-c1tyVHzq.js","./assets/SunMoon-BAAN86aV.js","./assets/Talk-DB-pNRVI.js","./assets/Tides-80DF_KZy.js","./assets/TourEnd-C9JuCPCi.js","./assets/Towns-CCfji9Vo.js","./assets/Trend-DVFOwQXy.js","./assets/Trips-B4mUXGf_.js","./assets/Use-BJYR81Ry.js","./assets/View-BEsQnZK_.js","./assets/WindLegend-AqB0bCsw.js","./assets/Wrong-BzCrmLwE.js","./assets/_virtual_sources-CL946Tnd.js","./assets/_virtual_sources-te-Cn5WRJ42.js","./assets/act-BE0-gJ5h.js","./assets/address-QdRc9yKt.js","./assets/advice-D322cUrW.js","./assets/aim-DjUwA55e.js","./assets/aim-auZY2Fij.js","./assets/answer-DPtCAKCe.js","./assets/arrive-Bu1j2vbq.js","./assets/base-CbFbHx4A.js","./assets/bits-BsI6r1yP.js","./assets/bits-D4BvM0pK.js","./assets/calc-D5Y4wKuG.js","./assets/capital-rRAQG1EP.js","./assets/card-B-nT_s8D.js","./assets/card-B-p-rNsK.js","./assets/card-CLHvr1Gq.js","./assets/card-D-vvxNfU.js","./assets/card-DK30tCHi.js","./assets/changed-DuCh8PUq.js","./assets/check-PgO9f1hw.js","./assets/choose-DufaBsk_.js","./assets/columns-CP2sssip.js","./assets/curtain-B1yLO2s_.js","./assets/data-DWHvODQ4.js","./assets/days-Bij0XJ2r.js","./assets/decode-BBQAy0_k.js","./assets/details-CD6HDDQl.js","./assets/district-DB9tZkif.js","./assets/embed-eM4cMFcC.js","./assets/engine-CN7hgj-I.js","./assets/extra-Bq5nx1rp.js","./assets/feeds-C7QM6PjS.js","./assets/files-CXuQAbvj.js","./assets/film-CahgH1LS.js","./assets/finder-LNFqhsYD.js","./assets/fold-BNBBgLlc.js","./assets/follow-Cn61qW_C.js","./assets/frame-Cdgsh4Gy.js","./assets/gaps-Bj4T3qBk.js","./assets/gl-Blnsjzbc.js","./assets/glass-Cv6FYonu.js","./assets/glb-BjWW68NE.js","./assets/greeting-Ccpr01zw.js","./assets/hands-DVSSTzA9.js","./assets/hospital-rb9etiAz.js","./assets/icon-DSYw_bBi.js","./assets/icons-CnjmIszC.js","./assets/india-B5_EuhJr.js","./assets/invest-eFDd36va.js","./assets/jsx-runtime-DXDBslp2.js","./assets/keep-BPorUQZ9.js","./assets/kinds-Cp7v9OIu.js","./assets/lamps-C9ygNxev.js","./assets/landmarks-921w85_i.js","./assets/late-BPM3PfKA.js","./assets/layer-BBQr6V5y.js","./assets/layer-Dc-gHj0g.js","./assets/layers-DPPIG9BD.js","./assets/lines-vZk0oNzz.js","./assets/list-CPIqqL73.js","./assets/mesh-3vtF7Xd7.js","./assets/method-Dc6KG6fh.js","./assets/model-CxZ8tOfX.js","./assets/model-D1i5aDbK.js","./assets/module-1AFK88n1.js","./assets/module-B5gHsMWx.js","./assets/module-BDmmidA7.js","./assets/module-BJTWMIn6.js","./assets/module-BKqjBFlB.js","./assets/module-BfkOH_6E.js","./assets/module-BiYtIM-F.js","./assets/module-BinFD1sy.js","./assets/module-Byj4Ozfx.js","./assets/module-C0fyjyop.js","./assets/module-CLtWN92u.js","./assets/module-CO0cT6Lm.js","./assets/module-CkOwG-XK.js","./assets/module-CyKXVetJ.js","./assets/module-DCg_F0ob.js","./assets/module-DdBro-DI.js","./assets/module-DgJgfVNP.js","./assets/module-Dk-PBjbZ.js","./assets/module-Dkt5xVZ9.js","./assets/module-Dn3E_Rbw.js","./assets/module-DxIoVPZa.js","./assets/module-dcocoQos.js","./assets/module-gF4ROQ5E.js","./assets/module-jZePuYp_.js","./assets/module-lUM_CQiq.js","./assets/money-CcJmd8zg.js","./assets/moneyWords-DdToKbGP.js","./assets/mvt-DeJDWSwi.js","./assets/names-B9tE3NM5.js","./assets/names-CgcrlQqQ.js","./assets/names-ClPHJGd0.js","./assets/names-DI6LQc9y.js","./assets/offline-nm7FFDNq.js","./assets/one-Q1F_Z2DZ.js","./assets/open-3RmoKft9.js","./assets/open-BvIxktgt.js","./assets/open-CmfhQqI5.js","./assets/open-D44SxUNt.js","./assets/own-C8LwFn9w.js","./assets/own-DezEjmmR.js","./assets/page-ne25rE9v.js","./assets/paint-CXyzbxCP.js","./assets/panel-v0Nw2kwh.js","./assets/parse-BMoCbl_z.js","./assets/parts-C7FySEjC.js","./assets/pbf-D5VweSkG.js","./assets/pick-C3JPabuZ.js","./assets/pictures-DpChkI2j.js","./assets/pins-BtxD82Qx.js","./assets/pins-CUGpsjFg.js","./assets/place-BTHVtvak.js","./assets/place-DCOQr-ML.js","./assets/places-BFA2jNc2.js","./assets/places-CKQ4wd4Y.js","./assets/plan-CBZTNmz3.js","./assets/plans-mLsCmJ8V.js","./assets/points-BvIbuleN.js","./assets/press-DyfoNwLJ.js","./assets/print-QwOrH-gN.js","./assets/profile-CNy31AXe.js","./assets/projects-BatGJTaz.js","./assets/quality-BPDjrQVP.js","./assets/read-0e6axfke.js","./assets/read-DQPrCoy_.js","./assets/record-B6SahSeS.js","./assets/record-UGNZ6x00.js","./assets/resume-DdVFhQHL.js","./assets/ride-Ci5geQe7.js","./assets/rock-BY_5YHVn.js","./assets/rolldown-runtime-BLXQ4ufn.js","./assets/ruler-CGRChvii.js","./assets/rules-CKJQ2ypL.js","./assets/sights-CVKPPb5t.js","./assets/sights-tW7RcymC.js","./assets/size-Bmofnjr5.js","./assets/skyline-QoSmqSi2.js","./assets/sources-DYsTNuBW.js","./assets/speak-E45mIAKX.js","./assets/spell-CDA0MbT6.js","./assets/star-CYKczDah.js","./assets/start-3AB2NjDe.js","./assets/start-BnAi_vxg.js","./assets/start-COQ4JvPR.js","./assets/start-Cf6HCNwP.js","./assets/start-DCG3daet.js","./assets/start-DkIiSo6q.js","./assets/start-ElIoOykK.js","./assets/start-LG1a89s-.js","./assets/start-ljQvOKES.js","./assets/state-zRFn2mdh.js","./assets/steps-DRQU7kNP.js","./assets/store-9uGVAAqa.js","./assets/store-BHkTHGIk.js","./assets/store-CbjF_Typ.js","./assets/store-oHchGhn-.js","./assets/story-DNLKaHqh.js","./assets/story-SQU_zYzj.js","./assets/storyWords-CEjR68Dm.js","./assets/style-DaSi9ctf.js","./assets/sunlight-DaK3kwTF.js","./assets/tabs-BtrpVExi.js","./assets/takes-BApDEQRx.js","./assets/time-CLJRPnOy.js","./assets/today-DdARFNZU.js","./assets/tomtom-D7PvCKJk.js","./assets/tourVoice-Ei5E5auC.js","./assets/traffic-DJZsBY5A.js","./assets/units-D8mQbfCV.js","./assets/useStory-nJI21vhi.js","./assets/voice-BGdzbzLr.js","./assets/water-De86X_r3.js","./assets/when-BOebkDEz.js","./assets/wide-cK3GRUO5.js","./assets/wind-CfJDhwMD.js","./assets/words-B2_0Ro9b.js","./assets/words-CRbDfsgz.js","./assets/words-CeC5VtrU.js","./assets/words-Cebdq1r5.js","./assets/words-Cg6XXGt0.js","./assets/words-D2cDu9Ye.js","./assets/words-DyndCMju.js","./assets/words-H4H_AIGv.js","./assets/words-trip-GU-VI8pw.js","./assets/words-xUlzkZ_c.js","./assets/words-xZZHo8nj.js","./assets/Area-CJhjtERu.css","./assets/Flow-Bb9vOwIS.css","./assets/Minutes-CIw0-k0E.css","./assets/NowLine-CLj2jx-G.css","./assets/Offline-DYlBAMcD.css","./assets/Panel-Dm0UIdSA.css","./assets/Stops-CX9bvouK.css","./assets/StormView-oGEH4zza.css","./assets/act-DsDE-e1K.css","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/card-C4B_DG8P.css","./assets/check-DE1aLBU4.css","./assets/cities-2DmVHliq.css","./assets/curtain-cis7BAzx.css","./assets/door-lsakBcrX.css","./assets/finder-CssRxQ7p.css","./assets/frame-Crb98sO7.css","./assets/gaps-DHH_X28T.css","./assets/groundWorker-D80ZFNs5.js","./assets/hands-Cb8GbeyY.css","./assets/index-Bp8PX4d-.css","./assets/module-Bp-quqI-.css","./assets/module-Bxq9rmww.css","./assets/module-CclqsWQn.css","./assets/module-Cfmg-bkU.css","./assets/module-CsDvr0DW.css","./assets/module-D8twmTlC.css","./assets/module-DYYe86LV.css","./assets/module-DbRvvUC2.css","./assets/open-4PT4zi9r.css","./assets/open-B-8IWHEM.css","./assets/open-Bnv3T-Wh.css","./assets/open-DUW5A7MC.css","./assets/play-Csr3yHbx.css","./assets/power-BFSFwJMu.js","./assets/print-CJ26rmtY.css","./assets/record-B5tXOptr.css","./assets/report-lzr6zF1s.css","./assets/rockWorker-6Z3EkobK.js","./assets/start-B-Hcwpu2.css","./assets/start-BrDiW4_l.css","./assets/style-Dm0eRTlI.css","./assets/style-Y2z1LAnx.css","./assets/styles-DKrD2lci.css","./assets/tourVoice-CA3D-NFi.css","./assets/travel-vcMpyiL2.css","./assets/useStory-BEbDyfRf.css","./assets/worker-Cxs-O_s5.js","./assets/worker-Djrjaq4-.js","./assets/worker-DxW_9mfs.js","./assets/worker-pNrkRbZK.js","./about.html","./check.html","./downloads.html","./index.html","./privacy.html","./report.html","./sure.html","./icons/mark.svg","./manifest.webmanifest"];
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

// Offline: the app itself, and the parts of the map and of the data that were looked at last (keep.js: at most 60 MB). Never live feeds, nothing of other
// servers. The build fills in version, list of files and keep.js.
const CACHE = 'atlas-' + "1y96e3";
const FILES = ["./","./assets/check-CRO1_q7I.js","./assets/index-C1fcBX4I.js","./assets/report-1B66SEsd.js","./assets/Area-D62LqHxu.js","./assets/CameraPanel-BqF33Vwh.js","./assets/Card-DBpUA3CH.js","./assets/Card-DNd2Roqh.js","./assets/Card-DroQNo0G.js","./assets/CardStory-De-XUEB9.js","./assets/Cards-CKgQMBc1.js","./assets/Copy-Dt6fhnhr.js","./assets/Demo-DKgdTvnm.js","./assets/District-i7KkLiTY.js","./assets/DriveStrip--2UEJB0T.js","./assets/Evening-B6lsxSKv.js","./assets/Examples-CZnaKXCZ.js","./assets/Farthest-DC4COBwI.js","./assets/Flow-DEE58ije.js","./assets/Go-K859lCYL.js","./assets/Legend-vzhe8r72.js","./assets/Mic-CeUcxb6m.js","./assets/Minutes-CO4-hvx3.js","./assets/Money-Cx1fdAYB.js","./assets/NowLine-Dj-9iGPt.js","./assets/Offline-DwKzKmeA.js","./assets/OrderList-ZTZzLLJT.js","./assets/Own-9HUtJJEr.js","./assets/Panel-BjzRQrJt.js","./assets/Panel-Bkc0I2Jt.js","./assets/Panel-C8JdF6Fu.js","./assets/Panel-D94Dwg-A.js","./assets/Panel-DtemRBs-.js","./assets/Panel-Kprf2Mjs.js","./assets/Panel-tJ454paV.js","./assets/PhotoCard-DgBuHHm0.js","./assets/Pin-vsyk4l-z.js","./assets/Planner-DuaEtfZO.js","./assets/PointCard-C-ZhSw0e.js","./assets/Profile-DNoYB0vu.js","./assets/Record-Py8yi0EI.js","./assets/Result-C0Wp7WSM.js","./assets/Resume-9XEk4HyG.js","./assets/SightCard-Itpx6FDQ.js","./assets/Start-CDxezJ79.js","./assets/StateMap-CrmkbsSi.js","./assets/StateStory-D0FnHpCk.js","./assets/Stops-YK-zQw9E.js","./assets/StormView-Cx_qwVY3.js","./assets/Story-cFw4bu60.js","./assets/SunMoon-CF0JcWYz.js","./assets/Talk-aQIrFfWi.js","./assets/Tides-80DF_KZy.js","./assets/TourEnd-yX_plhNk.js","./assets/Towns-CpZZtw11.js","./assets/Trend-DVFOwQXy.js","./assets/Trips-DozrZWGd.js","./assets/Use-BJYR81Ry.js","./assets/View-ipzMgFSd.js","./assets/WindLegend-AqB0bCsw.js","./assets/Wrong-huEyeEpM.js","./assets/_virtual_sources-CL946Tnd.js","./assets/_virtual_sources-te-Cn5WRJ42.js","./assets/act-7EQm9BxQ.js","./assets/address-QdRc9yKt.js","./assets/advice-D322cUrW.js","./assets/aim-CUYLlO7V.js","./assets/aim-DEKUtPz7.js","./assets/answer-DMGX4UZN.js","./assets/arrive-D73_RhE1.js","./assets/base-CbFbHx4A.js","./assets/bits-D4BvM0pK.js","./assets/bits-UShvwW9c.js","./assets/calc-D5Y4wKuG.js","./assets/capital-P2yYgYlj.js","./assets/card-B-nT_s8D.js","./assets/card-B-p-rNsK.js","./assets/card-CDmCRKxi.js","./assets/card-CoYZ2eCQ.js","./assets/card-D-vvxNfU.js","./assets/changed-BHPmZC2X.js","./assets/check-z4os_TAV.js","./assets/choose-BBekgpKY.js","./assets/columns-BIFFu7cS.js","./assets/curtain-B1yLO2s_.js","./assets/data-DWHvODQ4.js","./assets/days-Bij0XJ2r.js","./assets/decode-BBQAy0_k.js","./assets/details-BNIjCtv1.js","./assets/district-DB9tZkif.js","./assets/embed-eM4cMFcC.js","./assets/engine-DOtiRBe_.js","./assets/extra-Bq5nx1rp.js","./assets/feeds-C7QM6PjS.js","./assets/files-C0C1TwEK.js","./assets/film-CzgB3kTH.js","./assets/finder-BUuTI_A-.js","./assets/first-list-Lvq2tGwP.js","./assets/fold-BNBBgLlc.js","./assets/follow-Cn61qW_C.js","./assets/frame-Cdgsh4Gy.js","./assets/gaps-Bj4T3qBk.js","./assets/gl-Blnsjzbc.js","./assets/glass-DTwDY9M4.js","./assets/glb-BjWW68NE.js","./assets/greeting-Ccpr01zw.js","./assets/hands-DVSSTzA9.js","./assets/hospital-rb9etiAz.js","./assets/icon-DSYw_bBi.js","./assets/icons-CnjmIszC.js","./assets/india-Bg2MZ58A.js","./assets/invest-ll-uBo9G.js","./assets/jsx-runtime-DXDBslp2.js","./assets/keep-BPorUQZ9.js","./assets/kinds-Cp7v9OIu.js","./assets/lamps-xHavy43i.js","./assets/landmarks-ChmFpEyw.js","./assets/late-BPM3PfKA.js","./assets/layer-BBQr6V5y.js","./assets/layer-Dc-gHj0g.js","./assets/layers-DPPIG9BD.js","./assets/lines-vZk0oNzz.js","./assets/list-yoC3WY2E.js","./assets/mesh-3vtF7Xd7.js","./assets/method-Dc6KG6fh.js","./assets/model-BQfasyxT.js","./assets/model-Di2gzPlm.js","./assets/module-BGGJGXXJ.js","./assets/module-BQd1-wc8.js","./assets/module-BZ71M751.js","./assets/module-Bex-L7Vi.js","./assets/module-Bxp5Z2NS.js","./assets/module-C0fyjyop.js","./assets/module-C4GtgVZ1.js","./assets/module-C7dLKhnN.js","./assets/module-C8RyV8Aq.js","./assets/module-CTK04Z1D.js","./assets/module-ClBYKCz1.js","./assets/module-CoHhChlj.js","./assets/module-CyKXVetJ.js","./assets/module-D3go5wZ6.js","./assets/module-D6zgpyvQ.js","./assets/module-D8pmVPDa.js","./assets/module-Dhn3lzP5.js","./assets/module-Dqv-Wmwr.js","./assets/module-DxIoVPZa.js","./assets/module-MYkAAeo4.js","./assets/module-V-OBtbGV.js","./assets/module-VTggCZNE.js","./assets/module-cWbA1i3V.js","./assets/module-i_qDk-FB.js","./assets/module-vedQ4C_P.js","./assets/money-CcJmd8zg.js","./assets/moneyWords-DdToKbGP.js","./assets/mvt-DeJDWSwi.js","./assets/names-CA992MUd.js","./assets/names-CgcrlQqQ.js","./assets/names-DI6LQc9y.js","./assets/names-DUfQKZ9p.js","./assets/offline-bcHuwX1w.js","./assets/one-CcjYGwnr.js","./assets/open-BvIxktgt.js","./assets/open-CHoAsDGM.js","./assets/open-DlTeP49I.js","./assets/open-Ks6D_0Ti.js","./assets/own-CL_O3LVz.js","./assets/own-Ciol1l2q.js","./assets/page-BePc2D-G.js","./assets/paint-CXyzbxCP.js","./assets/panel-D1uURsN8.js","./assets/parse-BMoCbl_z.js","./assets/parts-DSy4kdzd.js","./assets/pbf-D5VweSkG.js","./assets/pick-C3JPabuZ.js","./assets/pictures-DpChkI2j.js","./assets/pins-C3y0OcrY.js","./assets/pins-DDsXTVRT.js","./assets/place-BTHVtvak.js","./assets/place-DCOQr-ML.js","./assets/places-CKQ4wd4Y.js","./assets/places-UMsi60sf.js","./assets/plan-BCyB_QAT.js","./assets/plans-BcBAOch7.js","./assets/points-DJWm2kmF.js","./assets/press-DyfoNwLJ.js","./assets/print-QwOrH-gN.js","./assets/profile-CNy31AXe.js","./assets/projects-Ba773ivM.js","./assets/quality-BPDjrQVP.js","./assets/read-0e6axfke.js","./assets/read-DQPrCoy_.js","./assets/record-B6SahSeS.js","./assets/record-UGNZ6x00.js","./assets/resume-BVaqONIT.js","./assets/ride-D0hSLDh2.js","./assets/rock-Dj9kn5bW.js","./assets/rolldown-runtime-BLXQ4ufn.js","./assets/ruler-CGRChvii.js","./assets/rules-CKJQ2ypL.js","./assets/sights-C_iDET9V.js","./assets/sights-tW7RcymC.js","./assets/size-Bmofnjr5.js","./assets/skyline-QoSmqSi2.js","./assets/sources-DYsTNuBW.js","./assets/speak-E45mIAKX.js","./assets/spell-CDA0MbT6.js","./assets/star-CYKczDah.js","./assets/start-0IXr5sUI.js","./assets/start-3AB2NjDe.js","./assets/start-BVzwDKM-.js","./assets/start-BZSaNlVE.js","./assets/start-Bw5DG-Un.js","./assets/start-Ctf5Q137.js","./assets/start-CuqW2isI.js","./assets/start-Dw5AvCoD.js","./assets/start-ljQvOKES.js","./assets/state-Qgf4ZV7f.js","./assets/steps-DRQU7kNP.js","./assets/store-9uGVAAqa.js","./assets/store-BHkTHGIk.js","./assets/store-CbjF_Typ.js","./assets/store-De4AcCkX.js","./assets/story-DNLKaHqh.js","./assets/story-sqW-EDzy.js","./assets/storyWords-CEjR68Dm.js","./assets/style-DaSi9ctf.js","./assets/sunlight-DaK3kwTF.js","./assets/tabs-BtrpVExi.js","./assets/takes-BApDEQRx.js","./assets/time-CLJRPnOy.js","./assets/today-DdARFNZU.js","./assets/tomtom-D7PvCKJk.js","./assets/tourVoice-DKnuQunQ.js","./assets/traffic-Cvv3TZnx.js","./assets/units-D8mQbfCV.js","./assets/useStory-CZjHbj54.js","./assets/voice-BvOA2nQA.js","./assets/water-DxS7LoCz.js","./assets/when-BOebkDEz.js","./assets/wide-R0sSWUea.js","./assets/wind-CfJDhwMD.js","./assets/words-B2_0Ro9b.js","./assets/words-CRbDfsgz.js","./assets/words-Cebdq1r5.js","./assets/words-Cg6XXGt0.js","./assets/words-D2cDu9Ye.js","./assets/words-Favp_RNy.js","./assets/words-H4H_AIGv.js","./assets/words-Sw_C8FUg.js","./assets/words-fiUo8mA4.js","./assets/words-trip-DfuiWaiW.js","./assets/words-xUlzkZ_c.js","./assets/years-CFflazMu.js","./assets/Area-CJhjtERu.css","./assets/Flow-Bb9vOwIS.css","./assets/Minutes-CIw0-k0E.css","./assets/NowLine-CLj2jx-G.css","./assets/Offline-DYlBAMcD.css","./assets/Panel-Dm0UIdSA.css","./assets/Stops-CX9bvouK.css","./assets/StormView-oGEH4zza.css","./assets/act-DsDE-e1K.css","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/card-C4B_DG8P.css","./assets/check-DE1aLBU4.css","./assets/cities-2DmVHliq.css","./assets/curtain-cis7BAzx.css","./assets/door-lsakBcrX.css","./assets/finder-CssRxQ7p.css","./assets/frame-Crb98sO7.css","./assets/gaps-DHH_X28T.css","./assets/groundWorker-CpuqyLbC.js","./assets/hands-Cb8GbeyY.css","./assets/index-Bp8PX4d-.css","./assets/module-Bp-quqI-.css","./assets/module-Bxq9rmww.css","./assets/module-CclqsWQn.css","./assets/module-Cfmg-bkU.css","./assets/module-CsDvr0DW.css","./assets/module-D8twmTlC.css","./assets/module-DYYe86LV.css","./assets/module-DbRvvUC2.css","./assets/open-4PT4zi9r.css","./assets/open-B-8IWHEM.css","./assets/open-Bnv3T-Wh.css","./assets/open-DUW5A7MC.css","./assets/play-Csr3yHbx.css","./assets/power-BFSFwJMu.js","./assets/print-CJ26rmtY.css","./assets/record-B5tXOptr.css","./assets/report-lzr6zF1s.css","./assets/rockWorker-6Z3EkobK.js","./assets/start-B-Hcwpu2.css","./assets/start-BrDiW4_l.css","./assets/style-Dm0eRTlI.css","./assets/style-Y2z1LAnx.css","./assets/styles-C3twws8j.css","./assets/tourVoice-CA3D-NFi.css","./assets/travel-vcMpyiL2.css","./assets/useStory-BEbDyfRf.css","./assets/worker-Cxs-O_s5.js","./assets/worker-Djrjaq4-.js","./assets/worker-DxW_9mfs.js","./assets/worker-pNrkRbZK.js","./about.html","./check.html","./downloads.html","./index.html","./privacy.html","./report.html","./sure.html","./icons/mark.svg","./manifest.webmanifest"];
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

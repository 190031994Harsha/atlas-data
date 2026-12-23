// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "ag7nag";
const FILES = ["./","./assets/index-qNrdxcB4.js","./assets/base-WjHwzvnK.js","./assets/capital-gciVGO64.js","./assets/card-BATsLUIy.js","./assets/card-C3awtufx.js","./assets/changed-DY9IRdco.js","./assets/check-DVYQP7-y.js","./assets/details-C9q7pg-s.js","./assets/follow-DdeR7Zr4.js","./assets/greeting-BMgN2VES.js","./assets/india-BpKvlARr.js","./assets/invest-kARj-Y6O.js","./assets/late-C_m5Om-7.js","./assets/model-BMsPb1Zb.js","./assets/module-1jU0vFG5.js","./assets/module-B8CM2KZD.js","./assets/module-BLeaCzH5.js","./assets/module-B_R7pe4i.js","./assets/module-BwW1TVRe.js","./assets/module-CVANye0V.js","./assets/module-C_Pn1H1s.js","./assets/module-CvT00aVc.js","./assets/module-DRoVcS4j.js","./assets/module-DyboT6IU.js","./assets/page-BmsxhOdt.js","./assets/panel-DCucSRyU.js","./assets/parts-ykG46NnO.js","./assets/pins-DPkY3OmY.js","./assets/press-QtY090o6.js","./assets/sources-BltSSWoL.js","./assets/star-CAMbQ8mo.js","./assets/start-_BwpCE60.js","./assets/state-8FLUqGpI.js","./assets/tabs-BtrpVExi.js","./assets/words-DMPAYWNM.js","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/index-Bp8PX4d-.css","./assets/module-Brd4hhzv.css","./assets/module-C38-yAcx.css","./assets/module-CxWlcpLw.css","./assets/module-D6VbuaBV.css","./assets/module-DFy1HtA7.css","./assets/module-DJe-ehnn.css","./assets/page-h3hls5Da.css","./assets/sources-hZOXzcdK.css","./assets/style-BRhXxWAq.css","./assets/worker-DkVK8kB7.js","./assets/worker-a5iakx2N.js","./assets/worker-xhlURIm-.js","./about.html","./index.html","./privacy.html","./icons/mark.svg","./manifest.webmanifest"];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith('atlas-') && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== location.origin) return;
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
  }
});

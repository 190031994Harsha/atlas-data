// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "1yfngbi";
const FILES = ["./","./assets/index-P3XmpVbq.js","./assets/Panel-B2SD5d8f.js","./assets/base-WjHwzvnK.js","./assets/calc-GsES6LgP.js","./assets/card-DXkBmzTN.js","./assets/card-Dpn5KIUo.js","./assets/feeds-PQ5G8Keg.js","./assets/module-B9G-28Uo.js","./assets/module-BI12r3uz.js","./assets/module-BfaPI3pM.js","./assets/module-CA4XeJ76.js","./assets/module-CC_ukRCE.js","./assets/module-CCcnqm36.js","./assets/module-CdNI2m10.js","./assets/module-D4nAENKV.js","./assets/module-DNNlVNhN.js","./assets/module-DWNWhBil.js","./assets/module-Dx_WMHT0.js","./assets/page-Dx4A0VrB.js","./assets/pick-BWG6TtKC.js","./assets/start-CRqwXS8h.js","./assets/store-DqGy-tQd.js","./assets/time-BftJbHc1.js","./assets/words-CjWGs5iz.js","./assets/Panel-CA3wiU3M.css","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/card-CNu-4YyW.css","./assets/index-Bp8PX4d-.css","./assets/module-BqNBTi3e.css","./assets/module-Brd4hhzv.css","./assets/module-C38-yAcx.css","./assets/module-CxWlcpLw.css","./assets/module-D6VbuaBV.css","./assets/module-DJe-ehnn.css","./assets/page-h3hls5Da.css","./assets/words-Dvjlexlm.css","./assets/worker-DkVK8kB7.js","./assets/worker-a5iakx2N.js","./assets/worker-xhlURIm-.js","./about.html","./index.html","./privacy.html","./icons/mark.svg","./manifest.webmanifest"];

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

// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "1unxrx5";
const FILES = ["./","./assets/index-Bs2O8wnZ.js","./assets/Panel-DExlJG4s.js","./assets/base-WjHwzvnK.js","./assets/card-SuEVUNwG.js","./assets/icons-C4qWZMKU.js","./assets/module-BUhIuHZ8.js","./assets/module-BeCYApsi.js","./assets/module-CU1Yln4w.js","./assets/module-C_bIpqbj.js","./assets/module-D2x3o-B5.js","./assets/module-DxxAyj49.js","./assets/module-HzWDWD91.js","./assets/module-rV5l19EF.js","./assets/module-rj_6OzNm.js","./assets/module-x76rxFCu.js","./assets/page-DWkVnv20.js","./assets/start-DbEeR8wO.js","./assets/start-DrjSE_ff.js","./assets/tourVoice-BJPZjSZt.js","./assets/words-oy0lZ6gY.js","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/icons-hDncF2vT.css","./assets/index-Bp8PX4d-.css","./assets/module-BqNBTi3e.css","./assets/module-Brd4hhzv.css","./assets/module-C38-yAcx.css","./assets/module-CxWlcpLw.css","./assets/module-D6VbuaBV.css","./assets/module-DJe-ehnn.css","./assets/page-h3hls5Da.css","./assets/start-ZXWJywCL.css","./assets/worker-DkVK8kB7.js","./assets/worker-a5iakx2N.js","./assets/worker-xhlURIm-.js","./about.html","./index.html","./privacy.html","./icons/mark.svg","./manifest.webmanifest"];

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

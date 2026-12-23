// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "fujf9p";
const FILES = ["./","./assets/index-C18yizJG.js","./assets/base-QQ2QEPNm.js","./assets/card-CYuOxPzt.js","./assets/icons-CAJXaXnw.js","./assets/module-2BPiIIg6.js","./assets/module-B75luhsG.js","./assets/module-BVj1dHUM.js","./assets/module-C2tw2B2J.js","./assets/module-C5ahmqAa.js","./assets/module-CBI0WUwg.js","./assets/module-CG1bm8zV.js","./assets/module-DGfhxNBp.js","./assets/module-DImupNag.js","./assets/page-HXwCZM9H.js","./assets/start-CZUq0AH9.js","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/icons-CAKOYvZ2.css","./assets/index-Bp8PX4d-.css","./assets/module-BqNBTi3e.css","./assets/module-Brd4hhzv.css","./assets/module-C38-yAcx.css","./assets/module-D6VbuaBV.css","./assets/module-DJe-ehnn.css","./assets/page-h3hls5Da.css","./assets/worker-DkVK8kB7.js","./assets/worker-m99ROr6I.js","./assets/worker-xhlURIm-.js","./about.html","./index.html","./privacy.html","./icons/mark.svg","./manifest.webmanifest"];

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

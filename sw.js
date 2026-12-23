// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "p3sopy";
const FILES = ["./","./assets/index-CoY1gpjH.js","./assets/card-B2XUFutj.js","./assets/icons-ChzQ8Stm.js","./assets/module-BDoeMP1U.js","./assets/module-C9xfzhEu.js","./assets/module-CO6W7RPX.js","./assets/module-CilBTG3S.js","./assets/module-DLJ1h1ub.js","./assets/module-DU5ERtMo.js","./assets/module-FP-nBoWG.js","./assets/module-jFXLTyyp.js","./assets/module-z303HWdm.js","./assets/page-DAZsNlPO.js","./assets/start-DfyNvwWU.js","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/icons-DwRnf2yI.css","./assets/index-Bp8PX4d-.css","./assets/module-BqNBTi3e.css","./assets/module-Brd4hhzv.css","./assets/module-CKveF9Mk.css","./assets/module-CZXa0I-O.css","./assets/module-DJe-ehnn.css","./assets/module-DJodjfEl.css","./assets/page-h3hls5Da.css","./assets/worker-BhaCxpaB.js","./assets/worker-DLQIBppy.js","./assets/worker-DkVK8kB7.js","./about.html","./index.html","./privacy.html","./icons/mark.svg","./manifest.webmanifest"];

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

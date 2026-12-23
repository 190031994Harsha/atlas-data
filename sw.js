// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "1jvgxyn";
const FILES = ["./","./assets/index-ZQFpfsVk.js","./assets/icons-LAHx_RCF.js","./assets/module-3AE6CcG1.js","./assets/module-BMgNrO1z.js","./assets/module-C0p4b0A0.js","./assets/module-C2tw2B2J.js","./assets/module-DIionEeR.js","./assets/module-EvjUdFDc.js","./assets/module-kgjhNMG0.js","./assets/module-v5gMRo5F.js","./assets/module-w8NhuwR_.js","./assets/page-CIRYBv21.js","./assets/start-BZGG1KaK.js","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/icons-hDncF2vT.css","./assets/index-Bp8PX4d-.css","./assets/page-h3hls5Da.css","./assets/worker-BZGVuh8E.js","./assets/worker-DkVK8kB7.js","./about.html","./index.html","./privacy.html","./icons/mark.svg","./manifest.webmanifest"];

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

// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "zkoe3l";
const FILES = ["./","./assets/index-CJ1LBKit.js","./assets/base-WjHwzvnK.js","./assets/card-D_s2QF9S.js","./assets/curtain-Cl66MvoV.js","./assets/icons-CCunTnr-.js","./assets/module-4VrVv5uo.js","./assets/module-BWUXq4i6.js","./assets/module-BZQf809f.js","./assets/module-C0-RIAeq.js","./assets/module-CG5sY6GB.js","./assets/module-CRpe1ViD.js","./assets/module-CcmhE32R.js","./assets/module-DG7ctqWR.js","./assets/module-ZT53G5h8.js","./assets/module-haSWdaEt.js","./assets/page-CZ5HhuCF.js","./assets/pictures-tSAs-rrb.js","./assets/ruler-Rkv9hlej.js","./assets/start-CV64j59R.js","./assets/start-D3iAItFf.js","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/curtain-cis7BAzx.css","./assets/icons-hDncF2vT.css","./assets/index-Bp8PX4d-.css","./assets/module-BqNBTi3e.css","./assets/module-Brd4hhzv.css","./assets/module-C38-yAcx.css","./assets/module-CxWlcpLw.css","./assets/module-D6VbuaBV.css","./assets/module-D8twmTlC.css","./assets/module-DJe-ehnn.css","./assets/page-h3hls5Da.css","./assets/start-DrkCKPZH.css","./assets/worker-DkVK8kB7.js","./assets/worker-a5iakx2N.js","./assets/worker-xhlURIm-.js","./about.html","./index.html","./privacy.html","./icons/mark.svg","./manifest.webmanifest"];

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

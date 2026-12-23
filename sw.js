// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "ttpo8o";
const FILES = ["./","./assets/index-Cn-d4PQo.js","./assets/base-BkiHVydI.js","./assets/card-DrrRzTs6.js","./assets/first-list-EgZFb6ei.js","./assets/gl-CgeChPnT.js","./assets/glb-okQC1u4m.js","./assets/landmarks-BOUHgz76.js","./assets/layer-CtzGhut3.js","./assets/list-H57CDVVL.js","./assets/mesh-3vtF7Xd7.js","./assets/module-2UlnDjTN.js","./assets/module-4WK8TwWW.js","./assets/module-BhOgWh9b.js","./assets/module-Bn4srV0r.js","./assets/module-C3DkpgBF.js","./assets/module-DTfM-dUk.js","./assets/module-DguI3w6n.js","./assets/module-DnAe6kL-.js","./assets/module-X9DR3pA1.js","./assets/module-ocPjU8Wc.js","./assets/page-CU5D9PiP.js","./assets/paint-CXyzbxCP.js","./assets/pins-D2g1eZr9.js","./assets/projects-7BfNsgEs.js","./assets/skyline-BsjgCINE.js","./assets/sources-Cjdm-UUJ.js","./assets/start-CDrTyek5.js","./assets/start-D2ojBZOe.js","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/index-Bp8PX4d-.css","./assets/module-BqNBTi3e.css","./assets/module-Brd4hhzv.css","./assets/module-C38-yAcx.css","./assets/module-CxWlcpLw.css","./assets/module-D6VbuaBV.css","./assets/module-DJe-ehnn.css","./assets/page-h3hls5Da.css","./assets/sources-BDvYB0Br.css","./assets/worker-D36qiEQD.js","./assets/worker-DkVK8kB7.js","./assets/worker-xhlURIm-.js","./about.html","./index.html","./privacy.html","./icons/mark.svg","./manifest.webmanifest"];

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

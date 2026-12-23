// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "knwzf5";
const FILES = ["./","./assets/index-CAOHunku.js","./assets/base-WjHwzvnK.js","./assets/card-BdLzMHcQ.js","./assets/icons-DHcKQGKP.js","./assets/list-CP_LCMWu.js","./assets/module-7cwM486b.js","./assets/module-BmWvuXVh.js","./assets/module-Byjy8WuF.js","./assets/module-C8vLRchx.js","./assets/module-Clh1Ccfv.js","./assets/module-D6euLuc1.js","./assets/module-DwsSWhiW.js","./assets/module-J_Kvhha6.js","./assets/module-Va4Xz8Gt.js","./assets/module-YxnvcwjV.js","./assets/page-CRJ73l7q.js","./assets/start-CBHr9L7f.js","./assets/start-CEIXeCQ_.js","./assets/takes-BApDEQRx.js","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/groundWorker-DcScKvUK.js","./assets/icons-hDncF2vT.css","./assets/index-Bp8PX4d-.css","./assets/module-BqNBTi3e.css","./assets/module-Brd4hhzv.css","./assets/module-C38-yAcx.css","./assets/module-CxWlcpLw.css","./assets/module-D6VbuaBV.css","./assets/module-DJe-ehnn.css","./assets/page-h3hls5Da.css","./assets/start-Bs7WxPVD.css","./assets/worker-DkVK8kB7.js","./assets/worker-a5iakx2N.js","./assets/worker-xhlURIm-.js","./about.html","./index.html","./privacy.html","./icons/mark.svg","./manifest.webmanifest"];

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

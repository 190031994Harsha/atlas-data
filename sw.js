// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "1ftqjfu";
const FILES = ["./","./assets/check-CHJ6Qyjt.js","./assets/index-WIXj0ukS.js","./assets/Copy-F7p6EdNF.js","./assets/Use-D5Z3lzHH.js","./assets/View-CkSCCqFH.js","./assets/Wrong-PpC2ttoI.js","./assets/address-GIOSxF9O.js","./assets/base-WjHwzvnK.js","./assets/card-wH4Iyl6H.js","./assets/embed-CwNszEBY.js","./assets/frame-BtaCBp-a.js","./assets/module-B0IG4bD5.js","./assets/module-BNefbqts.js","./assets/module-Cbj6KmaW.js","./assets/module-D3FW2WIB.js","./assets/module-DEVDsy_U.js","./assets/module-WhHb9A1I.js","./assets/module-j9ohQK3w.js","./assets/module-nab_fSq-.js","./assets/module-uFtjO60R.js","./assets/module-yCKg4yl6.js","./assets/page-BTK43aoX.js","./assets/print-CjPSKrMu.js","./assets/quality-D-xfrcoL.js","./assets/sources-Dn8sccau.js","./assets/start-BxOCFVy8.js","./assets/words-CS-6EoeW.js","./assets/words-LPEF6uWE.js","./assets/words-XfV0oseX.js","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/check-DE1aLBU4.css","./assets/frame-BTK_kW4E.css","./assets/index-Bp8PX4d-.css","./assets/module-BqNBTi3e.css","./assets/module-Brd4hhzv.css","./assets/module-C38-yAcx.css","./assets/module-CxWlcpLw.css","./assets/module-D6VbuaBV.css","./assets/module-DJe-ehnn.css","./assets/open-4PT4zi9r.css","./assets/print-DYO0sB79.css","./assets/words-Dvjlexlm.css","./assets/worker-DkVK8kB7.js","./assets/worker-a5iakx2N.js","./assets/worker-xhlURIm-.js","./about.html","./check.html","./downloads.html","./index.html","./privacy.html","./sure.html","./icons/mark.svg","./manifest.webmanifest"];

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

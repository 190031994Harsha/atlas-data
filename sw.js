// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "1u9yq4n";
const FILES = ["./","./assets/index-rNPYEqYH.js","./assets/Panel-BdRX0mKt.js","./assets/School-srnfWmjC.js","./assets/base-D6F6Tv13.js","./assets/card-ViXbIQT_.js","./assets/curtain-BunpgMa4.js","./assets/files-CWZYmjWZ.js","./assets/list-C_uLO1oX.js","./assets/module-BFwa-bxz.js","./assets/module-BQj4hkts.js","./assets/module-BzOoaoV7.js","./assets/module-C5Ygb1la.js","./assets/module-CJtVh-_F.js","./assets/module-Cq2Jogzb.js","./assets/module-Cu74HAe1.js","./assets/module-D17FW8aL.js","./assets/module-DFx67zvJ.js","./assets/module-Djrp8YsR.js","./assets/module-Ktd6lusk.js","./assets/module-k8DniZjy.js","./assets/page-Bb9vUQBA.js","./assets/pictures-DpChkI2j.js","./assets/ruler-CRvzyR-l.js","./assets/sources-Y0QKIG02.js","./assets/start-B4Zf58FB.js","./assets/start-D_0xkrDI.js","./assets/start-KTXGfM0p.js","./assets/start-izC4DJyu.js","./assets/takes-BApDEQRx.js","./assets/tourVoice-DdWoMCIO.js","./assets/words-TPgYriGm.js","./assets/School-Bf9GjxUC.css","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/curtain-cis7BAzx.css","./assets/groundWorker-CFO47J-h.js","./assets/index-Bp8PX4d-.css","./assets/module-BqNBTi3e.css","./assets/module-Brd4hhzv.css","./assets/module-C38-yAcx.css","./assets/module-CxWlcpLw.css","./assets/module-D6VbuaBV.css","./assets/module-D8twmTlC.css","./assets/module-DJe-ehnn.css","./assets/page-h3hls5Da.css","./assets/sources-C--ENs_0.css","./assets/start-BrDiW4_l.css","./assets/start-CjrvlDHK.css","./assets/start-Deko-grD.css","./assets/tourVoice-CA3D-NFi.css","./assets/worker-D36qiEQD.js","./assets/worker-DkVK8kB7.js","./assets/worker-xhlURIm-.js","./about.html","./index.html","./privacy.html","./icons/mark.svg","./manifest.webmanifest"];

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

// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "x8v9br";
const FILES = ["./","./assets/index-BSKB4lA9.js","./assets/Card-BhPytRDr.js","./assets/NowLine-B1IMqGOH.js","./assets/Panel-DYqzE0Nd.js","./assets/Panel-KZUS7vag.js","./assets/base-WjHwzvnK.js","./assets/bits-CTakNu8y.js","./assets/card-DBujEu2a.js","./assets/data-qF8gB9Hh.js","./assets/feeds-D2OHSE_o.js","./assets/finder-Bo3W_Hxj.js","./assets/module-BfcNmQIM.js","./assets/module-BodHpN9P.js","./assets/module-CLlzsdJH.js","./assets/module-CUWHZvd2.js","./assets/module-DwChgzOo.js","./assets/module-DxqpalJ5.js","./assets/module-DzjaHa_i.js","./assets/module-GqCCoQ6w.js","./assets/module-V4nj0XQ5.js","./assets/module-ixxUr8du.js","./assets/module-wn8sGCYh.js","./assets/page-BbOvjWPt.js","./assets/start-CAe1Cz-9.js","./assets/start-CYDwHAN-.js","./assets/store-HGI6_bvJ.js","./assets/today-DAzzg-h3.js","./assets/words-ByVGcX-R.js","./assets/words-UgorSUTD.js","./assets/Panel-BaVuSM-p.css","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/finder-Dlndh7ai.css","./assets/index-Bp8PX4d-.css","./assets/module-1LdpjtYK.css","./assets/module-BHxXJ_U_.css","./assets/module-BqNBTi3e.css","./assets/module-Brd4hhzv.css","./assets/module-CFz_b7Ih.css","./assets/module-CxWlcpLw.css","./assets/page-h3hls5Da.css","./assets/words-Dvjlexlm.css","./assets/worker-DkVK8kB7.js","./assets/worker-a5iakx2N.js","./assets/worker-xhlURIm-.js","./about.html","./index.html","./privacy.html","./icons/mark.svg","./manifest.webmanifest"];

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

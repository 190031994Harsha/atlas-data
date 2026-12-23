// Offline shell: keeps the app itself, never map tiles, data or live feeds. The build fills in version and file list.
const CACHE = 'atlas-' + "hnipu1";
const FILES = ["./","./assets/index-CD0dgkSI.js","./assets/CardStory-COrWM1yP.js","./assets/Panel-CjuJOQs9.js","./assets/base-WjHwzvnK.js","./assets/card-BupzhHfE.js","./assets/film-Ce9bYmen.js","./assets/module-B-z-kchN.js","./assets/module-B8iR_RB1.js","./assets/module-BAlf2weg.js","./assets/module-Bs02Vjyc.js","./assets/module-Bw3IQNSf.js","./assets/module-CW3NRCJp.js","./assets/module-CYVy-DWd.js","./assets/module-Cbo6Gj9w.js","./assets/module-D_C7oIBN.js","./assets/module-DmVj8RiC.js","./assets/page-C3l89BTJ.js","./assets/start-C5Utb9Kf.js","./assets/story-BKm9YdPp.js","./assets/story-CeZemw3v.js","./assets/time-m3wNrRph.js","./assets/units-uhyEB6cs.js","./assets/useStory-D8JmnSrK.js","./assets/words-B0VYwRwZ.js","./assets/words-CS-6EoeW.js","./assets/anek-latin-DIELiJej.woff2","./assets/anek-telugu-bold-VkXZt0Xj.woff2","./assets/anek-telugu-regular-B9mpmNYt.woff2","./assets/index-Bp8PX4d-.css","./assets/module-BqNBTi3e.css","./assets/module-Brd4hhzv.css","./assets/module-C38-yAcx.css","./assets/module-CxWlcpLw.css","./assets/module-D6VbuaBV.css","./assets/module-DJe-ehnn.css","./assets/page-h3hls5Da.css","./assets/useStory-DIZdQLRY.css","./assets/words-Dvjlexlm.css","./assets/worker-DkVK8kB7.js","./assets/worker-a5iakx2N.js","./assets/worker-xhlURIm-.js","./about.html","./index.html","./privacy.html","./icons/mark.svg","./manifest.webmanifest"];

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

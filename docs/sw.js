// sw.js - keeps a copy of Overhead on the phone (built by build_ui.py, version d42af3fae79f)
const CACHE = 'planets-d42af3fae79f';
const LIB = 'https://cdn.jsdelivr.net/npm/astronomy-engine@2.1.19/astronomy.browser.min.js';
const SHELL = ['./', './index.html', './updates.html', './manifest.webmanifest', './icons/icon.svg', './icons/icon-192.png',
               './icons/icon-512.png', './icons/icon-maskable-512.png', './icons/apple-touch-icon.png', './icons/favicon-32.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(async c => {
    await c.addAll(SHELL);
    try { await c.add(new Request(LIB, { mode: 'cors', credentials: 'omit' })); } catch (err) { /* saved later */ }
  }));
  self.skipWaiting();
});

self.addEventListener('activate', e => {                 // remove older copies
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k.startsWith('planets-') && k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (req.mode === 'navigate' && url.origin === location.origin) {
    // pages: try the internet first (so updates show up), use the saved copy when offline
    e.respondWith(fetch(req).then(res => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
      return res;
    }).catch(() => caches.match(req, { ignoreSearch: true }).then(hit => hit || caches.match('./index.html'))));
    return;
  }
  if (url.origin === location.origin || req.url === LIB) {
    // icons and the astronomy library: use the saved copy, fetch and save it if missing
    e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
      return res;
    })));
  }
  // weather and place names always come live from the internet
});

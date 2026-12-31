// Career Navigator service worker: installable app + offline shell. API calls are never cached.
const CACHE = 'cn-shell-v2'
const SHELL = ['/', '/logo.png', '/manifest.json']
self.addEventListener('install', (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())) })
self.addEventListener('activate', (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())) })
self.addEventListener('fetch', (e) => {
  const req = e.request, url = new URL(req.url)
  if (req.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) return
  if (req.mode === 'navigate') { e.respondWith(fetch(req).catch(() => caches.match('/'))); return }
  if (url.pathname.startsWith('/assets/')) {
    e.respondWith(fetch(req).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)) }
      return res
    }).catch(() => caches.match(req)))
    return
  }
  e.respondWith(caches.match(req).then((hit) => hit || fetch(req)))
})

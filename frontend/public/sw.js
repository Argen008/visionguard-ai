/* VisionGuard AI — static shell service worker.
 * Caches only public UI assets. Never caches /api/*, auth tokens, snapshots, or clips.
 */
const CACHE_NAME = 'visionguard-shell-v1'
const SHELL_URLS = [
  '/',
  '/index.html',
  '/manifest.webmanifest',
  '/favicon.svg',
  '/icons/icon.svg',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/apple-touch-icon.png',
]

function isApiRequest(url) {
  return url.pathname === '/api' || url.pathname.startsWith('/api/')
}

function isPrivateMedia(url) {
  return url.pathname.includes('/media') || url.pathname.includes('/snapshots') || url.pathname.includes('/clips')
}

function isStaticShell(url) {
  if (url.origin !== self.location.origin) return false
  if (isApiRequest(url) || isPrivateMedia(url)) return false
  if (SHELL_URLS.includes(url.pathname)) return true
  if (url.pathname.startsWith('/icons/')) return true
  if (url.pathname.startsWith('/assets/')) return true
  return url.pathname === '/sw.js' || url.pathname === '/favicon.svg'
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_URLS)).then(() => self.skipWaiting()),
  )
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key)))).then(() => self.clients.claim()),
  )
})

self.addEventListener('fetch', (event) => {
  const request = event.request
  if (request.method !== 'GET') return

  const url = new URL(request.url)
  if (isApiRequest(url) || isPrivateMedia(url)) return
  if (request.headers.has('Authorization')) return
  if (!isStaticShell(url) && request.mode !== 'navigate') return

  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((response) => response)
        .catch(() => caches.match('/index.html').then((cached) => cached || caches.match('/'))),
    )
    return
  }

  event.respondWith(
    caches.match(request).then((cached) => {
      const fetched = fetch(request)
        .then((response) => {
          if (response.ok && isStaticShell(url)) {
            const copy = response.clone()
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy))
          }
          return response
        })
        .catch(() => cached)
      return cached || fetched
    }),
  )
})

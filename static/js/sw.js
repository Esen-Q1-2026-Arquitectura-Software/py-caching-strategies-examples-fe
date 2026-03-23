/**
 * Service Worker — Flask Frontend Caching Demo (Strategy 1.3)
 *
 * Implements three core strategies:
 *   - Cache First          → /api/demo/sw-static  (static config)
 *   - Network First        → /api/demo/sw-data     (live inventory)
 *   - Stale-While-Revalidate → /api/demo/sw-swr    (news feed)
 *
 * All other routes pass through to the network unchanged.
 *
 * References:
 *   https://www.w3.org/TR/service-workers/
 *   https://developer.chrome.com/docs/workbox/caching-strategies-overview/
 */

const CACHE_NAME = 'flask-demo-sw-v1';

// ── Install: skip waiting so the new SW activates immediately ─────────────
self.addEventListener('install', event => {
  console.log('[SW] Installing → cache:', CACHE_NAME);
  self.skipWaiting(); // activate immediately without waiting for old clients to close
});

// ── Activate: delete old caches, claim all open clients ──────────────────
self.addEventListener('activate', event => {
  console.log('[SW] Activating...');
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(
        keys
          .filter(k => k !== CACHE_NAME)
          .map(k => {
            console.log('[SW] Deleting old cache:', k);
            return caches.delete(k);
          })
      ))
      .then(() => self.clients.claim()) // take control of all open pages
  );
});

// ── Fetch: route each request to the appropriate strategy ─────────────────
self.addEventListener('fetch', event => {
  const { pathname } = new URL(event.request.url);

  if (pathname === '/api/demo/sw-static') {
    // Cache First: serve from cache; only go to network on a miss
    event.respondWith(cacheFirst(event.request));
    return;
  }

  if (pathname === '/api/demo/sw-data') {
    // Network First: try network; fall back to cache when offline
    event.respondWith(networkFirst(event.request));
    return;
  }

  if (pathname === '/api/demo/sw-swr') {
    // Stale-While-Revalidate: serve stale instantly; refresh cache in background
    event.respondWith(staleWhileRevalidate(event.request));
    return;
  }

  // All other requests: pass straight through — no SW interference
});

// ── Strategy: Cache First ─────────────────────────────────────────────────
async function cacheFirst(request) {
  const cache  = await caches.open(CACHE_NAME);
  const cached = await cache.match(request);

  if (cached) {
    console.log('[SW] Cache First: HIT', request.url);
    return buildResponse(cached, 'CACHE_HIT');
  }

  console.log('[SW] Cache First: MISS — fetching from network', request.url);
  const response = await fetch(request);
  if (response.ok) {
    await cache.put(request, response.clone());
  }
  return buildResponse(response, 'CACHE_MISS');
}

// ── Strategy: Network First ───────────────────────────────────────────────
async function networkFirst(request) {
  const cache = await caches.open(CACHE_NAME);

  try {
    console.log('[SW] Network First: requesting network', request.url);
    const response = await fetch(request);
    if (response.ok) {
      await cache.put(request, response.clone());
    }
    return buildResponse(response, 'NETWORK');
  } catch (err) {
    console.warn('[SW] Network First: network failed — falling back to cache', err.message);
    const cached = await cache.match(request);
    if (cached) return buildResponse(cached, 'CACHE_FALLBACK');
    throw err; // nothing in cache either
  }
}

// ── Strategy: Stale-While-Revalidate ─────────────────────────────────────
async function staleWhileRevalidate(request) {
  const cache = await caches.open(CACHE_NAME);
  const cached = await cache.match(request);

  // Always kick off a network fetch to refresh the cache in the background
  const networkPromise = fetch(request).then(response => {
    if (response.ok) {
      cache.put(request, response.clone());
      console.log('[SW] SWR: background cache updated', request.url);
    }
    return response;
  });

  if (cached) {
    console.log('[SW] SWR: serving stale immediately, updating in background', request.url);
    return buildResponse(cached, 'STALE');
  }

  // Nothing cached yet — wait for the network
  console.log('[SW] SWR: no cache yet — waiting for network', request.url);
  const response = await networkPromise;
  return buildResponse(response, 'NETWORK');
}

// ── Helper: reconstruct response with X-SW-Cache-Status header ───────────
async function buildResponse(response, status) {
  // Read body once, then recreate the response with an extra header
  const body = await response.arrayBuffer();
  const headers = new Headers();
  response.headers.forEach((value, key) => headers.set(key, value));
  headers.set('X-SW-Cache-Status', status);

  return new Response(body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}

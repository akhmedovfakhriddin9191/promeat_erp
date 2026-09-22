// PROMEAT ERP - Service Worker for Android PWA
const CACHE_NAME = 'promeat-erp-v2.0';
const STATIC_ASSETS = [
    '/',
    '/index.html',
    '/css/style.css',
    '/js/app.js',
    '/manifest.json',
    '/img/promeat_logo.png',
    '/img/icon-192.png',
    '/img/icon-512.png',
    '/img/icon-maskable-512.png'
];

// O'rnatish bosqichi
self.addEventListener('install', (event) => {
    event.waitUntil(
        caches.open(CACHE_NAME).then((cache) => {
            console.log('[ServiceWorker] Kesh ochildi va statik fayllar saqlanmoqda');
            return cache.addAll(STATIC_ASSETS).catch((err) => {
                console.warn('[ServiceWorker] Ba\'zi fayllar keshlanmadi:', err);
            });
        })
    );
    self.skipWaiting();
});

// Faollashtirish bosqichi (eski keshlarni tozalash)
self.addEventListener('activate', (event) => {
    event.waitUntil(
        caches.keys().then((keyList) => {
            return Promise.all(
                keyList.map((key) => {
                    if (key !== CACHE_NAME) {
                        console.log('[ServiceWorker] Eski kesh o\'chirildi:', key);
                        return caches.delete(key);
                    }
                })
            );
        })
    );
    self.clients.claim();
});

// So'rovlarni tutib olish (Fetch)
self.addEventListener('fetch', (event) => {
    const url = new URL(event.request.url);

    // API so'rovlari uchun: Network-First (tarmoqdan olish, muvaffaqiyatsiz bo'lsa keshdan)
    if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/downloads/')) {
        event.respondWith(
            fetch(event.request).catch(() => {
                return caches.match(event.request);
            })
        );
        return;
    }

    // Statik resurslar uchun: Stale-While-Revalidate yoki Cache-First
    event.respondWith(
        caches.match(event.request).then((cachedResponse) => {
            if (cachedResponse) {
                // Fonda keshni yangilab qo'yamiz
                fetch(event.request).then((networkResponse) => {
                    if (networkResponse && networkResponse.status === 200) {
                        caches.open(CACHE_NAME).then((cache) => {
                            cache.put(event.request, networkResponse);
                        });
                    }
                }).catch(() => {});
                return cachedResponse;
            }

            return fetch(event.request).then((response) => {
                if (!response || response.status !== 200 || response.type !== 'basic') {
                    return response;
                }
                const responseToCache = response.clone();
                caches.open(CACHE_NAME).then((cache) => {
                    cache.put(event.request, responseToCache);
                });
                return response;
            });
        })
    );
});

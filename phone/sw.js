// Lets the phone install Scarlett as an app and open her screen instantly. Conversations always go live to the PC (never cached).
const CACHE = "scarlett-v10";
const SHELL = ["/", "/style.css", "/app.js", "/avatar.js", "/creator.html", "/creator.js", "/creator.css", "/avatar3d.js", "/vendor/three-avatar.js", "/skin/button.png", "/skin/slider_track.png", "/skin/slider_fill.png", "/skin/slider_knob.png", "/manifest.webmanifest", "/icon-192.png", "/fonts/CourierPrime-Bold.ttf"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).catch(() => {})); self.skipWaiting(); });
self.addEventListener("activate", (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))); self.clients.claim(); });
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.pathname.startsWith("/api/")) return;          // the API always goes to the PC
  e.respondWith(fetch(e.request).then((r) => { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); return r; })
                                 .catch(() => caches.match(e.request, { ignoreSearch: true })));
});

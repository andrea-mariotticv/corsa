/* Rete per prima, cache come rete di sicurezza: l'app si apre anche senza campo. */
const V = "corsa-v8";
const SHELL = ["./", "./index.html", "./manifest.webmanifest", "./notifica.json", "./statistiche.json",
               "./icona-32.png", "./icona-180.png", "./icona-192.png", "./icona-512.png"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(caches.keys()
    .then(k => Promise.all(k.filter(x => x !== V).map(x => caches.delete(x))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;
  e.respondWith(
    fetch(e.request)
      .then(r => { const copia = r.clone(); caches.open(V).then(c => c.put(e.request, copia)); return r; })
      .catch(() => caches.match(e.request).then(m => m || caches.match("./index.html")))
  );
});

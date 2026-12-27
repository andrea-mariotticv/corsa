/* Rete per prima, cache come rete di sicurezza: l'app si apre anche senza campo.
   La versione arriva dalla pagina (sw.js?v=...): a ogni pubblicazione basta alzare VERSIONE in index.html. */
const V = new URL(location).searchParams.get("v") || "corsa";
const SHELL = ["./", "./index.html", "./manifest.webmanifest", "./notifica.json", "./statistiche.json",
               "./icona-32.png", "./icona-180.png", "./icona-192.png", "./icona-512.png"];

self.addEventListener("install", e => {
  // "reload": i file arrivano dal server, non dalla copia che il browser tiene per 10 minuti
  e.waitUntil(caches.open(V)
    .then(c => c.addAll(SHELL.map(u => new Request(u, {cache: "reload"}))))
    .then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(caches.keys()
    .then(k => Promise.all(k.filter(x => x !== V).map(x => caches.delete(x))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", e => {
  const q = e.request;
  if (q.method !== "GET") return;
  const mio = new URL(q.url).origin === location.origin;
  // I file dell'app li chiede sempre al server ("no-cache": se non sono cambiati la risposta e'
  // immediata). Le pagine passano cosi' come sono: alcuni browser non accettano opzioni su una
  // navigazione. Alla pagina ci pensa index.html, che controlla da se' se e' l'ultima versione.
  const rete = mio && q.mode !== "navigate" ? fetch(q, {cache: "no-cache"}) : fetch(q);
  e.respondWith(rete
    .then(r => { if (mio && r.ok) { const copia = r.clone(); caches.open(V).then(c => c.put(q, copia)); } return r; })
    .catch(() => caches.match(q).then(m => m || caches.match("./index.html"))));
});

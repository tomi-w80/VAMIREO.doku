/*
 * VAMIREO Service Worker – macht die Anwendung installierbar (PWA).
 *
 * Datenschutz: Es werden AUSSCHLIESSLICH statische Programmdateien zwischengespeichert
 * (Oberfläche, Symbole). Anfragen an /api/ – also alle Klientendaten, Dokumentationen,
 * Dateien und Anmeldedaten – gehen immer direkt an den Server und werden nie gespeichert.
 * Ohne Verbindung lädt die Oberfläche aus diesem Zwischenspeicher; nutzbar ist dann nur die
 * Schnelldokumentation (ADR 0007). Deren Daten liegen verschlüsselt in der Browser-Datenbank,
 * nicht in diesem Zwischenspeicher.
 */
const CACHE = "vamireo-shell-v3";
const SHELL = ["/", "/theme.js", "/favicon.png", "/icon-192.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  // Nur eigene GET-Anfragen; die API wird nie angefasst.
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) return;

  if (request.mode === "navigate") {
    // Seite immer frisch vom Server; nur ohne Verbindung die gespeicherte Hülle zeigen.
    event.respondWith(
      fetch(request)
        .then((response) => {
          const copy = response.clone();
          caches.open(CACHE).then((cache) => cache.put("/", copy));
          return response;
        })
        .catch(() => caches.match("/")),
    );
    return;
  }

  if (url.pathname.startsWith("/assets/")) {
    // Vite-Dateien tragen einen Inhalts-Hash im Namen und ändern sich nie.
    event.respondWith(
      caches.match(request).then(
        (hit) =>
          hit ||
          fetch(request).then((response) => {
            if (response.ok) {
              const copy = response.clone();
              caches.open(CACHE).then((cache) => cache.put(request, copy));
            }
            return response;
          }),
      ),
    );
  }
});

// Die Seite meldet nach dem Laden ihre Programmdateien, damit die App schon nach dem ersten
// Besuch ohne Verbindung startet (beim allerersten Laden ist der Service Worker noch nicht aktiv).
self.addEventListener("message", (event) => {
  const data = event.data;
  if (!data || data.type !== "cache-assets" || !Array.isArray(data.urls)) return;
  const urls = data.urls.filter((u) => {
    try {
      const url = new URL(u, self.location.origin);
      return url.origin === self.location.origin && url.pathname.startsWith("/assets/");
    } catch {
      return false;
    }
  });
  event.waitUntil(
    caches.open(CACHE).then((cache) =>
      Promise.all(
        urls.map((u) =>
          cache.match(u).then((hit) => hit || cache.add(u).catch(() => undefined)),
        ),
      ),
    ),
  );
});

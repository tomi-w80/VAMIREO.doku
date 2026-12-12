import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { Imprint, legalPageFor } from "./components/Imprint";
import "./styles.css";
import { initTheme } from "./theme";

initTheme();

// Impressum und Datenschutzerklärung ohne Anmeldung (eigene Adressen)
const legal = legalPageFor(window.location.pathname);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {legal ? <Imprint kind={legal} /> : <App />}
  </StrictMode>,
);

// Installierbare Web-App (PWA): Service Worker nur im fertigen Build und nur über HTTPS/localhost.
if (import.meta.env.PROD && "serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      // Ohne Service Worker läuft die Anwendung normal weiter – nur nicht installierbar.
    });
    // Geladene Programmdateien melden, damit die App ab sofort auch ohne Verbindung startet
    void navigator.serviceWorker.ready.then((registration) => {
      const urls = performance
        .getEntriesByType("resource")
        .map((entry) => entry.name)
        .filter((name) => new URL(name).pathname.startsWith("/assets/"));
      registration.active?.postMessage({ type: "cache-assets", urls });
    });
  });
}

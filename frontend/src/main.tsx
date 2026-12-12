import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { Imprint, legalPageFor } from "./components/Imprint";
import { HandbookStandalone } from "./help/HandbookStandalone";
import "./styles.css";
import { initTheme } from "./theme";

initTheme();

// Impressum und Datenschutzerklärung ohne Anmeldung (eigene Adressen)
const path = window.location.pathname.replace(/\/$/, "");
const legal = legalPageFor(path);
const section = decodeURIComponent(window.location.hash.slice(1)) || undefined;

function page() {
  if (legal) return <Imprint kind={legal} />;
  // Benutzerhandbuch ohne Anmeldung (Nr. 49), Administrationshandbuch nur angemeldet (TA-H09)
  if (path === "/handbuch") return <HandbookStandalone />;
  if (path === "/handbuch/administration") return <App initialView={{ name: "handbook", book: "admin", section }} />;
  return <App />;
}

createRoot(document.getElementById("root")!).render(<StrictMode>{page()}</StrictMode>);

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

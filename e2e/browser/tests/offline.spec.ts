import { expect, test } from "@playwright/test";
import { ANNA, pruefeBarrierefreiheit } from "../hilfen";

/*
 * Offline-Schnelldokumentation auf dem Telefon (HL-412, ADR 0007, Nr. 71 c):
 * mit Verbindung öffnen, Verbindung trennen, neu laden, Notiz schreiben, Verbindung wieder
 * herstellen – die Notiz wird übertragen. Nur synthetische Texte.
 */
test.use({ storageState: ANNA });

test("Schnelldokumentation ohne Verbindung und Übertragung danach", async ({ page, context }) => {
  await page.goto("/");
  await page.locator("#sidebar").waitFor({ state: "attached" });
  // Übersicht geladen: eigene Klienten sind verschlüsselt auf dem Gerät gemerkt
  await page.waitForLoadState("networkidle");
  // Service Worker steuert die Seite und hat die Programmdateien gespeichert
  await page.waitForFunction(() => navigator.serviceWorker?.controller !== null, undefined, { timeout: 15_000 });
  await expect
    .poll(async () =>
      page.evaluate(async () => {
        const keys = await caches.keys();
        const cache = await caches.open(keys.find((k) => k.startsWith("vamireo-doku-"))!);
        return (await cache.keys()).filter((r) => new URL(r.url).pathname.startsWith("/assets/")).length;
      }),
    )
    .toBeGreaterThan(0);

  await context.setOffline(true);
  await page.reload();
  await expect(page.getByRole("heading", { name: "Keine Verbindung zum Server" })).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "Offline" })).toBeVisible();
  await pruefeBarrierefreiheit(page, "Schnelldokumentation offline");

  // Ohne Verbindung keine Daten vom Server – nur die verschlüsselt gemerkten eigenen Klienten
  const auswahl = page.getByLabel("Klient");
  const meyer = auswahl.locator("option", { hasText: "Meyer" }).first();
  await auswahl.selectOption((await meyer.getAttribute("value"))!);
  const text = `E2E: Kurznotiz ohne Verbindung (synthetisch) ${Date.now()}`;
  await page.getByLabel("Kurznotiz").fill(text);
  await page.getByRole("button", { name: "Auf dem Gerät speichern" }).click();
  await expect(page.getByText(/die Notiz ist auf diesem Gerät gespeichert/)).toBeVisible();

  // Mit Verbindung meldet sich die App von selbst wieder an und überträgt den Ausgang
  await context.setOffline(false);
  await page.locator("#sidebar").waitFor({ state: "attached", timeout: 15_000 });
  // Die Übertragung läuft im Hintergrund: Die Notiz steht danach als Entwurf auf dem Server
  await expect
    .poll(
      async () => {
        const antwort = await page.request.get("/api/documentations?status=draft&limit=50");
        return (await antwort.text()).includes(text);
      },
      { timeout: 20_000 },
    )
    .toBe(true);
});

test("ohne Verbindung bleibt die API unerreichbar (keine gespeicherten Antworten)", async ({ page, context }) => {
  await page.goto("/");
  await page.locator("#sidebar").waitFor({ state: "attached" });
  await page.waitForFunction(() => navigator.serviceWorker?.controller !== null);
  await context.setOffline(true);
  const ergebnis = await page.evaluate(async () => {
    try {
      const r = await fetch("/api/auth/me", { credentials: "include" });
      return `Antwort ${r.status}`;
    } catch {
      return "keine Antwort";
    }
  });
  expect(ergebnis).toBe("keine Antwort");
  await context.setOffline(false);
});

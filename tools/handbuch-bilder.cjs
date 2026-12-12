/*
 * Bildschirmfotos für das Handbuch von VAMIREO.doku (backend/app/handbook/bilder/).
 *
 * Nur mit SYNTHETISCHEN Demodaten verwenden (CLAUDE.md). Die passenden Daten legen
 * `python -m app.cli seed-demo` und tools/handbuch_demodaten.py in einer leeren Datenbank an:
 *
 *   cd backend && alembic upgrade head && python -m app.cli seed-demo \
 *     && python ../tools/handbuch_demodaten.py
 *   node tools/handbuch-bilder.cjs [http://127.0.0.1:8090] [Zielordner]
 *
 * Benötigt Playwright mit Chromium. Fotos im hellen Design, 1280 × 800.
 */
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://127.0.0.1:8090";
const OUT = process.argv[3] || path.join(__dirname, "..", "backend", "app", "handbook", "bilder");
const PW = process.env.DEMO_PASSWORD || "Demo-Passwort-2026";
/** Nur diese Bilder neu aufnehmen (durch Komma getrennt), z. B. DEMO_ONLY=benutzer,mailversand */
const ONLY = (process.env.DEMO_ONLY || "").split(",").filter(Boolean);

async function page(browser, opts = {}) {
  const ctx = await browser.newContext({
    viewport: { width: 1280, height: 800 },
    deviceScaleFactor: 1.25,
    locale: "de-DE",
    colorScheme: "light",
    ...opts,
  });
  const p = await ctx.newPage();
  p.setDefaultTimeout(10000);
  p.on("dialog", (d) => d.accept());
  return p;
}
async function login(p, user) {
  await p.goto(BASE);
  await p.getByLabel("Benutzername").fill(user);
  await p.getByLabel("Passwort").fill(PW);
  await p.getByRole("button", { name: "Anmelden" }).click();
  await p.locator("#sidebar").waitFor();
  await p.waitForTimeout(1200);
}
async function nav(p, name, group) {
  const s = p.locator("#sidebar");
  if (group) {
    const g = s.getByRole("button", { name: group, exact: true });
    if ((await g.getAttribute("aria-expanded")) !== "true") await g.click();
  }
  await s.getByRole("button", { name, exact: true }).click();
  await p.waitForTimeout(900);
}
/** Freigegebenen Fertigungsauftrag zu einem Artikel öffnen */
async function shot(p, name) {
  await p.waitForTimeout(400);
  await p.screenshot({ path: path.join(OUT, `${name}.jpg`), type: "jpeg", quality: 80 });
  console.log("Bild", name);
}
async function step(label, fn) {
  if (ONLY.length && !ONLY.includes(label)) return;
  try {
    await fn();
  } catch (e) {
    console.log("FEHLER", label, String(e).split("\n")[0]);
  }
}

(async () => {
  // LANG: deutsche Datumsfelder (TT.MM.JJJJ) in Chromium
  const b = await chromium.launch({ args: ["--lang=de-DE"], env: { ...process.env, LANG: "de_DE.UTF-8" } });
  let p = await page(b);
  await step("anmeldung", async () => {
    await p.goto(BASE);
    await p.getByLabel("Benutzername").waitFor();
    await shot(p, "anmeldung");
  });
  await p.context().close();

  p = await page(b);
  await login(p, "anna.beispiel");
  await step("doku-uebersicht", () => shot(p, "doku-uebersicht"));
  await step("meine-klienten", async () => {
    await nav(p, "Meine Klienten");
    await shot(p, "meine-klienten");
  });
  await step("klientenakte", async () => {
    await p.getByRole("button", { name: /Meyer/ }).first().click();
    await p.getByRole("tab", { name: "Überblick" }).waitFor();
    await shot(p, "klientenakte");
  });
  await step("dokumentation-neu", async () => {
    await nav(p, "Neue Dokumentation");
    await p.locator("#d-search").fill("Meyer");
    await p.waitForTimeout(500);
    await p.locator(".candidate-list button", { hasText: "Meyer" }).first().click();
    await p.locator("#d-action_taken").fill("Gemeinsames Einkaufstraining im Supermarkt (synthetisches Beispiel).");
    await shot(p, "dokumentation-neu");
  });
  await step("dokumentation-ansicht", async () => {
    await nav(p, "Dokumentationen");
    await p.locator(".doc-card", { has: p.locator(".status-badge--final") }).first().click();
    await p.waitForTimeout(900);
    await shot(p, "dokumentation-ansicht");
  });
  await p.context().close();

  p = await page(b);
  await login(p, "demo.admin");
  await step("benutzer", async () => {
    await p.getByRole("tab", { name: /sys/ }).click();
    await nav(p, "Benutzer", "Organisation & Benutzer");
    await shot(p, "benutzer");
  });
  await step("mailversand", async () => {
    await nav(p, "E-Mail-Versand", "Organisation & Benutzer");
    await p.getByRole("table").waitFor();
    await shot(p, "mailversand");
  });
  await p.context().close();
  await b.close();
})();

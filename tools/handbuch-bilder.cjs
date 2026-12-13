/*
 * Bildschirmfotos für das Handbuch von VAMIREO.doku (docs/bilder/).
 *
 * Nur mit SYNTHETISCHEN Demodaten verwenden (CLAUDE.md). Die passenden Daten legen
 * `python -m app.cli seed-demo` und tools/handbuch_demodaten.py in einer leeren Datenbank an:
 *
 *   cd backend && alembic upgrade head && python -m app.cli seed-demo \
 *     && python ../tools/handbuch_demodaten.py
 *   node tools/handbuch-bilder.cjs [http://127.0.0.1:8090] [Zielordner]
 *
 * Benötigt Playwright mit Chromium. Fotos im hellen Design, 1280 × 800.
 *
 * demo.admin richtet dabei die Zwei-Faktor-Anmeldung ein (HL-401); den Code berechnet das Skript
 * selbst aus dem angezeigten Demo-Schlüssel. Deshalb nur gegen eine frisch angelegte Datenbank.
 *
 * Bilder der Windows-Anmeldung (HL-403): API mit LH_LDAP=ad und LH_KERBEROS_KEYTAB starten
 * (tools/handbuch_demodaten.py legt dort eine synthetische Keytab an). Der Schritt
 * „windows-anmeldung“ schaltet sie in Sys ein, danach zeigt „anmeldung-windows“ die Anmeldeseite.
 */
const { chromium } = require("playwright");
const crypto = require("crypto");
const path = require("path");

const BASE = process.argv[2] || "http://127.0.0.1:8090";
const OUT = process.argv[3] || path.join(__dirname, "..", "docs", "bilder");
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
  await p.getByRole("button", { name: "Anmelden", exact: true }).click();
  await p.locator("#sidebar").waitFor();
  await p.waitForTimeout(1200);
}
/** TOTP nach RFC 6238 (SHA-1, 6 Stellen, 30 s) – nur für den Demo-Schlüssel dieses Skripts. */
function totp(secret, offset = 0) {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let bits = "";
  for (const c of secret.replace(/[\s=]/g, "").toUpperCase()) bits += alphabet.indexOf(c).toString(2).padStart(5, "0");
  const key = Buffer.from(bits.match(/.{8}/g).map((b) => parseInt(b, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000) + offset));
  const h = crypto.createHmac("sha1", key).update(counter).digest();
  const o = h[h.length - 1] & 15;
  return String((h.readUInt32BE(o) & 0x7fffffff) % 1000000).padStart(6, "0");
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
    // Feld verlassen und so scrollen, dass die feste Aktionsleiste kein Eingabefeld verdeckt.
    await p.locator("#d-action_taken").blur();
    await p.getByText("Leistungsdatum", { exact: true }).first().evaluate((el) => el.scrollIntoView({ block: "start" }));
    await p.evaluate(() => window.scrollBy(0, -24));
    await shot(p, "dokumentation-neu");
  });
  await step("dokumentation-ansicht", async () => {
    await nav(p, "Dokumentationen");
    await p.locator(".doc-card", { has: p.locator(".status-badge--final") }).first().click();
    await p.waitForTimeout(900);
    await shot(p, "dokumentation-ansicht");
  });
  await step("handbuch", async () => {
    const s = p.locator("#sidebar");
    if (!(await s.getByRole("button", { name: "Info", exact: true }).isVisible())) await s.getByRole("tab", { name: "sys" }).click();
    await nav(p, "Benutzerhandbuch", "Info");
    await p.getByRole("heading", { level: 1, name: /Benutzerhandbuch/ }).waitFor();
    await shot(p, "handbuch");
  });
  await p.context().close();

  // Systemadministration: erste Anmeldung mit Pflicht-Einrichtung der Zwei-Faktor-Anmeldung
  p = await page(b);
  await p.goto(BASE);
  await p.getByLabel("Benutzername").fill("demo.admin");
  await p.getByLabel("Passwort").fill(PW);
  await p.getByRole("button", { name: "Anmelden", exact: true }).click();
  await p.getByRole("button", { name: "Einrichtung starten" }).click();
  await p.locator(".mfa-qr").waitFor();
  const secret = (await p.locator(".mfa-secret").textContent()).replace(/\s/g, "");
  await step("zwei-faktor-einrichten", () => shot(p, "zwei-faktor-einrichten"));
  await p.getByLabel("Sechsstelliger Code aus der App").fill(totp(secret));
  await p.getByRole("button", { name: "Code bestätigen" }).click();
  await p.locator(".mfa-code-list").waitFor();
  await step("wiederherstellungscodes", () => shot(p, "wiederherstellungscodes"));
  await p.getByLabel(/sicher aufbewahrt/).check();
  await p.getByRole("button", { name: "Weiter" }).click();
  await p.locator("#sidebar").waitFor();
  await p.waitForTimeout(1200);
  await step("einstellungen", async () => {
    await nav(p, "Einstellungen", "System");
    await p.getByLabel("Adresse von VAMIREO.erp").fill("https://erp.vamireo.example");
    await p.getByLabel("Adresse von VAMIREO.recruiting").fill("https://recruiting.vamireo.example");
    await p.getByRole("button", { name: "Speichern" }).click();
    await p.getByText(/Gespeichert/).waitFor();
    await p.reload();
    await p.locator("#sidebar").waitFor();
    await nav(p, "Einstellungen", "System");
    await shot(p, "einstellungen");
  });
  await step("benutzer", async () => {
    await nav(p, "Benutzer", "Benutzer und Rechte");
    await shot(p, "benutzer");
  });
  await step("mailserver", async () => {
    await nav(p, "E-Mail-Versand", "Anbindungen");
    await p.getByRole("heading", { name: "Mailserver" }).waitFor();
    await shot(p, "mailserver");
  });
  await step("mailversand", async () => {
    await nav(p, "E-Mail-Versand", "Anbindungen");
    const kopf = p.getByRole("heading", { name: "Versandprotokoll" });
    await kopf.scrollIntoViewIfNeeded();
    await kopf.evaluate((el) => el.scrollIntoView({ block: "start" }));
    await p.evaluate(() => window.scrollBy(0, -16));
    await shot(p, "mailversand");
  });
  await step("audit-protokoll", async () => {
    await nav(p, "Audit-Protokoll", "System");
    await p.getByRole("table").waitFor();
    await shot(p, "audit-protokoll");
  });
  await step("windows-anmeldung", async () => {
    await nav(p, "Verzeichnisdienst (LDAP)", "Anbindungen");
    const kopf = p.getByRole("heading", { name: "Windows-Anmeldung" });
    await kopf.waitFor();
    await p.getByLabel("Windows-Anmeldung einschalten").check();
    await p.getByLabel("Kerberos-Bereich (Realm)").fill("vamireo.example");
    await p.getByRole("region", { name: "Windows-Anmeldung" }).getByRole("button", { name: "Speichern" }).click();
    await p.getByText("Gespeichert.").waitFor();
    // Ende des Bereichs mit der Keytab-Tabelle und der Rückmeldung zeigen
    await p.getByRole("region", { name: "Windows-Anmeldung" }).evaluate((el) => el.scrollIntoView({ block: "end" }));
    await p.evaluate(() => window.scrollBy(0, 16));
    await shot(p, "windows-anmeldung");
  });
  await p.context().close();

  // Anmeldeseite mit eingeschalteter Windows-Anmeldung; der automatische Versuch scheitert hier
  // ohne Ticket, die normale Anmeldung bleibt stehen.
  p = await page(b);
  await step("anmeldung-windows", async () => {
    await p.goto(BASE);
    await p.getByRole("button", { name: "Mit Windows-Anmeldung anmelden" }).waitFor();
    await p.waitForTimeout(800);
    await shot(p, "anmeldung-windows");
  });
  await p.context().close();

  // Spätere Anmeldung: zweiter Schritt mit dem Code aus der App
  p = await page(b);
  await step("anmeldung-bestaetigen", async () => {
    await p.goto(BASE);
    await p.getByLabel("Benutzername").fill("demo.admin");
    await p.getByLabel("Passwort").fill(PW);
    await p.getByRole("button", { name: "Anmelden", exact: true }).click();
    await p.getByRole("heading", { name: "Anmeldung bestätigen" }).waitFor();
    await shot(p, "anmeldung-bestaetigen");
  });
  await p.context().close();

  // Organisationsadministration: fachliche Verwaltung im Bereich doku
  p = await page(b);
  await login(p, "olga.orga");
  await step("kataloge", async () => {
    await nav(p, "Fachbereiche", "Kataloge");
    await shot(p, "kataloge");
  });
  await p.context().close();
  await b.close();
})();

import { expect, test } from "@playwright/test";
import { ADMIN, ANNA, navigiere, pruefeBarrierefreiheit } from "../hilfen";

/*
 * axe nach WCAG 2.2 AA auf den wichtigsten Seiten, hell und dunkel (HL-603, TA-T01).
 * Nur Demodaten; die Tests ändern nichts.
 */

test.describe("ohne Anmeldung", () => {
  test("Anmeldung", async ({ page }) => {
    await page.goto("/");
    await page.getByLabel("Benutzername").waitFor();
    await pruefeBarrierefreiheit(page, "Anmeldung");
  });

  test("Benutzerhandbuch unter /handbuch", async ({ page }) => {
    await page.goto("/handbuch");
    await expect(page.getByRole("heading", { level: 1, name: /Benutzerhandbuch/ })).toBeVisible();
    await pruefeBarrierefreiheit(page, "Benutzerhandbuch");
  });

  test("Impressum", async ({ page }) => {
    await page.goto("/impressum");
    await page.waitForLoadState("networkidle");
    await pruefeBarrierefreiheit(page, "Impressum");
  });
});

test.describe("Fachkraft (doku)", () => {
  test.use({ storageState: ANNA });

  test("Übersicht", async ({ page }) => {
    await page.goto("/");
    await page.locator("#sidebar").waitFor();
    await pruefeBarrierefreiheit(page, "Übersicht");
  });

  for (const seite of ["Meine Klienten", "Dokumentationen", "Neue Dokumentation"]) {
    test(seite, async ({ page }) => {
      await page.goto("/");
      await navigiere(page, seite);
      await pruefeBarrierefreiheit(page, seite);
    });
  }

  test("Klientenakte", async ({ page }) => {
    await page.goto("/");
    await navigiere(page, "Meine Klienten");
    await page.getByRole("button", { name: /Meyer/ }).first().click();
    await page.getByRole("tab", { name: "Überblick" }).waitFor();
    await pruefeBarrierefreiheit(page, "Klientenakte");
  });

  test("Software-Info, Changelog und Benutzerhandbuch", async ({ page }) => {
    await page.goto("/");
    for (const seite of ["Software-Info", "Changelog", "Benutzerhandbuch"]) {
      await navigiere(page, seite, "Info");
      await pruefeBarrierefreiheit(page, seite);
    }
  });

  test("Handbuchsuche hebt Treffer hervor (TA-H04)", async ({ page }) => {
    await page.goto("/");
    await navigiere(page, "Benutzerhandbuch", "Info");
    await page.getByRole("searchbox").fill("Schnelldokumentation");
    await expect(page.locator("mark").first()).toBeVisible();
    await pruefeBarrierefreiheit(page, "Handbuchsuche");
  });
});

test.describe("Systemadministration (sys)", () => {
  test.use({ storageState: ADMIN });

  const seiten: [string, string][] = [
    ["Benutzer", "Benutzer und Rechte"],
    ["Rollen und Rechte", "Benutzer und Rechte"],
    ["Organisation", "Organisation"],
    ["E-Mail-Versand", "Anbindungen"],
    ["Einstellungen", "System"],
    ["Audit-Protokoll", "System"],
    ["Administrationshandbuch", "Info"],
  ];
  for (const [seite, gruppe] of seiten) {
    test(seite, async ({ page }) => {
      await page.goto("/");
      await navigiere(page, seite, gruppe);
      await pruefeBarrierefreiheit(page, seite);
    });
  }
});

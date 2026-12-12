# End-to-End-Tests

`uebernahme/` enthält den Probelauf für Übernahme, Sicherung und Wiederherstellung
(`probelauf.sh`, CI-Job `probelauf`, HL-307 und HL-507): Eine Quelle mit Demodaten wird ausgeführt,
im Ziel eingespielt und über die API geprüft; danach folgen Sicherung, Neuinstallation und
Wiederherstellung. Nur synthetische Daten.

`browser/` enthält die Browser-Tests mit Playwright und axe (CI-Job `e2e`, HL-412, HL-601,
HL-603). Sie laufen gegen einen laufenden Teststapel mit den Demodaten aus
`python -m app.cli seed-demo` in einer **frischen** Datenbank:

| Projekt | Inhalt |
|---|---|
| `desktop-hell`, `desktop-dunkel` | axe nach WCAG 2.2 AA auf den wichtigsten Seiten ohne Anmeldung, für eine Fachkraft und für die Systemadministration; Handbuchsuche |
| `telefon` (360 px, Touch) | kein waagerechtes Scrollen, Navigation als Schublade, Bedienelemente ≥ 44 px; Offline-Schnelldokumentation mit Übertragung danach |
| `tablet` (768 px, Touch) | wie Telefon, ohne Offline-Test |

```bash
docker compose -f compose.yaml -f compose.test.yaml --env-file .env up -d --build --wait db api proxy
docker compose -f compose.yaml -f compose.test.yaml --env-file .env exec api python -m app.cli seed-demo
cd e2e/browser && npm ci && npx playwright install chromium
npx playwright test                       # alle Projekte
npx playwright test --project=telefon     # nur Telefon
```

`global-setup.ts` meldet `anna.beispiel` und `demo.admin` an. `demo.admin` richtet dabei die
Zwei-Faktor-Anmeldung ein; der Demo-Schlüssel liegt danach in `browser/.auth/` (nicht im
Repository) und wird bei weiteren Läufen gegen dieselbe Datenbank verwendet. Schwere oder kritische
axe-Befunde lassen den Test scheitern.

Zusätzlich prüft der Job `compose` den laufenden Stapel: Healthcheck, Herkunftsprüfung,
Sicherheits-Header genau einmal, Manifest, Seite „Keine Verbindung“, ein einziger Port.

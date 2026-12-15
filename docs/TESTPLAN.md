# Testplan

Stand: VAMIREO.doku 1.0.0. Der Plan beschreibt, was wo geprüft wird – vorhanden und
geplant. Ergebnisse je Version stehen im [`TESTREPORT.md`](TESTREPORT.md), die Zuordnung von
Anforderungen zu Tests in der [`ANFORDERUNGSMATRIX.md`](ANFORDERUNGSMATRIX.md).

Grundregeln (CLAUDE.md, Pflichtenheft NFR-003):
- zu jeder Änderung positive **und** negative Tests;
- nur synthetische Testdaten (z. B. „Monika Meyer“, Kundennummer `0815`);
- Anforderungs-IDs (z. B. AUTH-002, CSV-003, HL-103) im Test nennen;
- externe Dienste (AD, Mailserver, WhatsApp/Meta, ClamAV, Whisper) werden in Tests nachgebildet,
  nie echt angesprochen.

## 1. Vorhanden

### 1.1 Backend: pytest

```bash
cd backend && pytest
```

- Ort: `backend/tests/` (Einstellungen in `backend/tests/conftest.py`).
- **Standard: SQLite im Speicher** – schnell, ohne Docker. Die Tabellen entstehen aus den Modellen
  (`Base.metadata.create_all`). Tests, die PostgreSQL brauchen, werden dabei übersprungen.
- **PostgreSQL 17:** Mit `LH_TEST_DATABASE_URL=postgresql+psycopg://…` laufen dieselben Tests gegen
  PostgreSQL. Dann baut die Test-Sitzung das Schema mit den echten Migrationen
  (`alembic downgrade base`, `alembic upgrade head`) und prüft zusätzlich:
  - den Spaltenvergleich mit der Quelle 0.37.5 (`test_grundschema.py`, HL-202, HL-203): Name, Typ,
    Länge und Nullbarkeit gegen `backend/tests/fixtures/schema_0_37_5.json`; einzige zulässige
    Abweichung ist `mail_jobs`; Server-Version mindestens 17 (HL-201);
  - die Trigger der nur anfügbaren Tabellen: vorhanden (`test_grundschema.py`) und wirksam
    (`test_admin.py`, `test_admin_clients.py`, `test_documentation.py`, `test_signatures.py`).
- Ohne Datenbank laufen auch: Modelle decken genau die Tabellen der Quelle ab, keine `erp_*`/`prj_*`
  Tabellen, Nullbarkeit wie in der Quelle, Kundennummer bleibt Text (HL-204).
- Jeder Test startet mit leeren Tabellen und den Standardrechten je Rolle.
- Testbereiche (je eine Datei): Zugriff und Rechte, Anmeldung und Sitzungen, AD, Benutzer,
  Klientenstamm und -akte, Kontakte, Fachbereiche, CSV-Import, Dokumentation, Unterschriften,
  Anhänge mit nachgebildetem Virenscanner, PDF-Berichte, Mitteilungen mit nachgebildetem
  Meta-Server, Spracherfassung mit nachgebildetem Whisper-Dienst, E-Mail und Warteschlange,
  Logging ohne Inhalte, Handbuch, Herkunftsprüfung, Version und Changelog, Kommandozeile,
  Übernahme aus VAMIREO (`test_uebernahme.py`, nur mit PostgreSQL: vollständige Übernahme ohne
  erp/project, Protokoll nur mit Zahlen, Startwerte für fehlende Rechte, Abbruch bei falschem
  Migrationsstand, befülltem Ziel, abweichenden Zeilenzahlen, geänderter Datei, fremder Tabelle,
  Verweisen im Archiv; Rücknahme von Datenbank und Dateien bei Abweichung).
- Seit 0.3.0 zusätzlich: Zwei-Faktor-Anmeldung und Passwortregeln (`test_zwei_faktor.py`:
  Einrichtung, Bestätigung, Wiederherstellungscodes, Begrenzung der Versuche, Zurücksetzen,
  verschlüsselter Schlüssel), Sys-Rechte nur für lokale Konten und getrennte Konten
  (`test_sys_rechte.py`), Links zu VAMIREO-Anwendungen und Audit-Protokoll (`test_system.py`).
- Seit 0.4.0 zusätzlich:
  - **default deny** für jeden Endpunkt (`test_endpunkte.py`, HL-411): Die Endpunkte kommen aus
    dem OpenAPI-Schema der laufenden Anwendung, ein neuer Endpunkt ist also automatisch dabei;
  - E-Mail nach TA §8 (`test_mail_sys.py`): Einstellungen, Testmail, Vorlagen, Protokoll;
  - Versand gegen **Mailpit** (`test_mailpit.py`, **Simulation**, TA-M09): läuft nur, wenn
    `LH_TEST_SMTP_HOST` gesetzt ist (in der CI immer), sonst übersprungen;
  - WhatsApp gegen einen nachgebauten Dienst (`test_whatsapp_simulation.py`, **Simulation**,
    HL-413): ausgeschaltet ohne Netzzugriff, Aufbau der Anfrage, Fehlercodes, Zeitlimit,
    Signatur der Rückmeldungen. Ein echter Versand ist damit **nicht** geprüft (Nr. 74);
  - Sicherheits-Header im Proxy (`test_proxy_header.py`, HL-410): liest `frontend/nginx.conf`.
- Seit 0.5.5 zusätzlich: Fachdaten entfernen (`test_fachdaten.py`, Nr. 77, HL-701): Vorschau
  ändert nichts; nach dem Entfernen sind alle Fachtabellen und Fachdateien leer, Demokonten
  gelöscht (Anmeldung schlägt fehl), eigene Konten mit Rollen, Gruppen und Profilbild,
  Einstellungen, Logo, Fachbereiche, Gruppen und Prüfprotokoll erhalten, Verweise auf Demokonten
  gelöst, Audit ohne Namen, zweiter Lauf harmlos; Demokonto mit verbleibendem Verweis wird gesperrt
  statt gelöscht; auf PostgreSQL bricht der Befehl bei belegter Datenbank nach der Wartezeit ohne
  Änderung ab.
- Seit 0.5.0 zusätzlich: Windows-Anmeldung über Kerberos (`test_kerberos.py`, HL-403). Echte
  Tickets stellt ein lokaler MIT-KDC aus (`tests/kdc.py`, Bereich `VAMIREO.TEST`): Anmeldung mit
  SPNEGO und reinem Kerberos, Anlage und Zuordnung über das AD, Wiederholung desselben Tickets,
  fremder Bereich, NTLM, Keytab mit nur RC4, fehlende Keytab, ausgeschaltete Funktion, Konflikt
  mit lokalem Konto, AD nicht erreichbar, Begrenzung der Versuche, keine Sys-Rechte, Audit ohne
  Namen, Einstellungen nur für die Verzeichnisadministration; dazu die Anleitung (HL-506). Ohne
  KDC (`krb5kdc` fehlt) werden die Ticket-Tests übersprungen; in der CI ist `LH_TEST_KDC=required`
  gesetzt, dort schlagen sie dann fehl. Frontend: `Login.test.tsx`, `admin/WindowsLogin.test.tsx`.

### 1.2 Migrationen

In der CI zusätzlich gegen PostgreSQL 17 (aus `backend/`):

```bash
alembic upgrade head && alembic downgrade base && alembic upgrade head && alembic check
```

`alembic check` stellt fest, dass Modelle und migriertes Schema übereinstimmen.

### 1.3 Backend: Lint und Format

```bash
cd backend && ruff check . && ruff format --check .
```

Regeln in `backend/pyproject.toml` (u. a. Sicherheitsregeln `S`, Zeilenlänge 100).

### 1.4 Oberfläche: Lint, Typprüfung, Tests, Build

```bash
cd frontend && npm run lint && npm run typecheck && npm test && npm run build
```

- `npm run lint`: ESLint.
- `npm run typecheck`: TypeScript (`tsc -b --noEmit`).
- `npm test`: Vitest mit jsdom; Testdateien `frontend/src/**/*.test.ts(x)` (u. a. Navigation mit
  den Reitern doku und sys, Anmeldung, Erstpasswort, Meine Klienten, Mitteilungen, Diktat,
  Offline-Schnelldokumentation, Benutzer, AD, Rollen & Rechte, CSV-Import, Organisation,
  Darstellung hell/dunkel; seit 0.3.0 Gliederung des Sys-Bereichs nach TA §5.1, Zwei-Faktor-Masken,
  Einstellungen und Audit-Protokoll, Links zu VAMIREO-Anwendungen und Kontrast der
  Navigationsfarbe in allen Paletten, `navigation-colors.test.ts`; seit 0.4.0 Handbücher mit
  Suche und Hilfe-Knöpfen, `help/help.test.tsx`, E-Mail-Masken, `AdminMail.test.tsx`, sowie
  Manifest, Seite „Keine Verbindung“ und Service Worker, `pwa/pwa.test.tsx`).
- `npm run build`: `tsc -b` und Vite-Build; liest `VERSION` und `CHANGELOG.md` aus dem
  Wurzelverzeichnis.

### 1.5 Betriebsskripte und Probelauf

```bash
shellcheck -x -s bash scripts/lib.sh scripts/install …   # alle Skripte, siehe CI-Job skripte
e2e/uebernahme/probelauf.sh simuliert                     # braucht gebaute Abbilder
```

Der Probelauf (HL-307, HL-507, AT-17) startet eine **Quelle** mit Demodaten (`seed-demo`, ein über
die API hochgeladener Anhang, ERP-Rolle, ERP-Recht und erp-/project-Protokolleinträge aus
`e2e/uebernahme/quelle_erp.sql`). Im Modus `simuliert` ist das VAMIREO.doku mit Migrationsstand
`0042`, im Modus `echt` eine Arbeitskopie von VAMIREO 0.37.5. Dann läuft er nur über die Skripte:
1. `install` des Ziels, `export-from-vamireo`, `import-from-vamireo`;
2. Prüfung über die API (`e2e/uebernahme/probelauf.py pruefen`): Anmeldung mit übernommenem
   Passwort, Klienten, Dokumentation, Anhang inhaltsgleich, PDF-Bericht, keine ERP-Rollen und
   -Rechte, falsches Passwort abgelehnt;
3. Übergabedatei gelöscht (HL-308), zweite Übernahme abgewiesen und Datei dann erhalten;
4. seit 0.5.1: `check-vamireo-sperre` meldet in der Quelle noch vergebene doku-Rollen (Rückgabe 1),
   nach dem Entzug die Sperre (Rückgabe 0); andere Rollen der Quelle bleiben unverändert (HL-702);
5. `backup`, `uninstall --alles`, `install`, seit 0.5.1 `create-admin` in der leeren Installation
   (genau ein Konto, Nr. 75);
6. seit 0.5.2: Startprüfung – `install` mit falschem `POSTGRES_PASSWORD` bricht mit verständlicher
   Meldung ab (ohne das Passwort auszugeben), ebenso mit `LH_MAIL=enable`; danach wieder `install`;
7. `restore` und dieselbe Prüfung wie in Schritt 2;
8. seit 0.5.3, nur in der CI: `update` auf einen eigens angelegten Stand, in dem sich eine
   ausführbare und eine normale Datei ändern; beide müssen danach 755 bzw. 644 haben, obwohl die
   Skripte mit `umask 077` laufen. Commit und Tag werden danach wieder entfernt.

Im Job `probelauf` ist die Arbeitskopie vor dem Bauen nur für den Eigentümer lesbar (wie nach
einem `git checkout` mit `umask 077`); der ganze Probelauf läuft also mit solchen Images.
Die Dauer der Schritte steht in der Zusammenfassung des CI-Laufs (TA-B06).

### 1.6 E2E mit Playwright und axe

```bash
cd e2e/browser && npm ci && E2E_BASE_URL=http://127.0.0.1:8090 npx playwright test
```

Braucht einen laufenden Stapel mit Demodaten (`seed-demo`), Ablauf in
[`e2e/README.md`](../e2e/README.md). Projekte: Desktop hell, Desktop dunkel, Telefon
(360 × 780, Touch), Tablet (768 × 1024).
- `barrierefreiheit.spec.ts`: axe mit WCAG 2.0/2.1/2.2 A und AA auf allen Hauptseiten von doku
  und sys; schwere und kritische Verstöße lassen den Test scheitern (HL-603).
- `mobil.spec.ts`: kein waagerechtes Scrollen, Navigation als Schublade, Bedienelemente
  mindestens 44 px (HL-412, AT-18).
- `offline.spec.ts`: Schnelldokumentation ohne Verbindung, Neuladen ohne Verbindung, danach
  Übertragung (HL-412, AT-18).
- Der Einrichtungsschritt richtet die Zwei-Faktor-Anmeldung für `demo.admin` ein.

### 1.7 Lasttest (NFR-001)

`tools/lasttest.py` (nur Standardbibliothek) gegen eine Testinstanz mit Lastdaten aus
`python -m app.cli lastdaten` (10.000 Klienten, 50 Konten, 100.000 abgeschlossene
Dokumentationen; im Betrieb gesperrt). 50 virtuelle Nutzer melden sich an und rufen in zufälliger
Folge mit 2–8 s Denkpause die zentralen Ansichten auf – mit denselben Anfragen wie die Oberfläche,
bis zu sechs gleichzeitig wie der Browser –, ein Teil legt Dokumentationen an und schließt sie ab.
Gemessen wird nach dem Anlauf; bestanden, wenn jede zentrale Ansicht im 95. Perzentil höchstens
3 s braucht und keine Anfrage fehlschlägt. Ablauf in [`tools/README.md`](../tools/README.md).
Nicht in der CI: Der Lauf braucht mehrere Minuten und eine eigene Datenbank. Mit kürzerer Denkzeit
(`--denkzeit 0.5 1`) prüft er das Verhalten bei Überlast.

`tests/test_lasttest.py` prüft Lastdaten (Umfang, Rechte, Sperre im Betrieb) und Auswertung,
`tests/test_parallelitaet.py` die Begrenzung gleichzeitiger Anfragen (`app/core/concurrency.py`).

### 1.8 CI

`.github/workflows/ci.yml` führt bei jedem Pull Request und auf `main` aus:
- Backend: Lint, Format, pytest mit SQLite, pytest mit PostgreSQL 17, Migrationen hoch/runter
  und `alembic check`;
- Oberfläche: Lint, Typprüfung, Tests, Build;
- Gesamtsystem: Start mit Docker Compose und Prüfung über den veröffentlichten Port;
- Betriebsskripte: ShellCheck (Job `skripte`), Probelauf mit simulierter Quelle (Job `probelauf`),
  Probelauf mit der echten Quelle VAMIREO 0.37.5 (Job `probelauf-quelle`, nur mit dem Secret
  `VAMIREO_QUELLE_TOKEN`, sonst sichtbar übersprungen);
- Mailpit als Dienst im Job `backend` (E-Mail-Tests, Simulation);
- E2E mit Playwright und axe gegen den Compose-Stapel (Job `e2e`, Bericht als Artefakt bei Fehlern);
- Hinweis, wenn sich die Oberfläche ändert, das Handbuch aber nicht (Job `handbuch-hinweis`,
  TA-H03, nur Hinweis);
- Trivy für Abhängigkeiten, Secrets und Konfiguration (Job `trivy`) und für die gebauten Images
  `api`, `proxy`, `stt` (Job `images`), jeweils HIGH/CRITICAL; seit 0.5.3 werden die Images
  dort aus einer nur für den Eigentümer lesbaren Arbeitskopie gebaut, und `tools/image-rechte.sh`
  prüft, dass der Benutzer im Container alle Programmdateien lesen darf.

Änderungen nur per Pull Request mit grüner CI (HL-007).

## 2. Geplant – noch nicht vorhanden

Alle bis 1.0.0 geplanten Prüfungen sind vorhanden; mit 1.0.0 kam der Lasttest (§1.7) hinzu.
Offen: den Lasttest auf der Hardware der Einrichtung wiederholen (auf einer Testinstanz, nicht im
Echtbetrieb), sobald dort eine zweite Instanz bereitsteht.

## 3. Manuelle Prüfungen

- Jedes neue oder geänderte Handbuchbild vor dem Einchecken ansehen (nur Demodaten).
- Vor einer Version: Abnahmetests nach Pflichtenheft §13 im Testreport abhaken (HL-602).
- Vor 1.0.0: alle Punkte von [`ABNAHME.md`](ABNAHME.md) (Grundausstattung nach TA §15, manuelle
  Prüfungen M1–M10 auf dem Server, Inbetriebnahme und Freigabe). Bei einer Übernahme zusätzlich
  die Stichprobe der Projektleitung (HL-701 Variante B Schritt 5).
- Vor 1.0.0: Windows-Anmeldung auf dem Terminalserver und einem Rechner der Domäne mit der
  echten Keytab (`docs/INSTALLATION.md` 15.7, Selbsttest `kerberos-test`). Der lokale KDC der Tests ersetzt das Active
  Directory nicht.
- Vor 1.0.0: Installation der App auf echten Geräten (TA-W04, HL-408): Android mit Chrome,
  iPhone/iPad mit Safari („Zum Home-Bildschirm“), Windows oder macOS mit Chrome/Edge. Je Gerät:
  installieren, anmelden mit Zwei-Faktor (TA-W05), Schnelldokumentation ohne Verbindung,
  „Neue Version verfügbar“ nach einem Update. Ergebnis im Testreport eintragen.

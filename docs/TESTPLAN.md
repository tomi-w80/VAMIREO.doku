# Testplan

Stand: VAMIREO.doku 0.2.0. Der Plan beschreibt, was wo geprüft wird – vorhanden und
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
  Navigationsfarbe in allen Paletten, `navigation-colors.test.ts`).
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
4. `backup`, `uninstall --alles`, `install`, `restore`, danach dieselbe Prüfung.
Die Dauer der Schritte steht in der Zusammenfassung des CI-Laufs (TA-B06).

### 1.6 CI

`.github/workflows/ci.yml` führt bei jedem Pull Request und auf `main` aus:
- Backend: Lint, Format, pytest mit SQLite, pytest mit PostgreSQL 17, Migrationen hoch/runter
  und `alembic check`;
- Oberfläche: Lint, Typprüfung, Tests, Build;
- Gesamtsystem: Start mit Docker Compose und Prüfung über den veröffentlichten Port;
- Betriebsskripte: ShellCheck (Job `skripte`), Probelauf mit simulierter Quelle (Job `probelauf`),
  Probelauf mit der echten Quelle VAMIREO 0.37.5 (Job `probelauf-quelle`, nur mit dem Secret
  `VAMIREO_QUELLE_TOKEN`, sonst sichtbar übersprungen);
- Trivy für Abhängigkeiten, Secrets und Konfiguration.

Änderungen nur per Pull Request mit grüner CI (HL-007).

## 2. Geplant – noch nicht vorhanden

Diese Prüfungen gibt es in 0.3.0 **noch nicht**. Sie kommen mit den genannten Versionen
([`ENTWICKLUNGSPLAN.md`](ENTWICKLUNGSPLAN.md)).

| Prüfung | Inhalt | Anforderung | Version |
|---|---|---|---|
| Endpunkt-Test | Jeder Endpunkt prüft Anmeldung und Autorisierung (default deny) | HL-411 | 0.4.0 |
| E-Mail mit Mailpit | Versand in den Tests gegen Mailpit | HL-407 | 0.4.0 |
| WhatsApp in der CI | Anbindung gegen einen simulierten Dienst (heute schon in pytest mit nachgebautem Meta-Server) | HL-413 | 0.4.0 |
| E2E mit Playwright und axe | Ordner `e2e/`, `compose.test.yaml`; Telefon-, Tablet- und Desktopgröße, auch Offline-Schnelldokumentation (AT-18); axe ohne schwere Verstöße (WCAG 2.2 AA) | HL-412, HL-601, HL-603 | 0.4.0 |
| Trivy für die Images | Prüfung der gebauten Container-Abbilder; Abhängigkeiten, Secrets und Dockerfiles prüft der CI-Job `trivy` schon seit 0.1.0 (`trivy fs`, HIGH/CRITICAL) | HL-601 | 0.4.0 |
| Kerberos | Anmeldung über Kerberos (nur AES, ohne Sys-Rechte) | HL-403 | 0.5.0 |

## 3. Manuelle Prüfungen

- Jedes neue oder geänderte Handbuchbild vor dem Einchecken ansehen (nur Demodaten).
- Vor einer Version: Abnahmetests nach Pflichtenheft §13 im Testreport abhaken (HL-602).
- Vor 1.0.0: Stichprobe der Projektleitung nach der Übernahme (HL-701 Schritt 5).
- Vor 1.0.0: Installation der App auf echten Geräten (TA-W04, HL-408): Android mit Chrome,
  iPhone/iPad mit Safari („Zum Home-Bildschirm“), Windows oder macOS mit Chrome/Edge. Je Gerät:
  installieren, anmelden mit Zwei-Faktor (TA-W05), Schnelldokumentation ohne Verbindung,
  „Neue Version verfügbar“ nach einem Update. Ergebnis im Testreport eintragen.

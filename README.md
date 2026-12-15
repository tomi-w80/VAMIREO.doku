# VAMIREO.doku

Webbasierte Betreuungsdokumentation – eigenständige Anwendung der VAMIREO-Familie.
Lizenz: GPL-3.0-or-later, © Thomas Warnecke.

## Herkunft

VAMIREO.doku ist aus dem VAMIREO-Gesamtsystem ([tomi-w80/VAMIREO](https://github.com/tomi-w80/VAMIREO))
herausgelöst, **Stand VAMIREO 0.37.5, Commit `25d33ec`** (HL-002). Die Git-Historie der Quelle ist
nicht übernommen, weil sie untrennbar Code von VAMIREO.erp und VAMIREO.project enthält. Beide
Module bleiben im Gesamtsystem und sind von der Herauslösung nicht betroffen.

## Status

**Version 1.0.0 – abgenommen und für den Echtbetrieb freigegeben (15.12.2026).** Abnahme nach
[`docs/ABNAHME.md`](docs/ABNAHME.md), Umstellung nach
[`docs/ANFORDERUNG_HERAUSLOESUNG.md`](docs/ANFORDERUNG_HERAUSLOESUNG.md) Abschnitt 7; in VAMIREO ist
der Bereich doku gesperrt (HL-702). Was noch nachzutragen ist und was nach 1.0.0 kommt, steht in
[`docs/ENTWICKLUNGSPLAN.md`](docs/ENTWICKLUNGSPLAN.md).

Vorhanden in 1.0.0:

- Alle Funktionen der Betreuungsdokumentation und der Verwaltung (sys) wie in VAMIREO 0.37.5,
  ohne VAMIREO.erp und VAMIREO.project
- Eigene Datenbank auf PostgreSQL 17 mit einer Grundmigration, die das Schema von 0.37.5 abbildet
  (ein Test vergleicht beides)
- Betrieb unter eigener, einstellbarer Adresse hinter dem nginx der Einrichtung: ein Port an
  `127.0.0.1`, Herkunftsprüfung, weitergeleitete Header nur von vertrauenswürdigen Proxys
- Allgemeine E-Mail-Warteschlange mit Worker-Dienst und Übersicht unter sys → E-Mail-Versand
- Übernahme der Testdaten aus VAMIREO 0.37.5 mit Übernahmeprotokoll (`scripts/export-from-vamireo`,
  `scripts/import-from-vamireo`)
- Betriebsskripte für Installation, Update, verschlüsselte Sicherung, Wiederherstellung,
  Deinstallation und das erste Administratorkonto (`scripts/`)
- Zwei-Faktor-Anmeldung (Pflicht für die Administration, freiwillig für andere lokale Konten),
  Passwortregeln, Administrationsrollen nur für lokale Konten und getrennt von fachlichen Rollen
- Sys-Bereich nach VAMIREO.sys mit Einstellungen (Links zu anderen VAMIREO-Anwendungen),
  Audit-Protokoll und Info; feste Navigationsfarbe mit Kontrasttest
- Benutzer- und Administrationshandbuch in der Anwendung (sys → Info), durchsuchbar, mit
  Hilfe-Knöpfen auf den Seiten und Druckansicht
- E-Mail nach VAMIREO.sys: Mailserver, Testmail, Vorlagen und Versandprotokoll unter
  sys → Anbindungen → E-Mail-Versand
- Eigene App „VAMIREO.doku“ mit Seite „Keine Verbindung“ und Hinweis „Neue Version verfügbar“;
  Bedienung auf Smartphone (ab 360 px) und Tablet
- Sicherheits-Header genau einmal, Test „default deny“ für jeden Endpunkt
- CI: Backend (SQLite und PostgreSQL 17, Migrationen hin und zurück, Mailpit), Frontend,
  Teststapel mit Compose, E2E mit Playwright und axe (Desktop hell/dunkel, Telefon, Tablet,
  offline), Probelauf für Übernahme, Sicherung und Wiederherstellung, ShellCheck, Trivy für
  Repository und Images
- Windows-Anmeldung über Kerberos für den Terminalserver und Rechner der Domäne (nur AES, ohne
  Sys-Rechte), Sperre nach Fehlversuchen je Person, Ursache fehlgeschlagener Anmeldungen im
  Audit-Protokoll und Selbsttest `kerberos-test`; Einrichtung in
  [`docs/INSTALLATION.md`](docs/INSTALLATION.md) Abschnitt 15
- Fachdaten entfernen für die Inbetriebnahme der Probeinstallation (`scripts/fachdaten-entfernen`):
  Klientendaten und Demokonten weg, Einstellungen und Konten bleiben
- Lasttest nach NFR-001 (`tools/lasttest.py`, synthetische Lastdaten mit
  `python -m app.cli lastdaten`): 50 Nutzer, 10.000 Klienten, p95 aller zentralen Ansichten
  höchstens 0,4 s; Begrenzung gleichzeitiger Anfragen gegen Überlast (Administrationshandbuch B16)

Noch **nicht** vorhanden (nach 1.0.0, siehe Entwicklungsplan): Angleichung an die TA (React 19,
TanStack Query, Celery/Redis, Paketstruktur; HL-801), E-Mail-Benachrichtigungen nach TA-M08
(Nr. 72), erprobte WhatsApp-Anbindung (Nr. 74).

Alle Punkte von Nr. 71 sind entschieden; (e): Der Host der Einrichtung hat ausreichend
Kapazität, auch für die lokale Spracherkennung
([`docs/OFFENE_ENTSCHEIDUNGEN.md`](docs/OFFENE_ENTSCHEIDUNGEN.md)).

## Schnellstart

Installation und Betrieb hinter nginx: [`docs/INSTALLATION.md`](docs/INSTALLATION.md).
Administration: [`docs/ADMINISTRATION.md`](docs/ADMINISTRATION.md).

```bash
cp .env.example .env   # Platzhalter ersetzen
docker compose --env-file .env up -d --build
```

Entwicklung:

```bash
docker compose -f compose.yaml -f compose.dev.yaml --env-file .env up --build
```

## Aufbau

| Ordner / Datei | Inhalt |
|---|---|
| `backend/` | API (FastAPI, SQLAlchemy, Alembic), Worker, Handbuch |
| `frontend/` | Oberfläche (React, Vite) und Proxy-Container (nginx) |
| `stt/` | Spracherkennung (Whisper) im eigenen Container |
| `e2e/`, `scripts/` | noch leer, siehe die jeweilige README |
| `assets/branding/` | Logos |
| `tools/` | Handbuchbilder mit Demodaten |
| `docs/` | Pflichtenheft, Anforderungen, Architektur, Sicherheit, Betrieb, Entscheidungen |
| `compose.yaml`, `compose.dev.yaml`, `compose.test.yaml` | Betrieb, Entwicklung, Test |
| `VERSION`, `CHANGELOG.md` | einzige Quelle für Version und Änderungen |

Maßgeblich sind außerdem die gemeinsamen technischen Anforderungen
(`TECHNISCHE_ANFORDERUNGEN_VAMIREO.md` in [tomi-w80/VAMIREO.sys](https://github.com/tomi-w80/VAMIREO.sys)).
Abweichungen davon stehen in [`docs/decisions/0015-abweichungen-ta.md`](docs/decisions/0015-abweichungen-ta.md).

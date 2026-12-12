# Testreport

Ehrlicher Testreport nach TA §13: Hier steht nur, was tatsächlich gelaufen ist. Nicht
ausgeführte oder noch nicht vorhandene Prüfungen werden als solche benannt. Was wo geprüft wird,
beschreibt der [`TESTPLAN.md`](TESTPLAN.md).

---

## Version 0.1.0

| | |
|---|---|
| Version | 0.1.0 |
| Stand | Branch `claude/doku-0.1.0`, Commit `2a2cd5d` (erster Commit von 0.1.0), Pull Request [#2](https://github.com/tomi-w80/VAMIREO.doku/pull/2) |
| Datum | 12.12.2026 |
| CI-Lauf | [Lauf 48980146757](https://github.com/tomi-w80/VAMIREO.doku/actions/runs/48980146757) auf `2a2cd5d`: alle vier Jobs grün (backend, frontend, compose, trivy); Zahlen wie lokal |
| Geprüft von | Claude Code (lokal); Abnahme durch die Projektleitung steht aus |

### Automatische Prüfungen (lokal und in der CI ausgeführt)

| Prüfung | Befehl / Ort | Ergebnis | Anzahl (bestanden / übersprungen / fehlgeschlagen) |
|---|---|---|---|
| Backend-Lint | `cd backend && ruff check . && ruff format --check .` | bestanden | – |
| Backend-Tests mit SQLite | `cd backend && pytest` | bestanden | 359 / 6 / 0 (übersprungen: nur mit PostgreSQL sinnvolle Tests) |
| Backend-Tests mit PostgreSQL 17 | `LH_TEST_DATABASE_URL=… pytest` | bestanden | 365 / 0 / 0 |
| Migrationen hoch/runter, `alembic check` | PostgreSQL 17 | bestanden: `upgrade head`, „No new upgrade operations detected“, `downgrade base` (nur `alembic_version` bleibt), erneut `upgrade head` | – |
| Schemavergleich mit 0.37.5 (HL-203) | `backend/tests/test_grundschema.py` gegen PostgreSQL 17 | bestanden | 5 / 0 / 0 |
| Frontend-Lint | `cd frontend && npm run lint` | bestanden | – |
| Frontend-Typprüfung | `cd frontend && npm run typecheck` | bestanden | – |
| Frontend-Tests | `cd frontend && npm test` | bestanden | 93 / 0 / 0 (17 Dateien) |
| Frontend-Build | `cd frontend && npm run build` | bestanden | – |
| Gesamtsystem mit Docker Compose | Schritte des CI-Jobs `compose` gegen den lokalen Teststapel (`compose.yaml` + `compose.test.yaml`) | bestanden: nur `127.0.0.1:8090` veröffentlicht, Healthcheck, fremde Herkunft 403, eigene Herkunft 401 bei falschem Passwort, Sicherheits-Header ohne HSTS, `camera=()`, Impressum, Datenschutz, Handbuch-PDF, Cache-Vorgaben | – |
| Trivy (Abhängigkeiten, Secrets, Konfiguration; HIGH/CRITICAL) | Trivy 0.77.0, `trivy fs` wie im CI-Job | bestanden nach Ergänzung von `USER 101` im Frontend-Dockerfile (vorher 1 Befund DS-0002) | 0 Befunde |

Hinweis: Im lokalen Teststapel wurden die Container-Abbilder mit einer Hilfsdatei gebaut, die nur
die Zertifikate des Netzwerk-Proxys der Arbeitsumgebung ergänzt. Die Dockerfiles des Repositorys
hat der CI-Job `compose` gebaut und erfolgreich gestartet.

### Noch nicht vorhanden in 0.1.0

| Prüfung | Anforderung | geplant für |
|---|---|---|
| Probelauf der Übernahme | HL-307 | 0.2.0 |
| Sicherung und Wiederherstellung (AT-17) | HL-507 | 0.2.0 |
| Endpunkt-Test „jeder Endpunkt prüft Anmeldung und Autorisierung“ | HL-411 | 0.4.0 |
| E2E mit Playwright und axe, mobile Größen (AT-18) | HL-412, HL-601, HL-603 | 0.4.0 |
| E-Mail-Tests mit Mailpit | HL-407 | 0.4.0 |

### Abnahmetests nach Pflichtenheft §13 (HL-602)

Zuordnung zu Testdateien: [`ANFORDERUNGSMATRIX.md`](ANFORDERUNGSMATRIX.md), Abschnitt 2. „bestanden“
heißt: alle zugeordneten Testdateien liefen ohne Fehler mit SQLite und PostgreSQL 17 (Frontend-Tests
mit vitest).

| Abnahmetest | Ergebnis 0.1.0 | Bemerkung |
|---|---|---|
| AT-01 Gruppenrechte | bestanden | |
| AT-02 Direkte Zuordnung | bestanden | |
| AT-03 LDAP-Berechtigung | bestanden | mit simuliertem Verzeichnis; kein Test gegen ein echtes AD |
| AT-04 Lokalkonto | bestanden | |
| AT-05 CSV-Neuanlage | bestanden | |
| AT-06 CSV-Namensänderung | bestanden | |
| AT-07 CSV-Idempotenz | bestanden | |
| AT-08 CSV-Fehler | bestanden | |
| AT-09 Schnelldokumentation | bestanden | Offline-Teil im Browser nur über Frontend-Unit-Tests |
| AT-10 Gruppenmaßnahme | bestanden | |
| AT-11 Unterschriften | bestanden | |
| AT-12 Mehrfachrechte | bestanden | |
| AT-13 Uploadschutz | bestanden | Virenprüfung mit simuliertem ClamAV; der echte Container wird in der CI nicht gestartet |
| AT-14 PDF-Ausgabe | bestanden | |
| AT-15 Schreibkonflikt | bestanden | |
| AT-16 Logging | bestanden | |
| AT-17 Backup/Restore | nicht geprüft | Skripte folgen mit 0.2.0 |
| AT-18 Mobil | nicht automatisch geprüft | E2E-Tests folgen mit 0.4.0 |
| AT-19 Deployment | bestanden | Teststapel mit Docker Compose, lokal und im CI-Job `compose` |
| AT-20 Sicherheit | bestanden | zusätzlich Herkunftsprüfung (`test_herkunft.py`) und Trivy |

### Manuelle Prüfungen

| Prüfung | Ergebnis | Bemerkung |
|---|---|---|
| Handbuchbilder angesehen (nur Demodaten) | bestanden | alle acht Bilder neu aufgenommen und angesehen; Test gegen fehlende und verwaiste Bilder ergänzt |
| Betrieb hinter nginx mit Beispielkonfiguration aus `INSTALLATION.md` (HL-503) | bestanden | nginx 1.27 mit selbst signiertem Zertifikat auf Port 8443: `nginx -t` fehlerfrei, HSTS und CSP je genau einmal; gefälschtes `X-Forwarded-For` durch nginx ändert nichts (Sperre nach 5 Fehlversuchen greift) |
| Parallelbetrieb neben VAMIREO auf demselben Host (HL-508) | nur anhand der Konfiguration geprüft | eigener Projektname `vamireo-doku`, Port 8090 statt 8080, eigene Netze und Volumes; kein gemeinsamer Lauf. Risiko: Docker-Netz 172.30.0.0/16 bereits belegt – Prüfung und Abhilfe in `INSTALLATION.md`, Abschnitt 3 |

### Bekannte Abweichungen und offene Punkte

- HL-103: Willkommens- und Passwort-Mail gehen weiter direkt, nicht über die Warteschlange (ADR 0015, Abschnitt c).
- HL-001: `e2e/` und `scripts/` sind angelegt, aber noch leer (0.4.0 bzw. 0.2.0).
- PWA-Name in `manifest.webmanifest` ist noch „VAMIREO“ (HL-408, 0.4.0).
- Kerberos (HL-403) folgt mit 0.5.0; bis dahin keine Windows-Anmeldung auf dem Terminalserver.
- Nr. 71 (e): Host und Ausstattung des Servers sind noch offen.

---

Vorlage für weitere Versionen: Abschnitt „Version 0.1.0“ kopieren, Version anpassen und die
Tabellen mit den tatsächlichen Ergebnissen füllen.

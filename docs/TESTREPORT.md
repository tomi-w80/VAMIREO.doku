# Testreport

Ehrlicher Testreport nach TA §13: Hier steht nur, was tatsächlich gelaufen ist. Nicht
ausgeführte oder noch nicht vorhandene Prüfungen werden als solche benannt. Was wo geprüft wird,
beschreibt der [`TESTPLAN.md`](TESTPLAN.md).

---

## Version 1.0.0

| | |
|---|---|
| Version | 1.0.0 |
| Stand | Branch `claude/determined-fermi-dp7kbu` |
| Datum | 15.12.2026 |
| CI-Lauf | [Lauf 49581019672](https://github.com/tomi-w80/VAMIREO.doku/actions/runs/49581019672) auf `07a3515`: alle 10 Jobs grün. Backend mit SQLite 698 / 22 / 0, mit PostgreSQL 17 und Test-KDC 717 / 3 / 0, Mailpit 3 / 0 / 0; E2E 52 / 0 / 0. Der Job `probelauf-quelle` lief ohne die echte Quelle (Secret `VAMIREO_QUELLE_TOKEN` nicht eingerichtet) |
| Geprüft von | Claude Code (lokal); Anlass war der Lasttest NFR-001 als letzter offener Punkt vor 1.0.0 |

Neu: Lasttest nach NFR-001 (`tools/lasttest.py`, Lastdaten mit `python -m app.cli lastdaten`).
Der Lasttest fand einen Deadlock unter starker Last; behoben durch eine Begrenzung gleichzeitiger
Anfragen (`app/core/concurrency.py`, Einstellungen `LH_DB_POOL_SIZE`, `LH_DB_MAX_OVERFLOW`,
`LH_REQUEST_QUEUE_TIMEOUT_S`).

### Automatische Prüfungen

| Prüfung | Befehl / Ort | Ergebnis | Anzahl (bestanden / übersprungen / fehlgeschlagen) |
|---|---|---|---|
| Backend-Tests mit SQLite | `cd backend && pytest` | bestanden (neu: `test_lasttest.py`, `test_parallelitaet.py`) | 687 / 33 / 0 |
| Backend-Tests mit PostgreSQL 17 (lokal, Docker) | wie oben mit `LH_TEST_DATABASE_URL` | bestanden; übersprungen nur Test-KDC und Mailpit (lokal nicht vorhanden, in der CI vorhanden) | 706 / 14 / 0 |
| Lint und Format im Backend | `ruff check . && ruff format --check .` | bestanden | – |
| Frontend | `npm run lint && npm run typecheck && npm test && npm run build` | bestanden; keine Änderung am Frontend, aber `VERSION` und `CHANGELOG.md` werden beim Bau eingelesen | 180 / 0 / 0 |

### Lasttest NFR-001

**Aufbau:** Testrechner mit 4 Kernen und 15 GB Arbeitsspeicher (Linux-Container). PostgreSQL 17 im
Docker-Container `db` aus `compose.yaml`; die API lief direkt auf dem Rechner mit demselben Befehl
wie im Image (ein uvicorn-Prozess, `LH_ENVIRONMENT=development` wie im Teststapel). Die Images
`api` und `proxy` ließen sich in dieser Umgebung nicht bauen, weil die Paketquellen von Debian und
Alpine nicht erreichbar waren; gemessen wurde deshalb **ohne** den Proxy-Container und ohne den
nginx der Einrichtung. Lastdaten: 10.000 Klienten in 200 Gruppen, 50 Konten (2
Organisationsadministration in je 40 Gruppen = 2.000 Klienten, 8 Leitung, 40 Betreuungskräfte),
100.000 abgeschlossene Dokumentationen mit Fassung, 150 Entwürfe; Anlage in 238 s. Der Lastgenerator
lief auf demselben Rechner.

**Ablauf:** 50 Nutzer, Anmeldungen über 30 s verteilt, danach 300 s Messung; je Nutzer zufällig
gewichtete Ansichten mit 2–8 s Denkpause, Anfragen einer Ansicht wie im Browser bis zu sechs
gleichzeitig. Gemessen wird die Ladezeit je Ansicht bis zur letzten Antwort. Ziel: je zentraler
Ansicht p95 ≤ 3 s, keine fehlgeschlagene Anfrage.

**Ergebnis mit 1.0.0: bestanden.** 10.264 Anfragen, keine fehlgeschlagen.

| Ansicht | Anzahl | Fehler | Median (s) | p95 (s) | Maximum (s) |
|---|---|---|---|---|---|
| Startseite | 561 | 0 | 0,124 | 0,314 | 0,624 |
| Meine Klienten | 404 | 0 | 0,074 | 0,217 | 0,682 |
| Klientensuche | 386 | 0 | 0,038 | 0,137 | 0,298 |
| Klientenakte | 496 | 0 | 0,072 | 0,223 | 0,411 |
| Dokumentationen | 230 | 0 | 0,080 | 0,178 | 0,289 |
| Dokumentation anzeigen | 250 | 0 | 0,028 | 0,145 | 0,363 |
| Neue Dokumentation | 300 | 0 | 0,054 | 0,175 | 0,466 |
| *Dokumentation speichern (anlegen und abschließen)* | 305 | 0 | 0,070 | 0,331 | 0,782 |
| *Anmeldung* | 50 | 0 | 0,064 | 0,136 | 0,212 |

Langsamste Anfrage: `GET /api/clients/overview` mit p95 0,252 s (die beiden Konten der
Organisationsadministration sehen je 2.000 Klienten).

**Überlast und gefundener Fehler.** Mit kürzerer Denkpause steigt die Last. Vor der Korrektur:

| Lauf (50 Nutzer, 120 s) | Anfragen | fehlgeschlagen | Befund |
|---|---|---|---|
| Denkpause 1–3 s (etwa dreifache Last) | 467 | 423 | Deadlock: fast alle Anfragen nach 30 s mit 500 bzw. Zeitüberschreitung |
| Denkpause 0,5–1 s (etwa sechsfache Last) | 352 | 317 | wie oben; die API brauchte nach dem Lauf Minuten, bis sie wieder antwortete |

Ursache: Abhängigkeiten, Endpunkt und Prüfung der Antwort laufen in FastAPI als getrennte Schritte
im Thread-Pool (40 Threads). Dazwischen hielt eine Anfrage ihre Datenbankverbindung (Pool 5 + 10)
und wartete auf einen Thread, während neue Anfragen alle Threads belegten und auf eine Verbindung
warteten (`QueuePool limit … reached`, Stapel der Threads mit `py-spy` geprüft). Korrektur: höchstens
`LH_DB_POOL_SIZE` (10) Anfragen gleichzeitig in der Anwendung, weitere warten in der
Ereignisschleife; Pool 10 + 10. Nach der Korrektur:

| Lauf (50 Nutzer, 120 s) | Anfragen | fehlgeschlagen | p95 der langsamsten Ansicht |
|---|---|---|---|
| Denkpause 1–3 s | 8.814 | 0 | Startseite 1,30 s (übrige ≤ 0,80 s) |
| Denkpause 0,5–1 s | 9.056 | 0 | Startseite 3,09 s (übrige ≤ 1,85 s) |

Bei sechsfacher Last bleibt die API also ohne Fehler erreichbar; die Ladezeiten steigen
gleichmäßig. Der Durchsatz lag dabei bei etwa 75 Anfragen pro Sekunde, im NFR-Lauf bei etwa 31.

### Abnahme nach `ABNAHME.md`

| Teil | Ergebnis |
|---|---|
| Teil 1 – Grundausstattung nach TA §15 | abgehakt; Sichtprüfungen auf dem Server laut Projektleitung erledigt (15.12.2026); CI-Lauf 1.0.0 siehe oben |
| Teil 2 – Manuelle Prüfungen M1–M10 | M1–M8 und M10 bestanden (Testreport 0.5.4 und 0.5.5), M9 entfällt |
| Teil 3 – Inbetriebnahme und Freigabe | laut Projektleitung erledigt (15.12.2026); Freigabe 1.0.0 am 15.12.2026 nach bestandenem Lasttest |

### Bekannte Abweichungen und offene Punkte

- Der Lasttest lief nicht auf der Hardware der Einrichtung und ohne Proxy-Container und nginx; der
  Lastgenerator teilte sich den Rechner mit API und Datenbank. Die Werte sind deshalb ein Nachweis
  „unter Testbedingungen“ (NFR-001), keine Zusage für den Server. Wiederholung auf einer
  Testinstanz der Einrichtung: `tools/README.md`.
- Der Lasttest läuft nicht in der CI (Laufzeit, eigene Datenbank). Die CI prüft Lastdaten,
  Auswertung und Begrenzung mit `test_lasttest.py` und `test_parallelitaet.py`.
- Die Punkte von Teil 3 der Abnahme, SEC-006 und die Entscheidungen Nr. 1–4 und 6–8 sind laut
  Projektleitung erledigt; Nachweise und Inhalte liegen nicht im Repository (Entwicklungsplan,
  „Nachzutragen“).

---

## Version 0.5.5

| | |
|---|---|
| Version | 0.5.5 |
| Stand | Branch `claude/doku-0.5.5`, Pull Request [#13](https://github.com/tomi-w80/VAMIREO.doku/pull/13) |
| Datum | 14.12.2026 |
| CI-Lauf | [Lauf 49310632437](https://github.com/tomi-w80/VAMIREO.doku/actions/runs/49310632437) auf `6321b16`: alle 10 Jobs grün. Backend mit SQLite 681 / 22 / 0, mit PostgreSQL 17 und Test-KDC 700 / 3 / 0 (darin `test_fachdaten.py` mit dem Abbruch bei belegter Datenbank). ShellCheck mit `scripts/fachdaten-entfernen` ohne Befund |
| Geprüft von | Claude Code (lokal); Anlass war die Entscheidung Nr. 77, die Probeinstallation weiterzuverwenden |

Neu: `scripts/fachdaten-entfernen` (`python -m app.cli fachdaten-entfernen`) entfernt Klientendaten
und Demokonten, Einstellungen, eigene Konten, Fachbereiche, Gruppen und das Prüfprotokoll bleiben.
Auf PostgreSQL mit `TRUNCATE` (die unveränderlichen Tabellen lehnen `DELETE` per Trigger ab) und
höchstens 60 Sekunden Wartezeit auf Sperren.

### Automatische Prüfungen

| Prüfung | Befehl / Ort | Ergebnis | Anzahl (bestanden / übersprungen / fehlgeschlagen) |
|---|---|---|---|
| Fachdaten entfernen mit SQLite | `pytest tests/test_fachdaten.py tests/test_cli.py` | bestanden; der Test zur belegten Datenbank läuft nur auf PostgreSQL | 11 / 1 / 0 |
| Fachdaten entfernen mit PostgreSQL 16 (lokal) | wie oben mit `LH_TEST_DATABASE_URL` | bestanden, auch `test_busy_database_aborts_without_changes` (Abbruch ohne Änderung, wenn eine andere Sitzung die Tabelle sperrt) | 12 / 0 / 0 |
| Backend-Tests mit SQLite | `cd backend && pytest` | bestanden (mit Handbuch- und Versionsprüfung) | 681 / 22 / 0 |
| Lint und Format im Backend | `ruff check . && ruff format --check .` | bestanden | – |
| ShellCheck | Dateiliste wie im CI-Job `skripte`, neu mit `scripts/fachdaten-entfernen` | bestanden | 0 Befunde |
| Frontend | – | nicht erneut ausgeführt (keine Änderung am Frontend) | – |

### Bekannte Abweichungen und offene Punkte

- `scripts/fachdaten-entfernen` selbst ist nur mit ShellCheck geprüft, nicht in einem Compose-Lauf.
  Es ruft den getesteten Befehl und das bestehende `scripts/backup` auf.
- Abnahme auf dem Server nach `ABNAHME.md`: M1–M8 und M10 bestanden, M4 auf Terminalserver und
  Domänen-PC, M9 entfällt. Offen: Teil 3 mit `scripts/fachdaten-entfernen` (Nr. 77), Sperre in
  VAMIREO und Freigabe.

---

## Version 0.5.4

| | |
|---|---|
| Version | 0.5.4 |
| Stand | Branch `claude/doku-0.5.4`, Pull Request [#12](https://github.com/tomi-w80/VAMIREO.doku/pull/12) |
| Datum | 14.12.2026 |
| CI-Lauf | [Lauf 49298601575](https://github.com/tomi-w80/VAMIREO.doku/actions/runs/49298601575) auf `83fccbd`: alle Jobs grün. Backend mit SQLite 677 / 21 / 0, mit PostgreSQL 17 und Test-KDC (`LH_TEST_KDC=required`) 695 / 3 / 0. Auch `probelauf-quelle` lief und bestand |
| Geprüft von | Claude Code (lokal); Anlass war die Abnahme M4 (Windows-Anmeldung) auf dem Server der Einrichtung |

Erfahrungen aus M4: Die Windows-Anmeldung sperrte nach 5 Fehlversuchen die ganze Adresse – am
Terminalserver also alle Benutzer; `invalid_ticket` nannte keine Ursache; Platzhalter, Rolle
Verzeichnisadministration und das Neu-Erzeugen der Container nach einem Keytab-Tausch fehlten in
der Anleitung. Neu: Anmeldebremse je Person (bekannter Absender) und je Adresse mit eigener Grenze
(`LH_KERBEROS_ADDRESS_MAX_FAILURES`, Vorgabe 100), Kürzel der Ursache (`cause`) im Audit-Protokoll,
Selbsttest `python -m app.cli kerberos-test`, Installationsanleitung Abschnitt 15 neu gegliedert
(15.1–15.8).

### Automatische Prüfungen

| Prüfung | Befehl / Ort | Ergebnis | Anzahl (bestanden / übersprungen / fehlgeschlagen) |
|---|---|---|---|
| Kerberos mit echten Tickets eines lokalen MIT-KDC | `pytest tests/test_kerberos.py` | bestanden; neu u. a. `test_rate_limit_per_person` (Sperre eines Benutzers hält einen anderen an derselben Adresse nicht auf), `test_success_resets_person_counter`, `test_invalid_ticket_logs_cause_only` (Ursache `no_matching_key` bei falscher Keytab, kein Name, kein Fehlertext), `test_cause_of`, `test_self_test_ok_and_wrong_keytab` (Selbsttest gegen den KDC: in Ordnung bzw. „Kein Ticket vom Domänencontroller“ mit falscher Keytab) | 39 / 0 / 0 |
| Backend-Tests mit SQLite | `cd backend && pytest` | bestanden (mit Handbuch- und Versionsprüfung) | 677 / 21 / 0 |
| Lint und Format im Backend | `ruff check . && ruff format --check .` | bestanden | – |
| ShellCheck | Dateiliste wie im CI-Job `skripte` | bestanden | 0 Befunde |
| Frontend | – | nicht erneut ausgeführt (keine Änderung am Frontend) | – |

### Bekannte Abweichungen und offene Punkte

- Selbsttest und Ursachen sind gegen den lokalen MIT-KDC geprüft, nicht gegen das Active Directory
  der Einrichtung. Die Erkennung der Ursache beruht auf den Fehlertexten der MIT-Bibliothek; was
  sie nicht zuordnen kann, steht als `other`.
- Abnahme auf dem Server nach `ABNAHME.md`: M1–M8 und M10 bestanden, M4 auf dem Terminalserver
  (Domänen-PC offen), M9 entfällt (doku wird in der Quelle nach dem ERP-Pilot entfernt). Danach
  Neuinstallation mit leerer Datenbank und Version 1.0.0 (seit 0.5.5 statt dessen Nr. 77).

---

## Version 0.5.3

| | |
|---|---|
| Version | 0.5.3 |
| Stand | Branch `claude/doku-0.5.3`, Pull Request [#11](https://github.com/tomi-w80/VAMIREO.doku/pull/11) |
| Datum | 14.12.2026 |
| CI-Lauf | [Lauf 49261385974](https://github.com/tomi-w80/VAMIREO.doku/actions/runs/49261385974) auf `3fbd507`: alle Jobs grün. Backend mit SQLite 663 / 21 / 0, mit PostgreSQL 17 681 / 3 / 0. Im Job `images` meldete `tools/image-rechte.sh` für alle drei Images „OK“ (gebaut aus einer nur für den Eigentümer lesbaren Arbeitskopie). Im Job `probelauf` lief der ganze Probelauf mit solchen Images, der neue Update-Schritt lief durch. Der Job `probelauf-quelle` wurde **übersprungen** (Secret `VAMIREO_QUELLE_TOKEN` in diesem Lauf nicht verfügbar) |
| Geprüft von | Claude Code (lokal); Anlass war das erste Update auf dem Server der Einrichtung (0.5.1 → 0.5.2): API startete nicht, „docker-entrypoint.sh: Permission denied“ |

Ursache: `scripts/lib.sh` setzt `umask 077`; `scripts/update` holte den neuen Stand damit nur für
root lesbar, die Container laufen aber als eigener Benutzer. Neu: `git checkout` in
`scripts/update` mit `umask 022`, Rechte in den Dockerfiles von API, Proxy und Spracherkennung
gesetzt, `tools/image-rechte.sh`, Update-Schritt im Probelauf, Abhilfe in INSTALLATION Abschnitt 8.

### Automatische Prüfungen

| Prüfung | Befehl / Ort | Ergebnis | Anzahl (bestanden / übersprungen / fehlgeschlagen) |
|---|---|---|---|
| Ursache nachgestellt | Kopie des Repos, Stand mit geänderter `docker-entrypoint.sh` und `README.md`, `git checkout` unter `umask 077` | ohne Korrektur 700 / 600, mit `( umask 022 && git checkout … )` 755 / 644 | – |
| Backend-Tests mit SQLite | `cd backend && pytest` (mit Handbuch- und Versionsprüfung) | bestanden | 663 / 21 / 0 |
| Lint und Format im Backend | `ruff check . && ruff format --check .` | bestanden | – |
| Frontend | `npx vitest run`, `npm run build` | bestanden | 180 / 0 / 0 |
| ShellCheck | Dateiliste wie im CI-Job `skripte`, neu mit `tools/image-rechte.sh` | bestanden | 0 Befunde |
| Images aus nur für den Eigentümer lesbarer Arbeitskopie, `tools/image-rechte.sh` | CI-Job `images` | lokal nicht ausgeführt (Images lassen sich hier nicht bauen); in der CI bestanden | 3 Images ohne Befund, Startskript ausführbar |
| Probelauf mit solchen Images und echtem Update | CI-Job `probelauf` | lokal nicht ausgeführt; in der CI bestanden | – |

### Bekannte Abweichungen und offene Punkte

- Der Update-Schritt im Probelauf läuft nur in der CI, weil er vorübergehend einen Commit und
  einen Tag anlegt.
- Abnahme auf dem Server nach `ABNAHME.md` läuft; danach Version 1.0.0.

---

## Version 0.5.2

| | |
|---|---|
| Version | 0.5.2 |
| Stand | Branch `claude/doku-0.5.2`, Pull Request [#10](https://github.com/tomi-w80/VAMIREO.doku/pull/10) |
| Datum | 14.12.2026 |
| CI-Lauf | [Lauf 49238828595](https://github.com/tomi-w80/VAMIREO.doku/actions/runs/49238828595) auf `a5928f4`: alle Jobs grün. Backend mit SQLite 663 / 21 / 0, mit PostgreSQL 17 681 / 3 / 0. Im Job `probelauf` liefen die Startprüfung bei jeder Installation („Startprüfung in Ordnung: konfiguration, datenbank“) und der neue Schritt „Startprüfung meldet Fehler in .env verständlich“: `install` mit falschem `POSTGRES_PASSWORD` und mit `LH_MAIL=enable` brach mit der erwarteten Meldung ab, das Passwort erschien nicht in der Ausgabe. Der Job `probelauf-quelle` wurde **übersprungen** (Secret `VAMIREO_QUELLE_TOKEN` in diesem Lauf nicht verfügbar) |
| Geprüft von | Claude Code (lokal); Anlass waren Stolpersteine der Probeinstallation auf dem Server der Einrichtung |

Neu: Startprüfung für `.env` und Datenbank-Passwort (`app/startpruefung.py`, im Container-Start, in
`scripts/install` und `scripts/update`), korrigierte Hinweistexte (Kataloge unter VAMIREO.doku,
Zertifikatsdatei „nicht gefunden oder nicht lesbar“), Installationsanleitung 6.1, 12 und 13.3.

### Automatische Prüfungen

| Prüfung | Befehl / Ort | Ergebnis | Anzahl (bestanden / übersprungen / fehlgeschlagen) |
|---|---|---|---|
| Backend-Tests mit SQLite | `cd backend && pytest` (mit Handbuch- und Versionsprüfung) | bestanden | 663 / 21 / 0 |
| davon neu: Startprüfung | `tests/test_startpruefung.py`: gültige Konfiguration; unerlaubte Auswahlwerte, Prüfung über mehrere Werte, Zahl und Schalter mit deutscher Meldung; geheime Werte nie in der Ausgabe; falsches Datenbank-Passwort erklärt ohne Serverdetails; andere Datenbankfehler | bestanden | 11 / 0 / 0 |
| Lint und Format im Backend | `ruff check . && ruff format --check .` | bestanden | – |
| Frontend | `npm run lint`, `npm run typecheck`, `npx vitest run`, `npm run build` | bestanden | 180 / 0 / 0 (24 Dateien); neu je ein positiver und negativer Test für die Hinweise zu Fachbereichen und Nachrichtenvorlagen |
| ShellCheck | Dateiliste wie im CI-Job `skripte` | bestanden | 0 Befunde |
| Trivy | `trivy fs` und Images wie in den CI-Jobs `trivy`, `images` | lokal nicht ausgeführt (nicht installiert); in der CI bestanden | 0 Befunde |
| Probelauf mit Startprüfung (falsches Datenbank-Passwort, `LH_MAIL=enable`) | CI-Jobs `probelauf`, `probelauf-quelle` | lokal nicht ausgeführt (keine Docker-Images); in der CI `probelauf` bestanden, `probelauf-quelle` übersprungen (siehe CI-Lauf) | – |

### Bekannte Abweichungen und offene Punkte

- `scripts/restore` ruft die Startprüfung nicht auf; es stellt `.env` nicht wieder her und nutzt die
  laufende Konfiguration.
- Abnahme auf dem Server nach `ABNAHME.md` läuft; danach Version 1.0.0.

---

## Version 0.5.1

| | |
|---|---|
| Version | 0.5.1 |
| Stand | Branch `claude/doku-0.5.1`, Pull Request [#8](https://github.com/tomi-w80/VAMIREO.doku/pull/8) |
| Datum | 13.12.2026 |
| CI-Lauf | [Lauf 49092768696](https://github.com/tomi-w80/VAMIREO.doku/actions/runs/49092768696) auf `71e709e`: alle zehn Jobs grün. Im Job `probelauf` meldete `check-vamireo-sperre` vor dem Entzug 4 doku-Rollen (Rückgabe 1), danach die Sperre (Rückgabe 0), die ERP-Rolle blieb; das erste Konto in der leeren Installation wurde angelegt. Der Job `probelauf-quelle` wurde **übersprungen**, weil das Secret `VAMIREO_QUELLE_TOKEN` in diesem Lauf nicht verfügbar war; gegen die echte Quelle VAMIREO 0.37.5 sind die neuen Schritte damit nicht geprüft |
| Geprüft von | Claude Code (lokal); Abnahme durch die Projektleitung steht aus (`ABNAHME.md`) |

Keine Änderung an Backend oder Oberfläche: neu sind `scripts/check-vamireo-sperre`, zwei Schritte im
Probelauf und Dokumentation (Inbetriebnahme mit leerer Datenbank, Nr. 75; Abnahmeprotokoll).

### Automatische Prüfungen

| Prüfung | Befehl / Ort | Ergebnis | Anzahl (bestanden / übersprungen / fehlgeschlagen) |
|---|---|---|---|
| Backend-Tests mit SQLite | `cd backend && pytest` (mit Handbuch- und Versionsprüfung) | bestanden | 652 / 21 / 0 |
| Frontend-Tests | `cd frontend && npx vitest run` | bestanden | 176 / 0 / 0 (24 Dateien) |
| ShellCheck | Dateiliste wie im CI-Job `skripte`, neu `scripts/check-vamireo-sperre` | bestanden | 0 Befunde |
| Trivy (Abhängigkeiten, Secrets, Konfiguration; HIGH/CRITICAL) | `trivy fs` wie im CI-Job | bestanden | 0 Befunde |
| `scripts/check-vamireo-sperre` | lokal gegen eine PostgreSQL-Datenbank mit Demodaten, der Compose-Aufruf ersetzt über `QUELLE_COMPOSE` | bestanden | Rollen vergeben → Rückgabe 1; nach Entzug → Rückgabe 0, ERP-Rolle weiter gezählt; Datenbank nicht erreichbar → Rückgabe 2 |
| Probelauf mit neuen Schritten (Sperre, erstes Konto in leerer Installation) | CI-Jobs `probelauf`, `probelauf-quelle` | lokal nicht ausgeführt (keine Docker-Images, Debian-Paketquellen gesperrt); in der CI `probelauf` bestanden, `probelauf-quelle` übersprungen (siehe CI-Lauf) | – |

### Bekannte Abweichungen und offene Punkte

- Abnahme auf dem Server nach `ABNAHME.md` (Teil 1–3) steht aus; danach Version 1.0.0.
- Nr. 75 ist vorläufig entschieden (Start mit leerer Datenbank). Nr. 76 ist entschieden:
  Zwei-Faktor nur für die Systemadministration Pflicht, für die Organisationsadministration
  freiwillig (AUTH-008).
- Wie 0.5.0: Windows-Anmeldung mit dem echten AD, App auf echten Geräten und WhatsApp (Nr. 74)
  sind nicht automatisch geprüft.

---

## Version 0.5.0

| | |
|---|---|
| Version | 0.5.0 |
| Stand | Branch `claude/doku-0.5.0`, Pull Request [#7](https://github.com/tomi-w80/VAMIREO.doku/pull/7) |
| Datum | 13.12.2026 |
| CI-Lauf | [Lauf 49087322701](https://github.com/tomi-w80/VAMIREO.doku/actions/runs/49087322701) auf `d8d84fd`: alle zehn Jobs grün (backend, frontend, handbuch-hinweis, skripte, compose, e2e, images, probelauf, probelauf-quelle, trivy); Backend mit PostgreSQL 17.12 und lokalem KDC (`LH_TEST_KDC=required`): 670 / 3 / 0, mit SQLite 652 / 21 / 0, Mailpit 3 / 0 / 0; E2E 52 / 0 / 0; API-Image mit `gssapi` gebaut, Images ohne Befund (HIGH/CRITICAL) |
| Geprüft von | Claude Code (lokal); Abnahme durch die Projektleitung steht aus |

### Automatische Prüfungen

| Prüfung | Befehl / Ort | Ergebnis | Anzahl (bestanden / übersprungen / fehlgeschlagen) |
|---|---|---|---|
| Backend-Lint | `cd backend && ruff check . && ruff format --check .` | bestanden | – |
| Backend-Tests mit SQLite | `cd backend && pytest` (lokaler MIT-KDC vorhanden) | bestanden | 652 / 21 / 0 |
| Backend-Tests mit PostgreSQL | `LH_TEST_DATABASE_URL=… LH_TEST_KDC=required pytest`, lokal PostgreSQL 16, ohne Mailpit | bestanden bis auf die Versionsprüfung (siehe unten) | 669 / 3 / 1 |
| Neue Tests 0.5.0 (Teil der Backend-Tests) | `test_kerberos.py` mit echten Tickets des lokalen KDC | bestanden | 25 / 0 / 0 |
| Migrationen | `alembic upgrade head`, `alembic check`, `downgrade 0002`, `upgrade head` auf PostgreSQL | bestanden | – |
| Frontend (Lint, Typprüfung, Tests, Build) | `cd frontend && …` | bestanden | 176 / 0 / 0 (24 Dateien), neu `Login.test.tsx`, `admin/WindowsLogin.test.tsx` |
| ShellCheck | Dateiliste wie im CI-Job `skripte` | bestanden | 0 Befunde |
| Trivy (Abhängigkeiten, Secrets, Konfiguration; HIGH/CRITICAL) | Trivy 0.77.0, `trivy fs` wie im CI-Job | bestanden | 0 Befunde |
| Docker-Images, Teststapel mit Compose, E2E im Stapel, Probelauf | CI-Jobs `compose`, `e2e`, `images`, `probelauf` | lokal nicht ausgeführt: Die Paketquellen von Debian sind in dieser Umgebung gesperrt, die Images lassen sich nicht bauen. In der CI bestanden, auch die neue Bau-Stufe für `gssapi` im API-Image | – |
| Ticket-Tests in der CI | CI-Job `backend` mit `LH_TEST_KDC=required` | bestanden (siehe CI-Lauf) | – |

**PostgreSQL-Version:** Wie bei 0.4.0 stand lokal nur PostgreSQL 16 zur Verfügung; deshalb schlägt
nur die Prüfung „Server-Version mindestens 17“ (HL-201) in `test_grundschema.py` fehl. In der CI
läuft PostgreSQL 17.

**Einmaliger Ausfall:** Im ersten vollständigen Lauf mit PostgreSQL schlug zusätzlich
`test_care_and_pdf.py::test_pdf_respects_permissions_and_marks_drafts` fehl. Einzeln, mit den
vorangehenden Testdateien und in einem zweiten vollständigen Lauf war er grün; die Ursache ist
nicht geklärt. Der Test betrifft nicht die Änderungen von 0.5.0.

**Simulation:** Die Tickets stellt ein lokaler MIT-KDC aus (`tests/kdc.py`, Bereich
`VAMIREO.TEST`), das Active Directory ist nachgebildet. Eine Anmeldung mit einem echten
Windows-Ticket aus dem AD der Einrichtung ist damit **nicht** geprüft; das ist ein manueller Test
vor 1.0.0 (TESTPLAN §3).

### Handbuchbilder

Neu: `windows-anmeldung` (sys → Verzeichnisdienst, Abschnitt Windows-Anmeldung mit Keytab) und
`anmeldung-windows` (Anmeldeseite mit „Mit Windows-Anmeldung anmelden“), erzeugt mit
`tools/handbuch-bilder.cjs` gegen Demodaten mit einer synthetischen Keytab (zufällige Schlüssel)
und einzeln angesehen. Die übrigen Bilder sind unverändert.

### Abnahmetests nach Pflichtenheft §13

Wie 0.4.0. Betroffen von 0.5.0 sind:

| Abnahmetest | Ergebnis 0.5.0 | Bemerkung |
|---|---|---|
| AT-03 LDAP-Berechtigung | bestanden (automatisch) | zusätzlich Windows-Anmeldung: nur mit Mitgliedschaft in der VAMIREO-Gruppe, Anlage und Zuordnung wie bei der AD-Anmeldung, Ablehnung bei fremdem Bereich, Wiederholung und NTLM |
| AT-14 PDF-Ausgabe | bestanden | ein einmaliger, nicht reproduzierbarer Ausfall (siehe oben) |
| AT-20 Sicherheit | bestanden | zusätzlich: nur AES, Schutz gegen Wiederholung, keine Sys-Rechte für Windows-Konten, Audit ohne Namen |

### Bekannte Abweichungen und offene Punkte

- Windows-Anmeldung mit dem echten AD, auf dem Terminalserver und mit Gruppenrichtlinien: manueller
  Test vor 1.0.0.
- Installation der App auf echten Geräten (TA-W04): manueller Test vor 1.0.0.
- WhatsApp: nur Simulation (Nr. 74).

---

## Version 0.4.0

| | |
|---|---|
| Version | 0.4.0 |
| Stand | Branch `claude/doku-0.4.0`, Pull Request [#6](https://github.com/tomi-w80/VAMIREO.doku/pull/6) |
| Datum | 12.12.2026 |
| CI-Lauf | [Lauf 49024695147](https://github.com/tomi-w80/VAMIREO.doku/actions/runs/49024695147) auf `d3f93f8`: alle zehn Jobs grün (backend, frontend, handbuch-hinweis, skripte, compose, e2e, images, probelauf, probelauf-quelle, trivy); Backend mit PostgreSQL 17.12: 643 / 3 / 0, mit SQLite 625 / 21 / 0, Mailpit 3 / 0 / 0; E2E 52 / 0 / 0; Images api, proxy, stt ohne Befund (HIGH/CRITICAL) |
| Geprüft von | Claude Code (lokal); Abnahme durch die Projektleitung steht aus |

### Automatische Prüfungen

| Prüfung | Befehl / Ort | Ergebnis | Anzahl (bestanden / übersprungen / fehlgeschlagen) |
|---|---|---|---|
| Backend-Lint | `cd backend && ruff check . && ruff format --check .` | bestanden | – |
| Backend-Tests mit SQLite | `cd backend && pytest` | bestanden | 625 / 21 / 0 (übersprungen: nur mit PostgreSQL oder Mailpit sinnvolle Tests) |
| Backend-Tests mit PostgreSQL und Mailpit | `LH_TEST_DATABASE_URL=… LH_TEST_SMTP_HOST=… pytest`, lokal PostgreSQL 16 und Mailpit | bestanden bis auf die Versionsprüfung (siehe unten); die drei Mailpit-Tests liefen mit | 645 / 0 / 1 |
| Neue Tests 0.4.0 (Teil der Backend-Tests) | `test_endpunkte.py`, `test_mail_sys.py`, `test_mailpit.py`, `test_whatsapp_simulation.py`, `test_proxy_header.py` | bestanden | 186 / 15 / 3 / 8 / 6 Testfälle |
| Frontend (Lint, Typprüfung, Tests, Build) | `cd frontend && …` | bestanden | 172 / 0 / 0 (23 Dateien) |
| E2E mit Playwright und axe | `e2e/browser`, gegen `vite preview` und `uvicorn` mit PostgreSQL 16 und `seed-demo` | bestanden | 52 / 0 / 0 (Desktop hell und dunkel, Telefon, Tablet) |
| ShellCheck | alle Skripte in `scripts/`, neu `tools/handbuch-hinweis.sh` | bestanden | 0 Befunde |
| Trivy (Abhängigkeiten, Secrets, Konfiguration; HIGH/CRITICAL) | Trivy 0.77.0, `trivy fs` wie im CI-Job | bestanden | 0 Befunde |
| `npm audit` für `e2e/browser` | – | bestanden | 0 Befunde |
| Teststapel mit Docker Compose, E2E im Stapel, Trivy für die Images, Probelauf | CI-Jobs `compose`, `e2e`, `images`, `probelauf` | lokal nicht ausgeführt (Docker Hub: Rate-Limit); in der CI bestanden, siehe CI-Lauf und unten | – |

**PostgreSQL-Version:** Wie bei 0.3.0 stand lokal nur PostgreSQL 16 zur Verfügung. Deshalb
schlägt dort genau die Prüfung „Server-Version mindestens 17“ (HL-201) in `test_grundschema.py`
fehl; der Spaltenvergleich im selben Test lief vorher durch. In der CI läuft PostgreSQL 17.

**In der CI gefunden und behoben** (erste Läufe auf `748ea4d`, `b6fdb11`, `cf318df`):
- `compose`: Der Prüfschritt fragte `/api/health` mit HEAD ab, die API antwortet darauf mit 405.
  Jetzt GET; die Prüfung „Header genau einmal“ ist unverändert.
- `images`: Trivy fand im API-Image 9 HIGH-Lücken in Debian-Paketen (glibc, OpenSSL, zstd), für
  die es Updates gab. Die Images spielen beim Bauen jetzt die Sicherheitsupdates der
  Systempakete ein; danach alle drei ohne Befund. Der Job prüft jetzt alle Images, bevor er scheitert.
- `e2e`: „Meine Klienten“ war auf dem Telefon 366 statt 360 px breit. Ursache war die breitere
  Systemschrift des Runners (DejaVu Sans); lokal damit nachgestellt und behoben, alle doku-Seiten
  auf dem Telefon mit dieser Schrift nachgemessen.

**Simulation:** Die E-Mail-Tests gegen Mailpit (`test_mailpit.py`) und die WhatsApp-Tests
(`test_whatsapp_simulation.py`, `test_messages.py`) laufen gegen nachgebildete Dienste (TA-T03).
Ein Versand über den Mailserver der Einrichtung oder ein echtes WhatsApp-Konto ist damit
**nicht** geprüft. Für WhatsApp steht der Ablauf der Erprobung im Administrationshandbuch (B11),
Ort und Testgerät sind offen (Nr. 74).

**E2E lokal:** Lokal liefen die Browser-Tests gegen `vite preview` statt gegen den Proxy-Container.
Die Content-Security-Policy des Proxys war dabei nicht aktiv; das prüft der CI-Job `e2e` (bestanden).
Telefon- und Offline-Tests liefen zusätzlich zweimal hintereinander (`--repeat-each=2`) ohne
Ausfall.

### Handbuchbilder

Alle 15 Bilder mit `tools/handbuch-bilder.cjs` gegen eine frisch angelegte Demodatenbank neu
erzeugt und einzeln angesehen. Neu: `handbuch` (Benutzerhandbuch in der Anwendung) und
`mailserver`; `mailversand` zeigt jetzt das Versandprotokoll. Die Bilder liegen in
`docs/bilder/`, ein Test prüft, dass jedes Bild verwendet wird und jedes verwendete Bild
vorhanden ist.

### Abnahmetests nach Pflichtenheft §13

Wie 0.3.0. Betroffen von 0.4.0 sind:

| Abnahmetest | Ergebnis 0.4.0 | Bemerkung |
|---|---|---|
| AT-18 Mobil | bestanden (automatisch) | erstmals geprüft: Telefon 360 px und Tablet 768 px ohne waagerechtes Scrollen, Navigation als Schublade, Bedienelemente mindestens 44 px, Offline-Schnelldokumentation mit späterer Übertragung (`mobil.spec.ts`, `offline.spec.ts`). Installation auf echten Geräten steht aus (TESTPLAN §3) |
| AT-20 Sicherheit | bestanden | zusätzlich: jeder Endpunkt mit Anmeldung und Rechten geprüft (HL-411), Sicherheits-Header genau einmal (HL-410) |

### Bekannte Abweichungen und offene Punkte

- Installation der App auf echten Geräten (TA-W04) ist ein manueller Test vor 1.0.0.
- E-Mail: Abweichung zu TA-M08 und Empfängerkreis für den Hinweis auf neue Versionen (TA-M07)
  sind in Nr. 72 und 73 beschrieben.
- WhatsApp: nur Simulation; Erprobung mit dem Konto der Einrichtung offen (Nr. 74).
- Kerberos (HL-403) folgt mit 0.5.0.

---

## Version 0.3.0

| | |
|---|---|
| Version | 0.3.0 |
| Stand | Branch `claude/doku-0.3.0`, Pull Request [#5](https://github.com/tomi-w80/VAMIREO.doku/pull/5) |
| Datum | 12.12.2026 |
| CI-Lauf | [Lauf 49011548041](https://github.com/tomi-w80/VAMIREO.doku/actions/runs/49011548041) auf `67cba4f`: alle sieben Jobs grün (backend, frontend, skripte, compose, probelauf, probelauf-quelle, trivy); Backend mit PostgreSQL 17.12: 425 / 0 / 0, mit SQLite 407 / 18 / 0 |
| Geprüft von | Claude Code (lokal); Abnahme durch die Projektleitung steht aus |

### Automatische Prüfungen

| Prüfung | Befehl / Ort | Ergebnis | Anzahl (bestanden / übersprungen / fehlgeschlagen) |
|---|---|---|---|
| Backend-Lint | `cd backend && ruff check . && ruff format --check .` | bestanden | – |
| Backend-Tests mit SQLite | `cd backend && pytest` | bestanden | 407 / 18 / 0 (übersprungen: nur mit PostgreSQL sinnvolle Tests) |
| Backend-Tests mit PostgreSQL | `LH_TEST_DATABASE_URL=… pytest`, lokal PostgreSQL 16 | bestanden bis auf die Versionsprüfung (siehe unten) | 424 / 0 / 1 |
| Neue Tests 0.3.0 (Teil der Backend-Tests) | `test_zwei_faktor.py`, `test_sys_rechte.py`, `test_system.py` | bestanden | 34 Testfunktionen (21 / 8 / 16 Testfälle mit Parametern) |
| Migrationen hoch/runter, `alembic check` | lokal PostgreSQL 16 | bestanden: `upgrade head` (0001, 0002), „No new upgrade operations detected“, `downgrade base`, erneut `upgrade head` | – |
| Frontend (Lint, Typprüfung, Tests, Build) | `cd frontend && …` | bestanden | 141 / 0 / 0 (20 Dateien) |
| ShellCheck | alle Skripte in `scripts/`, neu `scripts/reset-2fa` | bestanden | 0 Befunde |
| Trivy (Abhängigkeiten, Secrets, Konfiguration; HIGH/CRITICAL) | Trivy 0.77.0, `trivy fs` wie im CI-Job | bestanden | 0 Befunde |
| Teststapel mit Docker Compose, Probelauf | CI-Jobs `compose`, `skripte`, `probelauf` | in der CI bestanden; lokal nicht ausgeführt (Docker in der Arbeitsumgebung nicht verfügbar) | – |

**PostgreSQL-Version:** Lokal stand nur PostgreSQL 16 zur Verfügung. Deshalb schlägt dort genau
die Prüfung „Server-Version mindestens 17“ (HL-201) in `test_grundschema.py` fehl; der
Spaltenvergleich im selben Test lief vorher durch. In der CI mit PostgreSQL 17.12 ist der Test bestanden.

### Handbuchbilder

Alle 14 Bilder mit `tools/handbuch-bilder.cjs` gegen eine frisch angelegte Demodatenbank
(`seed-demo`, `tools/handbuch_demodaten.py`) neu erzeugt und einzeln angesehen. Neu:
`anmeldung-bestaetigen`, `zwei-faktor-einrichten`, `wiederherstellungscodes`, `einstellungen`,
`audit-protokoll`, `kataloge`. QR-Code, Schlüssel und Wiederherstellungscodes in den Bildern
gehören zu einem Demokonto der Bilddatenbank, die danach gelöscht wird.

### Abnahmetests nach Pflichtenheft §13

Wie 0.2.0. Betroffen von 0.3.0 sind:

| Abnahmetest | Ergebnis 0.3.0 | Bemerkung |
|---|---|---|
| AT-03 LDAP-Berechtigung | bestanden | zusätzlich: Sys-Rollen an AD-Konten wirken nicht (HL-402) |
| AT-04 Lokalkonto | bestanden | zusätzlich: Zwei-Faktor-Pflicht für Konten mit Sys-Rechten (HL-401) |
| AT-20 Sicherheit | bestanden | zusätzlich Passwortregeln, Begrenzung der Code-Versuche, verschlüsselter Zwei-Faktor-Schlüssel |

AT-18 (mobil) bleibt automatisch ungeprüft bis 0.4.0.

### Bekannte Abweichungen und offene Punkte

- Bestehende Konten mit Sys- und fachlichen Rollen werden nur markiert, nicht automatisch
  getrennt (Entscheidung zu Nr. 26). Das übernommene Admin-Konto ist davon voraussichtlich
  betroffen; die Administration trennt es nach der Übernahme selbst.
- Der Zwei-Faktor-Schlüssel ist mit `LH_SECRET_KEY` verschlüsselt. Wird der Schlüssel geändert,
  müssen alle Konten die Zwei-Faktor-Anmeldung neu einrichten (`scripts/reset-2fa`).
- Kerberos (HL-403) folgt mit 0.5.0; bis dahin gibt es nur Anmeldung mit Passwort.

---

## Version 0.2.0

| | |
|---|---|
| Version | 0.2.0 |
| Stand | Branch `claude/doku-0.2.0`, Commit `eb7d26f`, Pull Request [#3](https://github.com/tomi-w80/VAMIREO.doku/pull/3) |
| Datum | 12.12.2026 |
| CI-Lauf | [Lauf 49003961309](https://github.com/tomi-w80/VAMIREO.doku/actions/runs/49003961309) auf `eb7d26f`: alle Jobs grün (backend, frontend, skripte, compose, trivy, probelauf); `probelauf-quelle` ohne Secret übersprungen. Der erste Lauf auf `52d702c` scheiterte an ShellCheck (`lib.sh` vom Wurzelverzeichnis aus nicht gefunden), behoben mit `source-path=SCRIPTDIR` in `scripts/.shellcheckrc` |
| Geprüft von | Claude Code (lokal); Abnahme durch die Projektleitung steht aus |

### Automatische Prüfungen

| Prüfung | Befehl / Ort | Ergebnis | Anzahl (bestanden / übersprungen / fehlgeschlagen) |
|---|---|---|---|
| Backend-Lint | `cd backend && ruff check . && ruff format --check .` | bestanden | – |
| Backend-Tests mit SQLite | `cd backend && pytest` | bestanden | 360 / 18 / 0 (übersprungen: nur mit PostgreSQL sinnvolle Tests, darunter 12 der Übernahme) |
| Backend-Tests mit PostgreSQL 17 | `LH_TEST_DATABASE_URL=… pytest` | bestanden | 378 / 0 / 0 |
| Übernahme (Teil der Backend-Tests) | `backend/tests/test_uebernahme.py` mit PostgreSQL 17 | bestanden | 13 / 0 / 0 (mit SQLite: 1 / 12 / 0) |
| Frontend (Lint, Typprüfung, Tests, Build) | `cd frontend && …` | bestanden | 93 / 0 / 0 (17 Dateien) |
| ShellCheck | alle Skripte in `scripts/` und `e2e/uebernahme/probelauf.sh` | bestanden | 0 Befunde |
| Trivy (Abhängigkeiten, Secrets, Konfiguration; HIGH/CRITICAL) | Trivy 0.77.0, `trivy fs` wie im CI-Job | bestanden | 0 Befunde |
| Probelauf mit simulierter Quelle (HL-307, HL-507, AT-17) | `e2e/uebernahme/probelauf.sh simuliert`, lokal mit gebauten Abbildern | bestanden | Dauer siehe unten |

### Probelauf mit der echten Quelle VAMIREO 0.37.5 (lokal)

In der CI läuft der Job `probelauf-quelle` nur mit dem Secret `VAMIREO_QUELLE_TOKEN`; es ist noch
nicht eingerichtet, der Job wird deshalb übersprungen. Lokal wurde die echte Quelle geprüft:
Arbeitskopie von VAMIREO auf Commit `25d33ec`, Abbild aus deren Dockerfile, Stapel aus
`infra/compose.yaml` (PostgreSQL 16 wie in der Quelle), Migrationsstand `0042`.

| Schritt | Ergebnis |
|---|---|
| Quelle befüllen | `seed-demo`, ein PDF-Anhang über die API, `e2e/uebernahme/quelle_erp.sql` |
| `scripts/export-from-vamireo --quelle …` | 245 Zeilen in 38 Tabellen, 1 Datei; Übergabedatei 44 KB; Dauer 1 s |
| `scripts/import-from-vamireo` | „ohne Abweichung übernommen“; gefiltert: 2 Protokolleinträge (erp/project), 1 ERP-Rolle, 122 ERP-/project-Rechte, 1 eigene Einstellung (`announced_version`); Dauer 2 s; Übergabedatei gelöscht und im Protokoll vermerkt |
| Prüfung über die API (`probelauf.py pruefen`) | 9 von 9 Prüfungen bestanden |
| Zweite Übernahme in das befüllte Ziel | abgewiesen („Die Dateiablage des Ziels enthält bereits doku-Dateien.“), Übergabedatei erhalten |

### Sicherung und Wiederherstellung (lokal)

| Prüfung | Ergebnis |
|---|---|
| `backup` → Daten und Datei ändern → `restore --ja` | Datenbank und Dateiablage auf dem Stand der Sicherung, nachträglich angelegte Datei entfernt; Dauer der Wiederherstellung 25 s |
| Falsche Passphrase | abgewiesen, bevor etwas geändert wird |
| Beschädigte Datei (ein Byte geändert) | Prüfsumme stimmt nicht, abgewiesen |
| Ohne `--ja`, Bestätigung verweigert | abgebrochen |
| `update` ohne Tag | Sicherung, Neustart, Version und Migrationsstand angezeigt |
| `update vX.Y.Z` mit geänderter Arbeitskopie | abgewiesen |
| `install --nur-konfiguration` | `.env` ohne Platzhalter, Passphrase-Datei mit Rechten 600; `http://` außer für 127.0.0.1/localhost abgewiesen |

Dauer im Probelauf (simulierte Quelle, lokal):

| Schritt | Dauer |
|---|---|
| Installation | 32 s |
| Ausfuhr | 1 s |
| Übernahme | 2 s |
| Sicherung | 1 s |
| Wiederherstellung | 25 s |

Im CI-Job `probelauf` (Lauf 49003961309): Installation 32 s, Ausfuhr 1 s, Übernahme 2 s,
Sicherung 0 s, Wiederherstellung 24 s; alle 9 Prüfungen nach Übernahme und Wiederherstellung
in Ordnung.

Die Wiederherstellung wartet überwiegend auf den Neustart der Dienste. Gemessen mit Demodaten
(Sicherung 132 KB); mit echten Datenmengen ist die Dauer vor dem Echtbetrieb erneut zu messen.

Hinweis: Lokal wurden die Abbilder wie bei 0.1.0 mit einer Hilfsdatei gebaut, die nur die
Zertifikate des Netzwerk-Proxys der Arbeitsumgebung ergänzt; die Skripte liefen mit `DOKU_BUILD=0`.

### Abnahmetests nach Pflichtenheft §13

Wie 0.1.0, mit einer Änderung:

| Abnahmetest | Ergebnis 0.2.0 | Bemerkung |
|---|---|---|
| AT-17 Backup/Restore | bestanden | lokal und im CI-Job `probelauf`: Sicherung, Neuinstallation ohne Daten, Wiederherstellung; danach Anmeldung, Anhang inhaltsgleich und PDF über die API |

AT-18 (mobil) bleibt automatisch ungeprüft bis 0.4.0.

### Bekannte Abweichungen und offene Punkte

- HL-307 verlangt „die Demodaten des Handbuchs“: Verwendet werden die Demodaten von `seed-demo`
  (Grundlage der Handbuchbilder) und ein Anhang. `tools/handbuch_demodaten.py` ergänzt nur
  E-Mail-Aufträge, die nicht übernommen werden.
- HL-307 verlangt danach „die doku-Abnahmetests grün“: Im Ziel prüft der Probelauf Anmeldung,
  Klienten, Dokumentation, Anhang, PDF und Rechte über die API. Die vollständigen Abnahmetests
  laufen als Backend-Tests, nicht gegen die übernommenen Daten.
- Der Job `probelauf-quelle` braucht das Secret `VAMIREO_QUELLE_TOKEN` (Leserecht auf
  `tomi-w80/VAMIREO`); bis dahin ist die echte Quelle nur lokal geprüft.
- Die Echtheit einer Sicherung sichert die Verschlüsselung; ein Wechsel der Passphrase ist noch
  nicht vorgesehen (ADR 0016).
- Nr. 71 (e): Host und Ausstattung des Servers sind noch offen.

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
- HL-001: `e2e/` und `scripts/` sind angelegt, aber noch leer (0.4.0 bzw. 0.2.0). Mit 0.2.0 erledigt für `scripts/`.
- PWA-Name in `manifest.webmanifest` ist noch „VAMIREO“ (HL-408, 0.4.0).
- Kerberos (HL-403) folgt mit 0.5.0; bis dahin keine Windows-Anmeldung auf dem Terminalserver.
- Nr. 71 (e): Host und Ausstattung des Servers sind noch offen.

---

Vorlage für weitere Versionen: Abschnitt einer Version kopieren, Version anpassen und die
Tabellen mit den tatsächlichen Ergebnissen füllen.

# Changelog

Alle nennenswerten Änderungen an VAMIREO.doku. Format nach
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[Semantic Versioning](https://semver.org/lang/de/). Die Versionsnummer steht nur in `VERSION`.

Pflege: Jede Version bekommt eine Überschrift `## [X.Y.Z] - JJJJ-MM-TT – Titel` und darunter
Abschnitte (`### Hinzugefügt`, `### Geändert`, `### Entfernt`, `### Behoben`, `### Sicherheit`)
mit Aufzählungspunkten. Die Software-Info der Anwendung und der E-Mail-Hinweis nach einem Update
lesen diese Datei; ein Aufzählungspunkt ist ein Absatz und steht in einer Zeile.

## [0.1.0] - 2026-12-12 – Eigenständige Anwendung

### Hinzugefügt

- VAMIREO.doku läuft als eigenständige Anwendung mit eigenem Server, eigener Datenbank und eigenen Versionen. Grundlage ist der Stand von VAMIREO 0.37.5 (Commit 25d33ec); die Funktionen der Betreuungsdokumentation sind unverändert (HL-105).
- Die Anwendung läuft unter eigener Adresse hinter dem Webserver der Einrichtung; die Adresse ist einstellbar (`LH_PUBLIC_URL`).
- Eine allgemeine E-Mail-Warteschlange verschickt den Hinweis auf eine neue Version über den Worker-Dienst und wiederholt den Versand bei vorübergehenden Fehlern. Unter sys → E-Mail-Versand sind die Aufträge zu sehen; fehlgeschlagene lassen sich erneut senden oder verwerfen.
- Betrieb hinter dem nginx der Einrichtung: Nur der Proxy-Container ist erreichbar, standardmäßig an `127.0.0.1:8090`; `docs/INSTALLATION.md` enthält eine geprüfte nginx-Beispielkonfiguration und die Schritte für einen Wechsel der Adresse.
- Testbetrieb mit `compose.test.yaml` und eine CI mit Backend-Tests auf SQLite und PostgreSQL 17, Migrationen hin und zurück, Frontend-Prüfungen, Teststapel mit Compose und Trivy.
- Sicherheitsdokument `docs/SICHERHEIT.md` und die Dokumente nach den technischen Anforderungen (Architektur, Datenmodell, Rollen und Rechte, Testplan u. a.).

### Geändert

- Die Navigation hat nur noch die Reiter doku und sys. E-Mails, PDFs und die Oberfläche heißen „VAMIREO.doku“.
- Datenbank PostgreSQL 17 mit neuer Grundmigration; Versionsnummer und Änderungshistorie stehen nur noch in `VERSION` und `CHANGELOG.md`.

### Sicherheit

- Ändernde Anfragen mit fremder Herkunft (`Origin`) weist die API ab (HL-505).
- Weitergeleitete Header (`X-Forwarded-For`, `X-Forwarded-Proto`) gelten nur vom Proxy-Container, dieser glaubt nur dem nginx der Einrichtung (HL-504); HSTS setzt nur der nginx (HL-503).
- Die Kamera ist für die Anwendung gesperrt (`Permissions-Policy: camera=()`); sie wurde nur für den Barcode-Scan in VAMIREO.erp gebraucht.

### Entfernt

- VAMIREO.erp und VAMIREO.project mit ihren Rollen, Rechten, Tabellen und Handbuchkapiteln; sie bleiben im VAMIREO-Gesamtsystem.

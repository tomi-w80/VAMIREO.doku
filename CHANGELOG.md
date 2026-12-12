# Changelog

Alle nennenswerten Änderungen an VAMIREO.doku. Format nach
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[Semantic Versioning](https://semver.org/lang/de/). Die Versionsnummer steht nur in `VERSION`.

Pflege: Jede Version bekommt eine Überschrift `## [X.Y.Z] - JJJJ-MM-TT – Titel` und darunter
Abschnitte (`### Hinzugefügt`, `### Geändert`, `### Entfernt`, `### Behoben`, `### Sicherheit`)
mit Aufzählungspunkten. Die Software-Info der Anwendung und der E-Mail-Hinweis nach einem Update
lesen diese Datei; ein Aufzählungspunkt ist ein Absatz und steht in einer Zeile.

## [0.3.0] - 2026-12-12 – Zwei-Faktor-Anmeldung und Sys-Bereich nach VAMIREO.sys

### Hinzugefügt

- Zwei-Faktor-Anmeldung mit Authenticator-App (TOTP) und zehn Wiederherstellungscodes (HL-401, ADR 0017). Für Konten mit Administrationsrollen ist sie Pflicht und wird bei der ersten Anmeldung eingerichtet; für andere lokale Konten freiwillig unter „Mein Profil“.
- Systemadministration kann die Zwei-Faktor-Anmeldung eines anderen Kontos zurücksetzen; Notfallweg auf dem Server mit `scripts/reset-2fa`.
- Passwortregeln: mindestens 12 Zeichen, nicht der Benutzername, keines von 10.000 häufigen Passwörtern, nicht nur wenige wiederholte Zeichen (TA-P06).
- sys → System → **Einstellungen** mit den Links zu anderen VAMIREO-Anwendungen; die Links stehen unten im Menü, nur mit `https://`-Adresse, im neuen Tab und ohne Anmeldedaten (HL-405).
- sys → System → **Audit-Protokoll** mit Filtern nach Aktion, Person und Zeitraum; Änderungen an Einstellungen mit Vorher und Nachher.
- sys → **Info** mit Software-Info, Changelog und Handbuch, für alle sichtbar und auch über „Mein Profil“ erreichbar.

### Geändert

- Der Sys-Bereich ist nach VAMIREO.sys gegliedert: Benutzer und Rechte, Organisation, Anbindungen, System, Info (HL-404). Klienten & Gruppen, Kontakte und Kataloge stehen jetzt im Bereich doku.
- „Rollen und Rechte“ und „Organisation“ pflegt die Systemadministration statt der Organisationsadministration (Nr. 26).
- Administrationsrollen nur noch für lokale Konten und nicht zusammen mit fachlichen Rollen (HL-402). Bestehende Konten mit beidem sind unter Benutzer markiert; an AD-Konten sind Administrationsrollen unwirksam. Eigene Rollen lassen sich nicht erweitern.
- `create-admin` legt ein reines Administrationskonto an und zeigt ein Startpasswort einmal an.
- Das Menü hat für alle Reiter dieselbe Farbe von VAMIREO.doku; die Kontraste werden automatisch geprüft (HL-409).
- Handbuch: neue Teile C (fachliche Verwaltung) und D (sys) mit neuen Bildschirmfotos.

## [0.2.0] - 2026-12-12 – Übernahme aus VAMIREO, Sicherung und Betriebsskripte

### Hinzugefügt

- Übernahme der doku-Daten aus VAMIREO 0.37.5: `scripts/export-from-vamireo` erstellt auf dem Server von VAMIREO ohne Änderung an dessen Code eine verschlüsselte Übergabedatei, `scripts/import-from-vamireo` spielt sie im Ziel in einer Transaktion ein (HL-301–305). Benutzer behalten ihre Passwörter; ERP- und project-Rollen, -Rechte und -Protokolleinträge, Anmeldesitzungen und die E-Mail-Warteschlange werden nicht übernommen.
- Übernahmeprotokoll nur mit Zeilenzahlen und Prüfsummen; jede Abweichung bricht ab, ohne im Ziel etwas zu ändern. Die Übergabedatei wird danach gelöscht und das im Protokoll vermerkt (HL-306, HL-308).
- Betriebsskripte `install`, `update`, `backup`, `restore`, `uninstall` und `create-admin` unter `scripts/` (HL-507). `install` erzeugt die Geheimnisse und die Passphrase für Sicherungen, `update` sichert vor jedem Update.
- Verschlüsselte Sicherungen (GnuPG, AES-256) mit Datenbank und gesamter Dateiablage; die Wiederherstellung prüft Prüfsumme, Passphrase und Migrationsstand und misst die Dauer (ADR 0016).
- CI-Job `probelauf`: Übernahme aus einer Quelle mit Demodaten, Prüfung im Ziel, Sicherung, Neuinstallation und Wiederherstellung mit gemessener Dauer (HL-307, HL-507). Optionaler Job `probelauf-quelle` gegen die echte Quelle VAMIREO 0.37.5, wenn das Secret `VAMIREO_QUELLE_TOKEN` eingerichtet ist. ShellCheck für alle Skripte.
- `docs/INSTALLATION.md`: Abschnitt 9 „Datensicherung und Wiederherstellung“ und Abschnitt 16 mit der Checkliste für die Umstellung (HL-701).

### Geändert

- Installation, Update und das erste Administratorkonto laufen über die Skripte; die Befehle von Hand in `docs/INSTALLATION.md` und `docs/ADMINISTRATION.md` sind ersetzt.
- Handbuch Kapitel 5: Hinweise für Anwender zur Umstellung von VAMIREO.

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

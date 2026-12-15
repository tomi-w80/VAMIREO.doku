# Changelog

Alle nennenswerten Änderungen an VAMIREO.doku. Format nach
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach
[Semantic Versioning](https://semver.org/lang/de/). Die Versionsnummer steht nur in `VERSION`.

Pflege: Jede Version bekommt eine Überschrift `## [X.Y.Z] - JJJJ-MM-TT – Titel` und darunter
Abschnitte (`### Hinzugefügt`, `### Geändert`, `### Entfernt`, `### Behoben`, `### Sicherheit`)
mit Aufzählungspunkten. Die Software-Info der Anwendung und der E-Mail-Hinweis nach einem Update
lesen diese Datei; ein Aufzählungspunkt ist ein Absatz und steht in einer Zeile.

## [1.0.0] - 2026-12-15 – Echtbetrieb

### Geändert

- VAMIREO.doku ist für den Echtbetrieb freigegeben: Die Abnahme nach `docs/ABNAHME.md` ist abgeschlossen, die Checkliste vor echten Daten erledigt (Freigabe durch die Projektleitung am 15.12.2026, HL-701).
- Die API bearbeitet höchstens `LH_DB_POOL_SIZE` Anfragen gleichzeitig (Vorgabe 10); weitere warten der Reihe nach. Wer länger als `LH_REQUEST_QUEUE_TIMEOUT_S` Sekunden (Vorgabe 30) wartet, erhält „Der Server ist gerade ausgelastet. Bitte in einem Moment erneut versuchen.“

### Hinzugefügt

- Lasttest nach NFR-001: `tools/lasttest.py` meldet 50 Nutzer an und ruft die zentralen Ansichten so auf wie die Oberfläche; `python -m app.cli lastdaten` legt dafür synthetische Daten an (10.000 Klienten, 50 Konten, 100.000 Dokumentationen) und ist im Betrieb gesperrt. Ergebnis: Alle zentralen Ansichten laden in 95 % der Fälle in höchstens 0,4 s (Ziel 3 s), ohne Fehler.
- Administrationshandbuch Kapitel B16 „Last und Antwortzeiten“; neue Einstellungen `LH_DB_POOL_SIZE`, `LH_DB_MAX_OVERFLOW` und `LH_REQUEST_QUEUE_TIMEOUT_S` in Kapitel B13.

### Behoben

- Unter starker Last (im Lasttest ab etwa dreifacher Pilotlast) konnte sich die API festfahren: Anfragen warteten gegenseitig auf Threads und Datenbankverbindungen und endeten nach 30 Sekunden mit Fehler 500, bis die Last minutenlang nachließ. Die Begrenzung gleichzeitiger Anfragen verhindert das; bei sechsfacher Pilotlast gab es im Lasttest keine Fehler mehr.

## [0.5.5] - 2026-12-14 – Probeinstallation weiterverwenden: Fachdaten entfernen

### Hinzugefügt

- `scripts/fachdaten-entfernen` (Befehl `python -m app.cli fachdaten-entfernen`): entfernt alle Klientendaten – Klienten, Dokumentation mit Fassungen, Nachträgen und Unterschriften, Anhänge, Dokumente der Klientenakte, Kontakte, Notizen, Einwilligungen, Telefonnummern, Mitteilungen, CSV-Importe – samt Dateien sowie die Demokonten mit bekanntem Passwort. Einstellungen in sys, Organisation und Logo, Anbindungen (AD, Windows-Anmeldung, E-Mail), die eigenen Konten mit Rollen und Zwei-Faktor, Fachbereiche, Gruppen, Kataloge und das Audit-Protokoll bleiben. Das Skript zeigt vorher, was entfernt würde, verlangt die Eingabe „LÖSCHEN“ und legt eine Sicherung an. Audit `fachdaten.removed` nur mit Anzahlen (Nr. 77).
- Installationsanleitung Abschnitt 16.4 und Administrationshandbuch Kapitel B15: Inbetriebnahme mit der Probeinstallation statt Neuinstallation.

### Geändert

- Abnahmeprotokoll: Teil 3 erlaubt statt der leeren Neuinstallation das Entfernen der Fachdaten (Nr. 77).

## [0.5.4] - 2026-12-14 – Windows-Anmeldung: Sperre je Person, Ursachen, Selbsttest

### Geändert

- Fehlgeschlagene Windows-Anmeldungen sperren nur noch die betroffene Person: Steht der Absender des Tickets fest (z. B. nicht in der Zugangsgruppe), gilt die Grenze von 5 Fehlversuchen in 15 Minuten je Person. Fehlversuche ohne bekannten Absender zählen je Adresse bis 100 (`LH_KERBEROS_ADDRESS_MAX_FAILURES`). Bisher sperrten 5 Fehlversuche eines Benutzers am Terminalserver die Windows-Anmeldung für alle, weil sich dort alle eine Adresse teilen.

### Hinzugefügt

- Bei `invalid_ticket` steht im Audit-Protokoll zusätzlich ein Kürzel der Ursache (`cause`), z. B. `no_matching_key`, `wrong_kvno`, `wrong_enctype`, `wrong_key` oder `clock_skew` – ohne Ticket und ohne Fehlertext der Bibliothek.
- Selbsttest auf dem Server: `python -m app.cli kerberos-test` holt mit der Keytab ein Ticket vom Domänencontroller und prüft es wie ein Ticket aus dem Browser; Ausgabe nur Prinzipal, Schlüsselversion, Verschlüsselung und Fehlermeldungen.
- Installationsanleitung Abschnitt 15 überarbeitet: Platzhalter in spitzen Klammern mit Tabelle, woher die Werte kommen; Rolle Verzeichnisadministration als Voraussetzung; Keytab ist in Sys nur eine Anzeige; API und Worker nach jedem Keytab-Tausch mit `--force-recreate` neu erzeugen; Gruppenrichtlinien mit Pfaden; Fehlersuche mit Tabelle der Ursachen, Selbsttest und `kinit -k`.

## [0.5.3] - 2026-12-14 – Update legt Dateien lesbar an

### Behoben

- Nach `scripts/update` startete die API nicht mehr („docker-entrypoint.sh: Permission denied“): Die Betriebsskripte arbeiten mit `umask 077`, damit Sicherungen und Geheimnisse nur für root lesbar sind; damit legte auch `git checkout` die geänderten Programmdateien nur für root lesbar an, und der Benutzer in den Containern durfte sie nicht lesen. `scripts/update` holt den neuen Stand jetzt mit `umask 022`; Sicherungen und Geheimnisse bleiben geschützt.
- Die Images von API, Proxy und Spracherkennung setzen die Rechte ihrer Programmdateien selbst. Sie starten damit auch, wenn die Arbeitskopie auf dem Server nur für root lesbar ist – auch beim Update von 0.5.2 auf 0.5.3, das noch mit dem alten `scripts/update` läuft.

### Hinzugefügt

- CI: Die Images werden aus einer Arbeitskopie gebaut, die nur für den Eigentümer lesbar ist; `tools/image-rechte.sh` prüft danach, dass der Benutzer in jedem Container alle Programmdateien lesen darf. Der Probelauf macht zusätzlich ein echtes Update mit `scripts/update` und prüft die Rechte der geänderten Dateien.
- Installationsanleitung Abschnitt 8: Abhilfe, falls nach einem Update aus 0.5.2 oder älter die API mit „Permission denied“ nicht startet.

## [0.5.2] - 2026-12-14 – Erfahrungen aus der Probeinstallation

### Hinzugefügt

- Startprüfung (`python -m app.startpruefung`): Vor dem Start prüfen `scripts/install`, `scripts/update` und die API selbst die Werte aus `.env` und die Anmeldung an der Datenbank. Statt eines Tracebacks kommt je Fehler eine deutsche Meldung, z. B. „LH_MAIL: „enable“ ist nicht erlaubt. Erlaubt: disabled, smtp oder memory.“ Passwörter und Schlüssel erscheinen dabei nie (HL-507, SEC-003).
- Passt `POSTGRES_PASSWORD` nicht mehr zur vorhandenen Datenbank (z. B. nach einem neu erzeugten `.env`), bricht `scripts/install` mit einer Erklärung und dem Lösungsweg ab, bevor die übrigen Dienste starten.
- Installationsanleitung Abschnitt 6.1: nginx auf einem eigenen Server mit `DOKU_BIND`, `UPSTREAM_PROXIES` und einer Firewall-Regel, die nur den nginx an Port 8090 lässt.
- Installationsanleitung Abschnitt 12: Mailserver mit selbst signiertem Zertifikat.

### Geändert

- Änderungen an `.env` werden in der Anleitung einheitlich mit `scripts/install` übernommen (mit Startprüfung).
- Abschnitt 7 und 13.3 der Installationsanleitung: Fachbereiche liegen unter VAMIREO.doku → Kataloge; `certs/` ist der Ordner im Installationsverzeichnis, `LH_LDAP_CA_FILE` nennt den Pfad im Container.

### Behoben

- Die Hinweise „noch keine Fachbereiche“ (Gruppen & Zuordnungen) und „noch keine Vorlagen“ (Mitteilungen) verwiesen auf „VAMIREO.sys → Kataloge“; die Kataloge liegen seit 0.3.0 unter VAMIREO.doku.
- Die Meldung zur Zertifikatsdatei des Verzeichnisdienstes lautet jetzt „nicht gefunden oder nicht lesbar“ – meist liegt die Datei am falschen Ort.

## [0.5.1] - 2026-12-13 – Inbetriebnahme vorbereitet

### Hinzugefügt

- Ablauf der Inbetriebnahme mit leerer Datenbank in `docs/INSTALLATION.md` Abschnitt 16.1; die Übernahme der Testdaten aus VAMIREO bleibt als 16.2 möglich (Nr. 75, HL-701).
- `scripts/check-vamireo-sperre`: prüft nur lesend auf dem Server von VAMIREO, dass kein Konto mehr eine doku-Rolle hat; Anleitung zur Sperre in 16.3 (HL-702).
- Abnahmeprotokoll `docs/ABNAHME.md` mit der Checkliste Grundausstattung nach TA §15 und den manuellen Prüfungen auf dem Server.
- Der Probelauf der CI prüft zusätzlich die Sperre in der Quelle und das erste Konto in einer leeren Installation.

### Geändert

- Benutzerhandbuch Kapitel 5 und Administrationshandbuch B3: voraussichtlich Neustart ohne die Daten aus dem Pilot.
- Anforderung zur Herauslösung in Fassung 1.3: Varianten A (leere Datenbank) und B (Übernahme), Abnahme angepasst; Entscheidung Nr. 76: Zwei-Faktor bleibt nur für die Systemadministration Pflicht, für die Organisationsadministration freiwillig (AUTH-008).

## [0.5.0] - 2026-12-13 – Windows-Anmeldung über Kerberos

### Hinzugefügt

- Windows-Anmeldung über Kerberos für den Terminalserver und Rechner der Domäne: „Mit Windows-Anmeldung anmelden“ auf der Anmeldeseite, auf Wunsch automatisch beim Öffnen; nach bewusstem Abmelden kein sofortiger neuer Versuch (HL-403, ADR 0020).
- sys → Anbindungen → Verzeichnisdienst (LDAP): Abschnitt „Windows-Anmeldung“ mit Zustand, Hinweisen, Kerberos-Bereich und den Einträgen der Keytab (ohne Schlüssel); nur für die Verzeichnisadministration.
- Anleitung zur Einrichtung in `docs/INSTALLATION.md` Abschnitt 15 (DNS, SPN, Keytab nur mit AES, nginx, Browser-Freigabe, Fehlersuche) und Hinweise für Gruppenrichtlinien im Administrationshandbuch (HL-506, TA-SSO27).

### Geändert

- Das Audit-Protokoll vermerkt bei jeder Anmeldung die Art (Passwort oder Windows).
- Die Keytab wird als Docker-Secret nur lesbar eingebunden; ohne eingerichtete Windows-Anmeldung legen die Skripte eine leere Datei `secrets/kerberos.keytab` an.

### Sicherheit

- Angenommen werden nur Kerberos-Tickets mit AES aus dem eingestellten Bereich; NTLM, RC4 und DES werden abgelehnt, jedes Ticket gilt nur einmal (Schutz gegen Wiederholung), Fehlversuche zählen zur Begrenzung der Anmeldeversuche.
- Über Windows angemeldete Konten sind AD-Konten und erhalten wie bisher keine Sys-Rechte (HL-402).

## [0.4.0] - 2026-12-12 – Handbücher in der App, E-Mail nach VAMIREO.sys, App und Tests

### Hinzugefügt

- Zwei Handbücher in der Anwendung statt PDF: Benutzerhandbuch (auch ohne Anmeldung unter `/handbuch`) und Administrationshandbuch (nur für Administrationsrollen), mit Suche über beide Bücher, Inhaltsverzeichnis, verlinkbaren Abschnitten und Druckansicht für das ganze Buch oder ein Kapitel (HL-406, ADR 0019).
- „?“ oben auf jeder Seite führt direkt zum passenden Abschnitt im Handbuch.
- sys → Anbindungen → E-Mail-Versand: Mailserver in der Anwendung einstellen, Testmail an eine frei gewählte Adresse, Vorlagen mit Vorschau für alle Mailarten, Versandprotokoll mit Empfänger und Filtern (HL-407, ADR 0018).
- sys → System → Einstellungen: Hinweis auf neue Versionen per E-Mail ein- und ausschalten.
- Die App heißt jetzt „VAMIREO.doku“. Nach einem Update erscheint „Neue Version verfügbar“ mit „Neu laden“; ohne Verbindung und ohne gespeicherte Oberfläche erscheint die Seite „Keine Verbindung“ (HL-408).
- Browser-Tests mit Barrierefreiheitsprüfung (axe, WCAG 2.2 AA) hell und dunkel, auf Telefon und Tablet und für die Offline-Schnelldokumentation; Trivy prüft zusätzlich die gebauten Images (HL-412, HL-601, HL-603).
- Tests der WhatsApp-Anbindung gegen einen nachgebauten Dienst und Ablauf für die Erprobung mit dem Konto der Einrichtung im Administrationshandbuch (HL-413).

### Geändert

- Jeder Endpunkt ist auf Anmeldung und Rechte geprüft; Kontakte, Doku-Kategorien und die Kollegenliste verlangen jetzt eine doku-Rolle (HL-411).
- Willkommens- und Passwort-Mails nutzen die Vorlagen und die Einstellungen aus sys.
- Auf Telefonen passt der Seitenkopf auf 360 px Breite; „?“ und kleine Schaltflächen sind auf Touch-Geräten mindestens 44 px groß.

### Entfernt

- Das PDF-Handbuch (`/api/handbook.pdf`). Gedruckt wird über „Drucken / als PDF speichern“ im Handbuch.

### Behoben

- Ohne Verbindung startete die App in manchen Umgebungen nicht, obwohl die Programmdateien gespeichert waren.
- Die Benutzerliste ließ auf schmalen Bildschirmen die ganze Seite waagerecht scrollen.
- „Meine Klienten“ war auf Telefonen mit breiterer Systemschrift ein paar Pixel zu breit; die Gruppenauswahl wird jetzt schmaler.
- Codebeispiele im Handbuch waren nicht per Tastatur erreichbar.

### Sicherheit

- Das Passwort des Mailservers wird verschlüsselt gespeichert und nie angezeigt.
- Sicherheits-Header werden für die API nicht mehr doppelt gesendet; ein Test prüft die Proxy-Konfiguration (HL-410).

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

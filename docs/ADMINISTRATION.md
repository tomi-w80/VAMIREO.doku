# Administration und Betrieb

Stand: VAMIREO.doku 0.1.0 (in Arbeit). Grundlage ist `docs/operations.md` aus VAMIREO 0.37.5,
beschränkt auf doku und sys und angepasst an dieses Repository. Die Installation hinter dem nginx
der Einrichtung beschreibt [`INSTALLATION.md`](INSTALLATION.md).

Was die Administration in der Oberfläche tut (Benutzer, Active Directory, E-Mail-Versand,
Rollen & Rechte), steht im Handbuch Teil C (siehe [`BENUTZERHANDBUCH.md`](BENUTZERHANDBUCH.md)).
Nach HL-406 wird dieses Dokument mit Version 0.4.0 als zweites Handbuch in der Anwendung
angezeigt.

Alle Befehle werden im Wurzelverzeichnis des Repositorys auf dem Server ausgeführt.

## 1. Konfiguration

1. `cp .env.example .env`
2. In `.env` **alle** Platzhalter ersetzen. Sicheren Schlüssel erzeugen:
   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
3. `.env` niemals committen (steht in `.gitignore`). Passwörter für Mailserver, AD-Dienstkonto und
   WhatsApp stehen nur dort (TECH-003).

Die Umgebungsvariablen heißen wie in VAMIREO (`LH_*`, HL-107). Neu für den Betrieb hinter nginx
sind u. a. `DOKU_BIND`, `DOKU_PORT`, `UPSTREAM_PROXIES` und `DOKU_PROXY_IP` (siehe
`.env.example` und `INSTALLATION.md`).

## 2. Starten, Status, Logs

```bash
# Betrieb
docker compose --env-file .env up -d --build
docker compose --env-file .env ps
docker compose --env-file .env logs api        # bzw. worker, proxy, db, clamav, stt

# Entwicklung (Hot-Reload)
docker compose -f compose.yaml -f compose.dev.yaml --env-file .env up --build
```

Die API führt beim Start `alembic upgrade head` aus (Datenbankmigration). Der Worker startet erst,
wenn die API bereit ist.

Healthchecks:
- `GET /api/health` – Prozess läuft,
- `GET /api/health/ready` – Datenbank erreichbar.

## 3. Erstes Administratorkonto

```bash
scripts/create-admin vorname.nachname --name "Vorname Nachname"
```

Bei der Umstellung von VAMIREO entfällt dieser Schritt: Die Übernahme bringt alle Konten mit
(`docs/INSTALLATION.md`, Abschnitt 16). Das Konto erhält nur die Rolle Systemadministration; das
Skript zeigt ein Startpasswort einmal an. Bei der ersten Anmeldung werden ein eigenes Passwort und die
Zwei-Faktor-Anmeldung eingerichtet. Die Rolle Verzeichnis-Administration (AD) vergibt die erste
Person über die Server-Konsole (nur an lokale Konten ohne fachliche Rollen):

```bash
docker compose --env-file .env exec api python -m app.cli grant-directory-admin vorname.nachname
```

Demodaten (`python -m app.cli seed-demo`) sind im Betrieb gesperrt.

### Zwei-Faktor-Anmeldung (HL-401)

- Für Konten mit Administrationsrollen (Systemadministration, Verzeichnis-Administration) ist sie
  **Pflicht** und nicht abschaltbar. Ohne eingerichteten zweiten Faktor lässt der Server nur die
  Einrichtung zu. Für andere lokale Konten ist sie freiwillig (Mein Profil). AD-Konten nutzen den
  Schutz des Windows-Kontos.
- Verfahren: TOTP (RFC 6238) mit Authenticator-App, ±30 Sekunden Toleranz, jeder Code gilt nur
  einmal; zehn Wiederherstellungscodes zur einmaligen Verwendung. Der Schlüssel liegt mit AES-GCM
  verschlüsselt in der Datenbank, abgeleitet aus `LH_SECRET_KEY` (ADR 0017); die
  Wiederherstellungscodes nur als Hash.
- **Zurücksetzen** (verlorenes Smartphone): eine andere Person aus der Systemadministration unter
  sys → Benutzer → Konto bearbeiten. **Notfallweg**, wenn das nicht geht (z. B. einzige
  Administration):

  ```bash
  scripts/reset-2fa benutzername
  ```

  Laufende Anmeldungen werden beendet; der Vorgang steht im Audit-Protokoll.
- Wird `LH_SECRET_KEY` geändert, sind alle Schlüssel unlesbar. Die Anmeldung meldet das; dann je
  Konto `scripts/reset-2fa` und neu einrichten.

### Getrennte Konten (HL-402, TA-P01)

- Administrationsrollen nur an **lokalen** Konten. An einem AD-Konto sind sie unwirksam; der Server
  lehnt die Vergabe ab, ebenso die Umstellung eines Administrationskontos auf das AD.
- Administrations- und fachliche Rollen nicht auf einem Konto. Neue Mischungen lehnt der Server ab;
  bestehende (z. B. aus der Übernahme) sind unter sys → Benutzer mit einem Hinweis markiert und
  werden von der Systemadministration in zwei Konten getrennt.
- Niemand kann die eigenen Rollen erweitern (TA-A04).

## 4. Benutzer und Rollen

- Konten legt die Systemadministration unter sys an (lokale Konten mit E-Mail-Adresse). Die
  Zugangsdaten können per E-Mail verschickt werden; das Startpasswort muss bei der ersten Anmeldung
  geändert werden (Nr. 39).
- Konten, die nie produktiv genutzt wurden, lassen sich löschen; sonst sperren (Nr. 47).
- Rechte je Rolle pflegt die Systemadministration unter **sys → Benutzer und Rechte → Rollen und
  Rechte** (Nr. 26, geändert mit 0.3.0). Die Organisationsadministration pflegt Klienten, Gruppen,
  Kontakte und Kataloge im Bereich doku.
- Links zu anderen VAMIREO-Anwendungen: **sys → System → Einstellungen** (nur `https://`).
- Alle Änderungen im Sys-Bereich stehen im **Audit-Protokoll** (sys → System), nur mit Metadaten.
- Rollen, feste und konfigurierbare Rechte: [`ROLLEN_RECHTE.md`](ROLLEN_RECHTE.md).

## 5. Active Directory (optional, ADR 0011)

- Schalter `LH_LDAP=ad|disabled` (Standard: aus, nur lokale Konten). Einstellungen `LH_LDAP_*` in
  `.env`; Zertifikat des Domänencontrollers im Ordner `certs/` (im Container nur lesbar unter
  `/etc/vamireo/certs`). Einrichtung: `INSTALLATION.md`.
- Verbindung nur verschlüsselt (LDAPS oder StartTLS) mit Zertifikatsprüfung.
- Der Abgleich mit der AD-Gruppe läuft im API-Prozess alle `LH_LDAP_SYNC_HOURS` Stunden (Standard 6)
  und auf Knopfdruck. Konten, die nicht mehr in der Gruppe sind, werden nach `LH_LDAP_INACTIVE_DAYS`
  Tagen (Standard 30) gesperrt (Nr. 46).
- Einstellungen ansehen und Verbindung testen nur mit der Rolle Verzeichnis-Administration.

## 6. Proxy und Client-Adresse

- Der vorgeschaltete nginx der Einrichtung beendet TLS und leitet an `DOKU_BIND:DOKU_PORT`
  (Standard `127.0.0.1:8090`) weiter. Beispielkonfiguration: `INSTALLATION.md`.
- Der Proxy-Container übernimmt die Client-Adresse nur von den Adressen in `UPSTREAM_PROXIES`;
  einen vom Browser gesendeten `X-Forwarded-For` verwirft er (sonst ließe sich die Anmeldesperre
  umgehen).
- Die API glaubt weitergeleiteten Headern nur vom Proxy-Container (`DOKU_PROXY_IP`).
- Ändernde Anfragen mit fremdem `Origin` weist die API ab; maßgeblich ist `LH_PUBLIC_URL`.
- Der vorgeschaltete nginx darf `Permissions-Policy` nicht mit `microphone=()` überschreiben,
  sonst funktioniert das Diktat nicht. Die Kamera ist bewusst gesperrt (`camera=()`).

## 7. E-Mail (optional, ADR 0008, ADR 0018)

- **Mailserver in Sys** (TA-M01): sys → **E-Mail-Versand** → Mailserver. Gespeichert in
  `app_settings` (`mail_server`), das Passwort nur verschlüsselt mit `LH_SECRET_KEY`. Solange dort
  nichts gespeichert ist, gelten `LH_MAIL=smtp|disabled` (Standard: aus), `LH_SMTP_*` und
  `LH_MAIL_FROM` aus `.env`. Versand nur über den Mailserver der Einrichtung, STARTTLS oder SSL mit
  Zertifikatsprüfung, optional eigene Zertifizierungsstelle (PEM). Links in E-Mails nutzen
  `LH_PUBLIC_URL`.
- **Nach Wechsel von `LH_SECRET_KEY`** ist das gespeicherte Mailpasswort unlesbar; der Versand meldet
  `password_unreadable`, bis es in Sys neu eingegeben ist.
- **Vorlagen** (TA-M05): sys → E-Mail-Versand → Vorlagen. Angepasste Texte liegen in `app_settings`
  (`mail_template:<art>`); ohne Eintrag gilt der Standardtext aus dem Code.
- **Hinweis auf neue Versionen:** Beim Start einer neuen Version erhalten aktive Konten mit Rolle
  Leitung, Organisations- oder Systemadministration und hinterlegter Adresse einmalig eine E-Mail mit
  Version und Neuerungen aus `CHANGELOG.md`. Die API legt dafür Versandaufträge in der
  Warteschlange an; der Worker verschickt sie (Abschnitt 8). Abschaltbar unter sys → Einstellungen
  (TA-M07, `version_notice_enabled`).
- **Zugangsdaten und Begrüßung** (neues Konto, neues Passwort, Begrüßung für AD-Konten) gehen
  sofort direkt hinaus, nicht über die Warteschlange – das Passwort wird nie gespeichert
  (ADR 0015 c). Schlägt der Versand fehl, bleibt das Konto angelegt; die Oberfläche meldet den
  Grund.
- **Prüfen:** sys → **E-Mail-Versand** (nur Systemadministration): Testmail an eine frei
  eingegebene Adresse (TA-M02), Versandprotokoll mit Empfänger, Art, Zustand und Zeitpunkten,
  filterbar nach Zustand, Art und Datum (TA-M06). Inhalte werden nicht gespeichert.
- Fehlerkategorien in Logs und Oberfläche, ohne Adressen: `auth`, `tls_cert`, `tls`,
  `sender_refused`, `recipient_refused`, `not_supported`, `disconnected`, `timeout`, `refused`,
  `dns`, `unreachable`, `smtp_temp`, `smtp`.
- **Entwicklung:** Wer E-Mails abfangen möchte, nutzt Mailpit aus `compose.dev.yaml`: in `.env`
  `LH_MAIL=smtp`, `LH_SMTP_HOST=mailpit`, `LH_SMTP_PORT=1025`, `LH_SMTP_SECURITY=none`,
  `LH_SMTP_USER=` setzen und mit `--profile mailpit` starten (Ansicht: http://localhost:8025).
  Mailpit gehört nie in den Betrieb.
- **Tests gegen Mailpit** (TA-M09): `backend/tests/test_mailpit.py` läuft mit
  `LH_TEST_SMTP_HOST=127.0.0.1` gegen einen laufenden Mailpit; in der CI als Dienst im Job
  `backend`. Ergebnis im Testreport als **Simulation** gekennzeichnet.

## 8. Worker-Dienst und E-Mail-Warteschlange (HL-103)

Der Dienst **`worker`** (`python -m app.worker`, gleiches Image wie die API) verschickt die
Aufträge aus der Tabelle `mail_jobs`. Ist der E-Mail-Versand aus (in Sys bzw. `LH_MAIL`), sendet er nichts. Ohne laufenden Worker
arbeitet VAMIREO.doku normal; die E-Mails warten dann.

- **Takt:** `LH_WORKER_INTERVAL_S` (Standard 60 s). Ohne `LH_PUBLIC_URL` warnt der Worker beim Start.
- **Zustand:** sys → E-Mail-Versand → Versandprotokoll zeigt den letzten Lauf des Workers sowie
  Empfänger, Art, Zustand, Versuche, Zeitpunkte und Fehlerkategorie jedes Auftrags – ohne Inhalte.
- **Wiederholung:** vorübergehende Fehler (`timeout`, `refused`, `unreachable`, `dns`,
  `disconnected`, `smtp_temp` = SMTP 4xx) bis zu 5 Versuche nach 1, 5, 15 und 60 Minuten;
  dauerhafte Fehler (z. B. `auth`, `tls`, `recipient_refused`, `smtp`) sofort „fehlgeschlagen“.
- **Zur Prüfung:** Bricht der Worker während des Sendens ab (Neustart, Absturz), ist unklar, ob die
  E-Mail ankam. Der Auftrag wird nicht von selbst wiederholt; die Systemadministration wählt
  **Erneut senden** oder **Verwerfen** (Audit-Eintrag).
- **Logs:** nur Auftrags-ID, Art, Status und Fehlerkategorie:
  `docker compose --env-file .env logs worker`
- **Healthcheck:** Der Container gilt als ungesund, wenn der letzte Lauf über 5 Minuten zurückliegt.
- Mehrere Worker sind unschädlich (Übernahme mit `FOR UPDATE SKIP LOCKED`).

## 9. Installierbare App (PWA) und Offline-Schnelldokumentation

- Die App lässt sich über den Browser installieren; Voraussetzung ist HTTPS.
- Der Service Worker (`/sw.js`) speichert **nur** statische Programmdateien; Anfragen an `/api/`
  werden nie zwischengespeichert.
- Ohne Verbindung steht nur die Schnelldokumentation bereit (ADR 0007): Notizen liegen verschlüsselt
  in der Browser-Datenbank des Geräts und werden automatisch übertragen. Das Gerät muss
  VAMIREO.doku vorher mindestens einmal mit Verbindung geöffnet haben; Geräte brauchen eine
  Gerätesperre.
- Die App ist an die Adresse gebunden. Nach einem Wechsel der Domain müssen die Anwender sie neu
  installieren; noch nicht übertragene Offline-Notizen vorher übertragen.

## 10. Spracherfassung (Whisper, ADR 0005)

- Container `stt`; die API ruft ihn intern unter `http://stt:9000` auf. Schalter
  `LH_SPEECH=whisper|disabled`.
- Modell über `STT_MODEL=small|medium` in `.env`; nach einer Änderung neu bauen
  (`docker compose --env-file .env up -d --build stt`). Beim Bauen wird das Modell von
  `huggingface.co` geladen – nur dann ist Internetzugang nötig.
- Bedarf: `small` ca. 1 GB RAM, `medium` ca. 2 GB; `STT_THREADS` begrenzt die Kerne. Der Host der
  Einrichtung hat dafür ausreichend Kapazität (Nr. 71 e).
- Der Dienst speichert nichts und protokolliert nur Dauer und Rechenzeit.
- Wer diktieren darf, steht unter Rollen & Rechte („Spracherfassung (Diktat) in Textfeldern nutzen“).

## 11. Mitteilungen per WhatsApp (optional, ADR 0006)

- Schalter `LH_WHATSAPP=cloud|disabled` (Standard: aus – dann keine Verbindung zu Meta).
- Ausgehend: `graph.facebook.com` (HTTPS) über das Netz `egress`. Eingehend:
  `GET/POST /api/webhooks/whatsapp` für den Zustellstatus – nur mit gültiger Signatur von Meta
  wirksam.
- Vorlagen müssen bei Meta freigegeben sein und in VAMIREO.doku unter Nachrichtenvorlagen mit
  gleichem Namen und Text hinterlegt werden.
- Fehlercodes am Empfänger stammen von Meta (z. B. 131026 = Nummer nicht über WhatsApp erreichbar,
  132001 = Vorlage unbekannt oder nicht freigegeben, 190 = Token ungültig).
- `LH_WHATSAPP_API_URL` enthält die Version der Schnittstelle; bei Umstellungen von Meta anpassen.
- **Wichtig:** Die Anbindung war in VAMIREO weder konfiguriert noch mit dem echten Dienst erprobt
  (Nr. 71 d). Vor dem ersten Einschalten ist eine Erprobung mit dem Konto der Einrichtung
  vorgesehen (HL-413). Ihr Ablauf wird mit Version 0.4.0 hier ergänzt; bis dahin bleibt der
  Schalter aus.

## 12. Virenscanner (ClamAV)

- Container `clamav`. Erster Start: Signaturdownload, mehrere Minuten; bis dahin lehnt die API
  Uploads mit „Virenprüfung nicht erreichbar“ ab.
- Signatur-Updates lädt der Container direkt aus dem Internet (`database.clamav.net`, HTTPS) über
  das Netz `updates` (Nr. 21). Die Firewall des Servers muss das für diesen Container erlauben.
- Speicherbedarf ca. 1–1,5 GB RAM.

## 13. Weitere Einstellungen (optional)

| Variable | Standard | Bedeutung |
|---|---|---|
| `LH_IMPORT_MAX_BYTES` | 5242880 | Maximale CSV-Dateigröße (Byte) |
| `LH_IMPORT_MAX_ROWS` | 20000 | Maximale Datenzeilen je Import |
| `LH_IMPORT_STAGING_HOURS` | 24 | Frist, nach der nicht ausgeführte Vorschauen geleert werden |
| `LH_PHOTO_MAX_BYTES` | 10485760 | Maximale Fotogröße beim Hochladen |
| `LH_PHOTO_SIZE_PX` | 512 | Kantenlänge des gespeicherten Fotos |
| `LH_ATTACHMENT_MAX_BYTES` | 26214400 | Maximale Größe eines Anhangs |

Diese Variablen stehen nicht in `compose.yaml`; wer sie ändern will, muss sie dort im Abschnitt
`environment` der API ergänzen.

## 14. Datensicherung

Sicherung und Wiederherstellung laufen über die Skripte `scripts/backup` und `scripts/restore`
(HL-507). Die Schritte stehen in `docs/INSTALLATION.md`, Abschnitt 9; das Verfahren begründet ADR 0016.

- Eine Sicherung enthält **Datenbank und Dateiablage** (Profilfotos, Unterschriftsbilder, Anhänge,
  Dokumente der Klientenakte, Organisationslogo). Ein VM-Snapshot allein reicht nicht.
- Sie ist mit GnuPG (AES-256) verschlüsselt. Die Passphrase steht in `secrets/backup-passphrase`
  und gehört **getrennt** von den Sicherungen in den Passwort-Tresor; ohne sie ist keine
  Wiederherstellung möglich. Auch `.env` getrennt aufbewahren.
- Vor jedem Update sichert `scripts/update` automatisch. Ein Rollback braucht den alten
  Versionsstand **und** die Sicherung von vor dem Update, weil die Datenbank beim Start bereits
  migriert wird.
- Sicherungen auf ein System außerhalb der VM kopieren und die Wiederherstellung regelmäßig auf
  einer Test-VM üben; die CI prüft sie bei jeder Änderung mit Demodaten.

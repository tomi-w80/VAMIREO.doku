# VAMIREO.doku – Administrationshandbuch

Stand: Version 1.0.0 · 15.12.2026

Dieses Handbuch richtet sich an die Systemadministration und den Betrieb. **Teil A** beschreibt die
Verwaltung in der Anwendung (Bereich sys), **Teil B** den Betrieb auf dem Server. Die Installation
hinter dem nginx der Einrichtung beschreibt `docs/INSTALLATION.md` im Repository. Die Arbeit mit
VAMIREO.doku beschreibt das **Benutzerhandbuch**. In der Anwendung ist dieses Handbuch nur für Konten
mit Sys-Rechten sichtbar.

# Teil A – Verwaltung in der Anwendung (sys)

Der Bereich **sys** ist in allen VAMIREO-Anwendungen gleich gegliedert: Benutzer und Rechte,
Organisation, Anbindungen, System und Info. Bis auf **Info** ist er der Systemadministration
vorbehalten. Konten mit Administrationsrechten sind immer **lokale Konten** (nicht über das Active
Directory) mit **Zwei-Faktor-Anmeldung**, und sie haben keine fachlichen Rollen: Wer administriert und
auch fachlich arbeitet, hat zwei Konten.

## A1. Benutzer und Rechte

### Benutzer

- **Lokales Konto anlegen** mit E-Mail-Adresse; die Zugangsdaten können per E-Mail verschickt werden.
- **Bearbeiten:** Stammdaten, Rollen, Passwort neu setzen (optional per E-Mail), **Begrüßung noch
  einmal senden** (Adresse, Anmeldename, Rollen, Gruppen – ohne Passwort), Konto sperren.
- **Rollen:** getrennt nach fachlichen Rollen und **Administration**. Administrationsrollen lassen sich
  nur lokalen Konten geben und nicht zusammen mit fachlichen Rollen; VAMIREO.doku lehnt das ab. Die
  eigenen Rollen können Sie nicht erweitern. Konten, die beides haben (z. B. aus der Zeit vor Version
  0.3.0), sind in der Liste mit einem Hinweis markiert – trennen Sie sie in zwei Konten. Eine
  Administrationsrolle an einem Windows-Konto ist unwirksam und sollte entzogen werden.
- **Zwei-Faktor-Anmeldung:** In der Liste steht unter „Anmeldung“, wer sie eingerichtet hat. Beim
  Bearbeiten setzt **Zwei-Faktor zurücksetzen** sie zurück, z. B. bei verlorenem Smartphone; laufende
  Anmeldungen werden beendet. Das eigene Konto setzt eine andere Person zurück.
- **Zuordnungen kopieren:** mehrere Konten markieren und wie ein bestehendes Konto einrichten (Rollen
  und Doku-Gruppen) – mit Vorschau. Administrationsrollen und direkte Klientenzuordnungen werden
  nicht kopiert.
- **Konto löschen:** nur für Konten, die nie produktiv genutzt wurden; sonst nennt VAMIREO.doku die Gründe
  und das Konto wird gesperrt statt gelöscht.
- **Auf AD umstellen** bzw. **AD-Zuordnung lösen** bei Konten, die mit dem Active Directory verbunden
  werden. Konten mit Administrationsrollen bleiben lokal.
- Der **Hinweis auf neue Versionen per E-Mail** geht an Leitung, Organisations- und
  Systemadministration mit hinterlegter Adresse. Ein- und ausschalten lässt er sich unter
  sys → Einstellungen (Kapitel A5).

![Die Benutzerliste (Demodaten)](bilder/benutzer.jpg)

**Erstes Konto der Systemadministration:** legt der Betrieb auf dem Server an (Betriebshandbuch).
Bei der ersten Anmeldung vergeben Sie ein eigenes Passwort und richten die Zwei-Faktor-Anmeldung ein.

### Rollen und Rechte

Je Rolle legen Sie mit Häkchen fest, was erlaubt ist. Änderungen wirken sofort und werden im
Audit-Protokoll festgehalten. Diese Seite pflegt die Systemadministration.

## A2. Organisation

Name und Logo der Einrichtung (erscheinen auf allen PDF-Berichten) sowie **Impressum** und
**Datenschutzerklärung**. Beide Texte sind ohne Anmeldung unter `/impressum` und `/datenschutz`
erreichbar. Die Seite pflegt die Systemadministration; für den Inhalt von Impressum und
Datenschutzerklärung bleibt die Einrichtung verantwortlich.

## A3. Verzeichnisdienst (LDAP)

sys → Anbindungen → **Verzeichnisdienst (LDAP)**:

- **Mitglieder der VAMIREO-Gruppe übernehmen** – mit Rollen oder „wie Benutzer X“; standardmäßig
  erhalten sie eine Begrüßung per E-Mail. Administrationsrollen sind dabei nicht wählbar.
- **Nicht mehr in der VAMIREO-Gruppe** – wer aus der Gruppe entfernt wurde, kann sich sofort nicht
  mehr anmelden und wird nach 30 Tagen auch in VAMIREO.doku gesperrt. **Jetzt abgleichen** startet den
  Abgleich von Hand.
- Einstellungen und **Verbindung testen** sieht nur die Verzeichnisadministration.

### Windows-Anmeldung

Auf dem Terminalserver und auf Rechnern der Domäne meldet VAMIREO.doku die Person mit ihrer
Windows-Anmeldung an (Kerberos, ohne Passworteingabe). Den Bereich **Windows-Anmeldung** auf derselben
Seite sieht und ändert nur die **Verzeichnisadministration**:

- **Zustand:** ausgeschaltet, eingeschaltet und nutzbar, oder eingeschaltet, aber nicht nutzbar.
  Darüber stehen **Hinweise zur Einrichtung**, wenn etwas fehlt: Active Directory nicht eingeschaltet,
  kein Kerberos-Bereich, keine Keytab, kein Dienstprinzipal `HTTP/…`, nur RC4- oder DES-Schlüssel,
  Bereich der Keytab passt nicht.
- **Windows-Anmeldung einschalten**, **Kerberos-Bereich (Realm)** (z. B. `FIRMA.LOCAL`, wird in
  Großbuchstaben gespeichert) und **Beim Öffnen der Anmeldeseite automatisch anmelden**. Speichern
  wird im Audit-Protokoll festgehalten. Hat inzwischen jemand anderes gespeichert, erscheint ein
  Hinweis; dann die Seite neu laden.
- **Keytab** (unter der Schaltfläche „Speichern“): Prinzipal, Schlüsselversion und
  Verschlüsselungsart jedes Eintrags. Das ist nur eine Anzeige – die Keytab legt der Betrieb auf dem
  Server ab, hochgeladen wird sie hier nicht. Die Schlüssel selbst zeigt VAMIREO.doku nie an.
  Einträge mit RC4 oder DES sind als „unsicher, wird nicht verwendet“ markiert.

Schlägt eine Windows-Anmeldung fehl, steht im Audit-Protokoll `auth.login_failed` mit dem Grund und
bei `invalid_ticket` mit einem Kürzel der Ursache, z. B. `no_matching_key` (Keytab passt nicht zum
Dienstkonto) oder `clock_skew` (Uhrzeit). Die Tabelle der Ursachen steht in Abschnitt 15.8 der
Installationsanleitung. Nach 5 Fehlversuchen in 15 Minuten ist die Windows-Anmeldung nur für die
betroffene Person gesperrt, nicht für alle am Terminalserver.

Erst wenn der Zustand „eingeschaltet und nutzbar“ lautet, erscheint auf der Anmeldeseite die
Schaltfläche **Mit Windows-Anmeldung anmelden**. Konten aus der Windows-Anmeldung sind AD-Konten:
gleiche Zugangsgruppe, beim ersten Mal ein Konto ohne Rollen, keine Sys-Rechte. Die Keytab legt der
Betrieb auf dem Server ab (Teil B, Kapitel B5).

![Sys → Verzeichnisdienst: Bereich Windows-Anmeldung mit Zustand, Kerberos-Bereich und Keytab ohne Schlüssel (Demodaten)](bilder/windows-anmeldung.jpg)

## A4. E-Mail-Versand

Nur für die Systemadministration (sys → Anbindungen → **E-Mail-Versand**).

VAMIREO.doku verschickt E-Mails über den Mailserver der Einrichtung: Zugangsdaten für neue Konten,
neue Passwörter, Begrüßungen und den Hinweis auf neue Versionen. Ist der Versand ausgeschaltet,
entstehen keine E-Mails.

**Mailserver:** Tragen Sie Name, Verschlüsselung, Port, Benutzername und Passwort des Postfachs sowie
die Absenderadresse ein, kreuzen Sie **E-Mail-Versand eingeschaltet** an und speichern Sie. Das
Passwort wird verschlüsselt gespeichert und nicht wieder angezeigt; lassen Sie das Feld leer, bleibt
das bisherige erhalten. Solange hier nichts gespeichert ist, gelten die Werte aus der Installation;
der Hinweis über dem Formular sagt, welche gerade gelten. Zertifikatsname, eigene
Zertifizierungsstelle und Zeitlimit stehen unter **Weitere Einstellungen** (Betriebshandbuch).

![Die Einstellungen des Mailservers; hier gelten noch die Werte aus der Installation (Demodaten)](bilder/mailserver.jpg)

**Testmail:** Geben Sie eine Adresse ein (leer = Ihre eigene) und wählen Sie **Testmail senden**.
Schlägt der Versand fehl, nennt VAMIREO.doku die Ursache, z. B. Anmeldung, Zertifikat oder
Absenderadresse.

**Vorlagen:** Wählen Sie eine Vorlage, ändern Sie Betreff und Text und speichern Sie. Platzhalter in
doppelten geschweiften Klammern, z. B. `{{name}}`, ersetzt VAMIREO.doku beim Versand; die Liste unter
dem Text nennt alle Platzhalter der Vorlage. Mit „Pflicht“ markierte Platzhalter müssen enthalten
sein – in den Zugangsdaten etwa Benutzername und Passwort. **Vorschau** zeigt die E-Mail mit
Beispielwerten, ohne etwas zu senden. **Standardtext verwenden** stellt den mitgelieferten Text
wieder her.

**Versandprotokoll:** Hinweise auf eine neue Version stellt VAMIREO.doku in eine **Warteschlange**;
der Dienst „worker“ verschickt sie und versucht es bei vorübergehenden Störungen (z. B. Mailserver
nicht erreichbar) bis zu fünfmal mit wachsendem Abstand erneut. Das Protokoll zeigt, wann der
Worker-Dienst zuletzt gelaufen ist, und listet die Aufträge mit Empfänger, Art, Zustand, Versuchen
und Zeitpunkten – ohne Inhalte. Filtern Sie nach **Zustand**, **Art** und Zeitraum (**Von**, **Bis**).

![Das Versandprotokoll mit Aufträgen in verschiedenen Zuständen (Demodaten)](bilder/mailversand.jpg)

- **wartet** und **wird gesendet:** Der Auftrag ist noch in Arbeit.
- **gesendet**, **unterdrückt** (z. B. Konto inzwischen gesperrt oder ohne passende Rolle) und
  **übersprungen** (keine E-Mail-Adresse hinterlegt) sind erledigt.
- **fehlgeschlagen:** Der Mailserver hat abgelehnt oder alle Versuche sind gescheitert. Der Grund steht
  in verständlicher Form dabei.
- **zur Prüfung:** Der Versand wurde begonnen, aber nicht abgeschlossen (z. B. Neustart während des
  Sendens). Ob die E-Mail angekommen ist, ist unklar.
- **verworfen:** Sie haben den Auftrag verworfen.

Bei „fehlgeschlagen“ und „zur Prüfung“ entscheiden Sie: **Erneut senden** oder **Verwerfen**. Vor dem
erneuten Senden prüft VAMIREO.doku noch einmal, ob die Nachricht noch passt.

Willkommens-E-Mails mit Startpasswort laufen nicht über die Warteschlange: Das Passwort wird nie
gespeichert, die E-Mail geht sofort hinaus. Sie stehen deshalb nicht im Versandprotokoll, sondern im
Protokoll.

## A5. Einstellungen

sys → System → **Einstellungen**, Abschnitt **VAMIREO-Anwendungen:** Links zu den anderen
VAMIREO-Anwendungen der Einrichtung, z. B. VAMIREO.erp. Jede Zeile hat einen Namen und eine Adresse;
mit den Pfeilen legen Sie die Reihenfolge fest, **Anwendung hinzufügen** ergänzt eine weitere.

- Ein Link erscheint unten im Menü erst, wenn eine Adresse eingetragen ist.
- Erlaubt sind nur Adressen mit `https://`. Anmeldedaten werden nicht übergeben – in der anderen
  Anwendung meldet man sich mit deren Konto an.
- Nach dem **Speichern** erscheinen die Links nach dem nächsten Neuladen der Seite. Jede Änderung
  steht mit dem vorherigen und dem neuen Stand im Audit-Protokoll.

![Die Einstellungen mit den Links zu anderen VAMIREO-Anwendungen (Demodaten)](bilder/einstellungen.jpg)

Abschnitt **Hinweis auf neue Versionen:** Ist das Häkchen gesetzt, erhalten nach einem Update alle
aktiven Konten mit der Rolle Leitung, Organisations- oder Systemadministration und hinterlegter
E-Mail-Adresse einmalig eine E-Mail mit Version und Neuerungen. Darunter steht, wie viele Empfänger
eine Adresse haben, wie viele nicht und welche Version zuletzt gemeldet wurde. Ohne eingeschalteten
E-Mail-Versand (Kapitel A4) geht nichts hinaus.

## A6. Audit-Protokoll

sys → System → **Audit-Protokoll:** Wer hat wann was getan – Anmeldungen (auch fehlgeschlagene),
Zwei-Faktor-Bestätigungen, Änderungen an Benutzern, Rollen, Rechten und Einstellungen sowie fachliche
Aktionen wie das Abschließen einer Dokumentation. Neueste Einträge stehen oben.

- **Aktion** filtert nach einer Aktion oder einem ganzen Bereich (z. B. alle aus „Anmeldung“),
  **von** und **bis** nach dem Zeitraum.
- Ein Klick auf den **Namen** zeigt nur die Einträge dieser Person; **Filter aufheben** zeigt wieder alle.
- Das Protokoll enthält nur Kennungen und Metadaten – keine Dokumentationstexte, Namen von Klienten
  oder Passwörter. Lange Angaben wie „vorher/nachher“ klappen Sie mit einem Klick auf.
- Einträge lassen sich nicht ändern oder löschen.

![Das Audit-Protokoll mit Filtern (Demodaten)](bilder/audit-protokoll.jpg)

## A7. Info

sys → **Info** sehen alle Angemeldeten, auch ohne Administrationsrechte. Dasselbe erreichen Sie über
Mein Profil → **Info und Handbuch**.

- **Software-Info:** Version von Oberfläche und Server, Helpdesk, Lizenz.
- **Changelog:** was sich mit jeder Version geändert hat.
- **Benutzerhandbuch** und **Administrationshandbuch:** in der Anwendung, durchsuchbar und druckbar
  (Benutzerhandbuch, Kapitel 15). Das Administrationshandbuch sehen nur Konten mit Sys-Rechten.

# Teil B – Betrieb

Alle Befehle werden im Wurzelverzeichnis des Repositorys auf dem Server ausgeführt.

## B1. Konfiguration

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

## B2. Starten, Status, Logs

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

## B3. Erstes Administratorkonto

```bash
scripts/create-admin vorname.nachname --name "Vorname Nachname"
```

Bei der Inbetriebnahme mit leerer Datenbank ist das das erste Konto (`docs/INSTALLATION.md`,
Abschnitt 16.1). Nur bei einer Übernahme aus VAMIREO entfällt der Schritt, weil sie alle Konten
mitbringt (Abschnitt 16.2). Das Konto erhält nur die Rolle Systemadministration; das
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

## B4. Benutzer und Rollen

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

## B5. Active Directory (optional, ADR 0011)

- Schalter `LH_LDAP=ad|disabled` (Standard: aus, nur lokale Konten). Einstellungen `LH_LDAP_*` in
  `.env`; Zertifikat des Domänencontrollers im Ordner `certs/` (im Container nur lesbar unter
  `/etc/vamireo/certs`). Einrichtung: `INSTALLATION.md`.
- Verbindung nur verschlüsselt (LDAPS oder StartTLS) mit Zertifikatsprüfung.
- Der Abgleich mit der AD-Gruppe läuft im API-Prozess alle `LH_LDAP_SYNC_HOURS` Stunden (Standard 6)
  und auf Knopfdruck. Konten, die nicht mehr in der Gruppe sind, werden nach `LH_LDAP_INACTIVE_DAYS`
  Tagen (Standard 30) gesperrt (Nr. 46).
- Einstellungen ansehen und Verbindung testen nur mit der Rolle Verzeichnis-Administration.

### Windows-Anmeldung über Kerberos (HL-403, ADR 0020)

- Für Terminalserver und Domänen-PCs: Der Browser sendet ein Kerberos-Ticket (SPNEGO, Kopf
  `Authorization: Negotiate`), die API prüft es mit der **Keytab** des Dienstkontos. Nur Kerberos mit
  AES; NTLM wird abgewiesen. Voraussetzung ist die AD-Anbindung oben.
- **Keytab:** `secrets/kerberos.keytab` auf dem Server, im Container als Docker-Secret unter
  `/run/secrets/kerberos.keytab`. `scripts/install` und `scripts/update` legen eine leere Datei an;
  leer heißt „nicht eingerichtet“. Nie ins Git, nie in die Datenbank; in der Anwendung wird sie nur
  angezeigt (Prinzipal, Schlüsselversion, Verschlüsselung), nicht hochgeladen. Nach **jedem**
  Austausch und nach jeder Änderung an `LH_KERBEROS_SERVICE_PRINCIPAL`:
  `docker compose --env-file .env up -d --force-recreate api worker` – ein einfacher Neustart
  behält die alte Keytab.
- `LH_KERBEROS_SERVICE_PRINCIPAL` in `.env`, z. B. `HTTP/doku.example.org@FIRMA.LOCAL`; leer = jeder
  `HTTP/`-Eintrag der Keytab.
- Ein/aus, Kerberos-Bereich und automatische Anmeldung stellt die Verzeichnisadministration in
  Sys ein (Kapitel A3). Ohne Einrichtung antwortet `/api/auth/kerberos` mit 404.
- Jedes Ticket gilt nur einmal (Wiederholungssperre in der Datenbank, zusätzlich in der
  Kerberos-Bibliothek). Im Audit-Protokoll stehen `auth.login` mit der Anmeldeart `kerberos` und
  Fehlversuche mit Grund (`reason`), bei `invalid_ticket` zusätzlich mit einem Kürzel der Ursache
  (`cause`, z. B. `no_matching_key`, `wrong_enctype`, `clock_skew`) – nie mit Ticket oder Fehlertext.
- **Anmeldebremse je Person (0.5.4):** Fehlversuche mit bekannter Person (z. B. nicht in der
  Gruppe) sperren nach `LH_LOGIN_MAX_FAILURES` (5) in `LH_LOGIN_WINDOW_MINUTES` (15) nur diese
  Person. Fehlversuche ohne bekannte Person zählen je Adresse bis `LH_KERBEROS_ADDRESS_MAX_FAILURES`
  (100) – am Terminalserver teilen sich alle Personen eine Adresse. Die Sperren liegen nur im
  Arbeitsspeicher; `docker compose --env-file .env restart api` hebt sie auf. Im Audit-Protokoll
  steht `auth.login_blocked` mit `scope: user` bzw. `scope: address`.
- **Selbsttest auf dem Server:**
  `docker compose --env-file .env exec api python -m app.cli kerberos-test [--kdc <Domänencontroller>]`
  holt mit der Keytab ein Ticket vom AD und prüft es wie ein Ticket aus dem Browser. Ausgabe nur
  Prinzipal, Schlüsselversion, Verschlüsselung und Fehlermeldungen; Rückgabe 0 = in Ordnung.
- Einrichtung im AD (SPN, Keytab mit `ktpass … /crypto AES256-SHA1`), DNS als A-Record,
  Gruppenrichtlinien für die Browser und Fehlersuche mit Tabelle der Ursachen: `INSTALLATION.md`,
  Abschnitte 15.1 bis 15.8.

**Browser-Einstellungen per Gruppenrichtlinie (TA-SSO27).** Browser senden das Ticket nur an
freigegebene Adressen. Die IT verteilt für Terminalserver und Domänen-PCs:

| Browser | Einstellung | Wert |
|---|---|---|
| Microsoft Edge | Richtlinie `AuthServerAllowlist` (Administrative Vorlagen → Microsoft Edge → HTTP-Authentifizierung) | Adresse ohne `https://`, z. B. `doku.example.org` |
| Google Chrome | Richtlinie `AuthServerAllowlist` (Administrative Vorlagen → Google Chrome → HTTP-Authentifizierung) | wie bei Edge |
| Edge, Chrome, Windows | Zonenzuweisung: Adresse in die Zone **Lokales Intranet** (Richtlinie „Liste der Site-zu-Zonen-Zuweisungen“, Wert `1`) | `https://doku.example.org` |
| Mozilla Firefox | Richtlinie `Authentication` → `SPNEGO` bzw. Einstellung `network.negotiate-auth.trusted-uris` | `https://doku.example.org` |

NTLM nicht freigeben (`AuthNegotiateDelegateAllowlist` ist nicht nötig, Weiterleitung von
Anmeldedaten wird nicht gebraucht).

## B6. Proxy und Client-Adresse

- Der vorgeschaltete nginx der Einrichtung beendet TLS und leitet an `DOKU_BIND:DOKU_PORT`
  (Standard `127.0.0.1:8090`) weiter. Beispielkonfiguration: `INSTALLATION.md`.
- Der Proxy-Container übernimmt die Client-Adresse nur von den Adressen in `UPSTREAM_PROXIES`;
  einen vom Browser gesendeten `X-Forwarded-For` verwirft er (sonst ließe sich die Anmeldesperre
  umgehen).
- Die API glaubt weitergeleiteten Headern nur vom Proxy-Container (`DOKU_PROXY_IP`).
- Ändernde Anfragen mit fremdem `Origin` weist die API ab; maßgeblich ist `LH_PUBLIC_URL`.
- Der vorgeschaltete nginx darf `Permissions-Policy` nicht mit `microphone=()` überschreiben,
  sonst funktioniert das Diktat nicht. Die Kamera ist bewusst gesperrt (`camera=()`).

## B7. E-Mail (optional, ADR 0008, ADR 0018)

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
  Warteschlange an; der Worker verschickt sie (Kapitel B8). Abschaltbar unter sys → Einstellungen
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

## B8. Worker-Dienst und E-Mail-Warteschlange (HL-103)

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

## B9. Installierbare App (PWA) und Offline-Schnelldokumentation

- Die App lässt sich über den Browser installieren; Voraussetzung ist HTTPS.
- Name der App: „VAMIREO.doku“, Farbe der Titelleiste: die Navigationsfarbe (HL-408).
- Der Service Worker (`/sw.js`) speichert **nur** statische Programmdateien; Anfragen an `/api/`
  werden nie zwischengespeichert. Ohne Verbindung und ohne gespeicherte Oberfläche zeigt er die
  Seite „Keine Verbindung“ (`/offline.html`).
- **Updates:** Der Service Worker wird mit der Versionsnummer angemeldet und hat je Version einen
  eigenen Zwischenspeicher. Nach einem Update sehen angemeldete Personen „Neue Version verfügbar“
  und laden selbst neu; die App prüft beim Zurückkehren in den Vordergrund und alle 30 Minuten.
  `sw.js`, `manifest.webmanifest` und die Startseite liefert der Proxy mit `Cache-Control: no-cache`
  aus – ein vorgeschalteter nginx darf sie nicht länger zwischenspeichern.
- Ohne Verbindung steht nur die Schnelldokumentation bereit (ADR 0007): Notizen liegen verschlüsselt
  in der Browser-Datenbank des Geräts und werden automatisch übertragen. Das Gerät muss
  VAMIREO.doku vorher mindestens einmal mit Verbindung geöffnet haben; Geräte brauchen eine
  Gerätesperre.
- Die App ist an die Adresse gebunden. Nach einem Wechsel der Domain müssen die Anwender sie neu
  installieren; noch nicht übertragene Offline-Notizen vorher übertragen.

## B10. Spracherfassung (Whisper, ADR 0005)

- Container `stt`; die API ruft ihn intern unter `http://stt:9000` auf. Schalter
  `LH_SPEECH=whisper|disabled`.
- Modell über `STT_MODEL=small|medium` in `.env`; nach einer Änderung neu bauen
  (`docker compose --env-file .env up -d --build stt`). Beim Bauen wird das Modell von
  `huggingface.co` geladen – nur dann ist Internetzugang nötig.
- Bedarf: `small` ca. 1 GB RAM, `medium` ca. 2 GB; `STT_THREADS` begrenzt die Kerne. Der Host der
  Einrichtung hat dafür ausreichend Kapazität (Nr. 71 e).
- Der Dienst speichert nichts und protokolliert nur Dauer und Rechenzeit.
- Wer diktieren darf, steht unter Rollen & Rechte („Spracherfassung (Diktat) in Textfeldern nutzen“).

## B11. Mitteilungen per WhatsApp (optional, ADR 0006)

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
  (Nr. 71 d). Die automatischen Tests sprechen nur mit einem **nachgebauten** Dienst
  (`backend/tests/test_messages.py`, `test_whatsapp_simulation.py`). Vor dem ersten Einschalten
  im Betrieb folgt deshalb die Erprobung unten. Bis dahin bleibt der Schalter aus.

### Erprobung mit dem Konto der Einrichtung (HL-413)

Wo die Erprobung läuft und welches Testgerät Empfänger ist, ist noch offen
(`docs/OFFENE_ENTSCHEIDUNGEN.md` Nr. 74). Nur mit einem dienstlichen Testgerät und einem
synthetischen Testklienten, nie mit Klientendaten.

1. **Bei Meta vorbereiten:** WhatsApp Business Platform mit eigener Telefonnummer, App mit
   App-Secret, dauerhaftes Zugriffstoken eines Systembenutzers, mindestens eine **freigegebene**
   Vorlage.
2. **`.env` ergänzen:** `LH_WHATSAPP=cloud`, `LH_WHATSAPP_PHONE_NUMBER_ID`, `LH_WHATSAPP_TOKEN`,
   `LH_WHATSAPP_APP_SECRET`, `LH_WHATSAPP_VERIFY_TOKEN` (frei gewählt). Danach `scripts/install`.
   Ohne vollständige Angaben startet die API nicht; die Startprüfung nennt den fehlenden Wert.
3. **Webhook bei Meta eintragen:** Rückruf-Adresse `https://<Domain>/api/webhooks/whatsapp`,
   Prüfkennwort = `LH_WHATSAPP_VERIFY_TOKEN`, Feld „messages“ abonnieren. Meta prüft die Adresse
   sofort; schlägt das fehl, leitet der vorgeschaltete nginx den Pfad nicht weiter.
4. **Vorlage in VAMIREO.doku** unter Kataloge → Nachrichtenvorlagen mit **gleichem Namen** und Text
   anlegen. Der Rufnummernzweck des Testgeräts muss WhatsApp erlauben.
5. **Testmitteilung** an den Testklienten senden (Mitteilungen). Erwartet: „gesendet“, kurz danach
   „zugestellt“ und nach dem Öffnen „gelesen“ – diese Zustände kommen über den Webhook.
6. **Fehlerfälle prüfen:** Nummer ohne WhatsApp → Fehler 131026; Vorlage, die bei Meta fehlt →
   132001; absichtlich falsches Token → 190 (danach wieder richtig eintragen).
7. **Ergebnis** mit Datum im Testreport (`docs/TESTREPORT.md`, Abschnitt „Erprobung WhatsApp“)
   eintragen. Erst danach bleibt der Schalter dauerhaft an.
8. **Abbruch** jederzeit: `LH_WHATSAPP=disabled` und die API neu starten.

## B12. Virenscanner (ClamAV)

- Container `clamav`. Erster Start: Signaturdownload, mehrere Minuten; bis dahin lehnt die API
  Uploads mit „Virenprüfung nicht erreichbar“ ab.
- Signatur-Updates lädt der Container direkt aus dem Internet (`database.clamav.net`, HTTPS) über
  das Netz `updates` (Nr. 21). Die Firewall des Servers muss das für diesen Container erlauben.
- Speicherbedarf ca. 1–1,5 GB RAM.

## B13. Weitere Einstellungen (optional)

| Variable | Standard | Bedeutung |
|---|---|---|
| `LH_IMPORT_MAX_BYTES` | 5242880 | Maximale CSV-Dateigröße (Byte) |
| `LH_IMPORT_MAX_ROWS` | 20000 | Maximale Datenzeilen je Import |
| `LH_IMPORT_STAGING_HOURS` | 24 | Frist, nach der nicht ausgeführte Vorschauen geleert werden |
| `LH_PHOTO_MAX_BYTES` | 10485760 | Maximale Fotogröße beim Hochladen |
| `LH_PHOTO_SIZE_PX` | 512 | Kantenlänge des gespeicherten Fotos |
| `LH_ATTACHMENT_MAX_BYTES` | 26214400 | Maximale Größe eines Anhangs |
| `LH_DB_POOL_SIZE` | 10 | Datenbankverbindungen der API und zugleich Zahl der Anfragen, die gleichzeitig bearbeitet werden (2–30, Kapitel B16) |
| `LH_DB_MAX_OVERFLOW` | 10 | Zusätzliche Verbindungen bei Spitzen (0–30) |
| `LH_REQUEST_QUEUE_TIMEOUT_S` | 30 | Längste Wartezeit einer Anfrage, bevor „Der Server ist gerade ausgelastet“ kommt (Kapitel B16) |

Diese Variablen stehen nicht in `compose.yaml`; wer sie ändern will, muss sie dort im Abschnitt
`environment` der API ergänzen.

## B14. Datensicherung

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

## B15. Fachdaten entfernen (Inbetriebnahme)

Damit lässt sich die Probeinstallation in Betrieb nehmen, ohne alles neu einzurichten (Nr. 77).
`scripts/fachdaten-entfernen` entfernt alle Klientendaten und die Demokonten; die Schritte stehen
in `docs/INSTALLATION.md`, Abschnitt 16.4.

- **Entfernt:** Klienten mit Dokumentation (auch abgeschlossene und unterschriebene Fassungen,
  Nachträge, Unterschriften), Anhänge, Dokumente der Klientenakte, Kontakte, Notizen,
  Einwilligungen, Telefonnummern, Mitteilungen und CSV-Importe, jeweils mit den Dateien; dazu die
  Demokonten `demo.admin`, `olga.orga`, `anna.beispiel`, `bernd.muster` und `carla.leitung`.
- **Bleibt:** alle Einstellungen in sys (Organisation, Logo, Links, Anbindungen, E-Mail),
  die eigenen Konten mit Rollen, Gruppen und Zwei-Faktor, Fachbereiche, Gruppen, Kataloge und das
  Audit-Protokoll.
- Ohne Bestätigung zeigt der Befehl nur an, was entfernt würde. Das Skript verlangt die Eingabe
  „LÖSCHEN“ und sichert vorher. Ein Eintrag `fachdaten.removed` im Audit-Protokoll hält fest,
  wer es wann ausgeführt hat und wie viele Datensätze entfernt wurden – ohne Namen.
- Hat ein Demokonto noch Verweise, die nicht zu den Klientendaten gehören, wird es nicht gelöscht,
  sondern gesperrt: ohne Passwort, Rollen und Zwei-Faktor. Die Ausgabe nennt es.
- **Nur vor dem Echtbetrieb.** Danach gelten die Aufbewahrungsvorgaben (KL-004); echte
  Dokumentation wird nicht auf diese Weise gelöscht.

## B16. Last und Antwortzeiten (NFR-001)

Die API bearbeitet höchstens `LH_DB_POOL_SIZE` Anfragen (Vorgabe 10) gleichzeitig. Weitere warten
der Reihe nach, ohne Thread und Datenbankverbindung zu belegen; wer länger als
`LH_REQUEST_QUEUE_TIMEOUT_S` Sekunden (Vorgabe 30) wartet, erhält „Der Server ist gerade
ausgelastet. Bitte in einem Moment erneut versuchen.“ (HTTP 503, im Protokoll der API sichtbar).
Ohne diese Grenze konnte sich die API bei starker Last festfahren und antwortete minutenlang mit
Fehlern; das fand der Lasttest vor 1.0.0.

- **Lasttest:** `tools/lasttest.py` mit synthetischen Lastdaten (`python -m app.cli lastdaten`,
  im Betrieb gesperrt). Ablauf in `tools/README.md`; **nur auf einer Testinstanz**, nie im
  Echtbetrieb, denn der Test legt Dokumentationen an. Ergebnisse stehen im Testreport.
- **Ergebnis 1.0.0** (Testrechner mit 4 Kernen, 10.000 Klienten, 100.000 Dokumentationen): Mit 50
  gleichzeitigen Nutzern laden alle zentralen Ansichten in 95 % der Fälle in höchstens 0,4 s
  (Ziel 3 s). Bei etwa sechsfacher Last gab es keine Fehler; die Ladezeiten stiegen auf etwa 3 s.
- **Häufige Meldung „ausgelastet“:** Last und Antwortzeiten im Protokoll der API prüfen
  (`docker compose --env-file .env logs api`). `LH_DB_POOL_SIZE` nur erhöhen, wenn der Host
  Reserven hat; die Datenbank erlaubt höchstens 100 Verbindungen für API, Worker und Werkzeuge.
  Die Variablen wie in Kapitel B13 in `compose.yaml` ergänzen.

# Anhang

## Hilfe

Bei Fragen wenden Sie sich zuerst an Ihre Leitung oder Administration. Technische Unterstützung:
VAMIREO@warnecke.cloud. Die installierte Version finden Sie unter sys → Info → Software-Info.

## Änderungen an diesem Handbuch

- **Version 1.0.0** – Neues Kapitel B16: Begrenzung gleichzeitiger Anfragen mit Meldung „ausgelastet“ und Lasttest (NFR-001); Kapitel B13 um `LH_DB_POOL_SIZE`, `LH_DB_MAX_OVERFLOW` und `LH_REQUEST_QUEUE_TIMEOUT_S`.
- **Version 0.5.5** – Neues Kapitel B15: Fachdaten entfernen, um die Probeinstallation ohne Klienten- und Demodaten in Betrieb zu nehmen.
- **Version 0.5.4** – Kapitel A3: Keytab ist nur eine Anzeige unter „Speichern“, Ursache bei fehlgeschlagener Windows-Anmeldung im Audit-Protokoll, Sperre je Person. Kapitel B5: Container nach jedem Keytab-Tausch neu erzeugen, Anmeldebremse je Person und je Adresse, Selbsttest `kerberos-test`.
- **Version 0.5.3** – Keine inhaltliche Änderung am Handbuch; `scripts/update` legt die Programmdateien jetzt für die Container lesbar an (Abhilfe für ältere Updates in Abschnitt 8 der Installationsanleitung).
- **Version 0.5.2** – Kapitel B: Änderungen an `.env` mit `scripts/install` übernehmen; Startprüfung mit verständlichen Meldungen bei fehlerhafter `.env` und falschem Datenbank-Passwort.
- **Version 0.5.1** – Kapitel B3: erstes Konto bei der Inbetriebnahme mit leerer Datenbank; Verweis auf die Abschnitte 16.1–16.3 der Installationsanleitung (Nr. 75).
- **Version 0.5.0** – Kapitel A3 um den Bereich „Windows-Anmeldung“ ergänzt (neues Bildschirmfoto:
  windows-anmeldung), Kapitel B5 um Betrieb, Keytab und die Browser-Einstellungen per
  Gruppenrichtlinie für die Windows-Anmeldung über Kerberos.
- **Version 0.4.0** – Erste Fassung als eigenes Handbuch in der Anwendung. Teil A aus Teil D
  „Verwaltung (sys)“ des bisherigen Handbuchs (Kapitel A1–A7); Kapitel A4 „E-Mail-Versand“ um
  Mailserver, Testmail, Vorlagen und Versandprotokoll ergänzt (neues Bildschirmfoto: mailserver), Kapitel A5 „Einstellungen“ um den
  Hinweis auf neue Versionen. Teil B aus dem bisherigen Betriebshandbuch `docs/ADMINISTRATION.md`
  (Kapitel B1–B14), Kapitel B7 um die E-Mail-Einstellungen in Sys ergänzt, Kapitel B9 um Name,
  Seite „Keine Verbindung“ und Updates der App, Kapitel B11 um den Ablauf der Erprobung von
  WhatsApp mit dem Konto der Einrichtung.

# Sicherheit (Arbeitsstand)

Übernommen aus VAMIREO 0.37.5 (`docs/security.md`, Commit `25d33ec`) und auf VAMIREO.doku
zugeschnitten: Die Abschnitte zu VAMIREO.erp und VAMIREO.project sind entfernt. Die Angaben
„Umgesetzt in P…“ und die Versionsnummern bis 0.37.5 beziehen sich auf die Quelle.

## Neu in VAMIREO.doku 0.1.0
- **Herkunftsprüfung (HL-505):** Ändernde Anfragen (POST, PUT, PATCH, DELETE) mit einem `Origin`,
  der nicht zu `LH_PUBLIC_URL` passt, weist die API mit 403 ab – zusätzlich zu SameSite-Cookies.
- **Weitergeleitete Header (HL-504):** Die API glaubt `X-Forwarded-For`/`-Proto` nur vom
  Proxy-Container (feste Adresse im internen Netz), der Proxy-Container nur dem nginx der Einrichtung.
- **Ein Port (HL-502):** Nur der Proxy-Container ist erreichbar, standardmäßig an `127.0.0.1`.
- **HSTS (HL-503)** setzt nur der nginx der Einrichtung; die übrigen Sicherheits-Header kommen
  aus dem Proxy-Container. `Permissions-Policy`: Mikrofon nur für die eigene Seite (Diktat),
  Kamera und Standort gesperrt.
- **E-Mail-Warteschlange (HL-103):** Aufträge enthalten nur Verweise und Metadaten, keine
  Adressen oder Inhalte; vor dem Versand prüft der Worker Konto und Rolle erneut.

## Grundsätze
1. **Default deny** – jeder Endpunkt benötigt Authentifizierung und objektbezogene Autorisierung (AUTH-001).
2. **Eine zentrale Prüffunktion** „darf Benutzer X auf Klient Y zugreifen?“ – wird von allen Abfragen (Liste, Suche, Detail, Export, Datei) genutzt (AUTH-010).
3. **Datensparsames Logging** – Logs enthalten Request-ID, Pfad, Status, Dauer, Benutzer-UUID; keine Inhalte (SEC-003).
4. **Sichere Voreinstellungen** – Produktion startet nicht mit Platzhalter-Secrets; API-Doku in Produktion abschaltbar.
5. **Keine Outbound-Verbindungen** im Standardbetrieb (TECH-006).

## Umgesetzt in P0
- Konfiguration nur über Umgebungsvariablen; Start in `production` verweigert unsichere/fehlende `SECRET_KEY`.
- Sicherheits-Header (CSP, X-Content-Type-Options, Referrer-Policy, Frame-Schutz, Permissions-Policy) im Frontend-Nginx für alle Antworten, auch für `/api/` (HL-410). Die API setzt dieselben Header zusätzlich für den direkten Aufruf im Test; der Proxy gibt sie nicht doppelt weiter. `backend/tests/test_proxy_header.py` prüft die Konfiguration, der CI-Job `compose` die ausgelieferten Header.
- DB nur im internen Docker-Netz.
- Container laufen als Nicht-Root-Benutzer.

## Umgesetzt in P1
- **Lokale Konten** mit Argon2id (AUTH-005); Mindestlänge 12 Zeichen; gleiche Fehlermeldung und Laufzeit für unbekannte Benutzer.
- **Sitzungen** serverseitig, im Cookie nur ein Zufallstoken (in der DB nur dessen SHA-256-Hash). Cookie `HttpOnly`, `Secure`, `SameSite=Strict`, Pfad `/api`. Leerlauf 30 min, maximal 10 h (konfigurierbar).
- **CSRF**: Double-Submit-Token im Header `X-CSRF-Token` für alle ändernden Anfragen.
- **Login-Begrenzung**: 5 Fehlversuche je Benutzername+IP in 15 min → HTTP 429. *Hinweis:* im Speicher des API-Prozesses; bei mehreren API-Instanzen in die DB verlagern.
- **Sperren wirkt sofort**: Benutzer und Rollen werden bei jeder Anfrage frisch geladen; Sperren/Passwort-Reset beendet alle Sitzungen (AUTH-007).
- **Zugriffsprüfung** zentral in `backend/app/access.py` (default deny, AUTH-002/003/010). Nicht berechtigte und nicht existierende Klienten-IDs liefern gleichermaßen 404.
- **Rollentrennung** (AUTH-009): Benutzer/Rollen nur Systemadministration; Gruppen/Klienten/Zuordnungen nur Organisationsadministration; Systemadministration sieht ohne Zuordnung **keine** Klienten.
- **Verzeichnis-Administration** (AUTH-006) darf nur von Inhabern dieser Rolle vergeben werden.
- **Administration nur lokal, mit Zwei-Faktor** (HL-401, HL-402, ADR 0017): Administrationsrollen nur
  an lokalen Konten, nicht zusammen mit fachlichen Rollen; ohne bestätigten zweiten Faktor lässt der
  Server nur Bestätigung bzw. Einrichtung zu. TOTP-Schlüssel AES-GCM-verschlüsselt, Codes nur einmal
  gültig, Wiederherstellungscodes als Argon2-Hash; Fehlversuche werden begrenzt.
- **Passwortregeln** (TA-P06): mindestens 12 Zeichen, nicht der Benutzername, nicht in der Liste
  häufiger Passwörter, nicht nur wenige wiederholte Zeichen; geprüft beim Anlegen, Zurücksetzen und
  Ändern.
- **Links zu anderen Anwendungen** (TA-Q03/Q04): nur `https://` (im Testbetrieb `http://localhost`),
  keine Anmeldedaten in der Adresse, Öffnen mit `rel="noopener noreferrer"`.
- **Prüfprotokoll** `audit_events`: nur Metadaten; per PostgreSQL-Trigger append-only (DB-001).

## Umgesetzt in P2
- **CSV-Import** nur für Organisationsadministration; Rohdatei wird nicht gespeichert, Vorschaudaten nach Ausführung bzw. 24 h gelöscht; Meldungen im Protokoll ohne Feldinhalte (CSV-008, SEC-003). Größe und Zeilenzahl begrenzt (CSV-009). Felder dürfen nicht mit `=`, `+`, `@` beginnen.
- **CSV-Export** neutralisiert Formelzeichen (`= + - @` am Anfang), wird auditiert (CSV-009, DAT-005).
- **Profilfotos**: Inhaltsprüfung mit Pillow, Pixelgrenze gegen Decompression-Bombs, Neukodierung ohne EXIF/GPS, zufälliger Dateiname, Zugriff nur über die API mit derselben Rechteprüfung wie die Klientenansicht (KL-002, AUTH-010, AT-13).
- **Änderungsverlauf** `client_history` per PostgreSQL-Trigger append-only (DB-001). Er enthält alte/neue Werte und ist daher nur der Organisationsadministration zugänglich.
- **Optimistisches Locking** bei der Stammdatenbearbeitung (Versionsnummer, 409 bei Konflikt).

## Umgesetzt in P3 (Dokumentation)
- **Sichtbarkeit**: eine Dokumentation ist sichtbar, wenn der Benutzer aktuell auf mindestens einen Teilnehmer Zugriff hat; Entwürfe nur für den Verfasser. Gleiche Prüfung für Liste, Suche, Detail, Versionen und Nachträge (AUTH-010).
- **Teilnehmer ohne Berechtigung** werden nie namentlich angezeigt – auch nicht in früheren Versionen –, nur als Anzahl. *Hinweis:* Der Dokumentationstext einer Gruppendokumentation ist für alle berechtigten Teilnehmer-Betreuenden gleich sichtbar (offene Frage Nr. 17).
- **Anlegen** nur für eigene, aktive, berechtigte Klienten; Gruppe nur eigene aktive (DOK-004, GR-002).
- **Unveränderbarkeit**: abgeschlossene Fassungen liegen als Versionen mit SHA-256-Inhalts-Hash vor; Versionen und Nachträge sind per Trigger append-only (DOK-006, DB-001).
- **Korrektur** nur Verfasser oder Leitung, jeweils mit Zugriff auf alle Teilnehmer, mit Pflichtbegründung.
- **Optimistisches Locking** gegen stilles Überschreiben (DOK-010, AT-15).
- **Prüfprotokoll** enthält nur Metadaten (Typ, Teilnehmerzahl, Rückdatierung, geänderte Feldnamen) – nie den Text (AT-16).
- Verworfene Entwürfe werden physisch gelöscht (Datensparsamkeit), der Vorgang wird protokolliert.

## Umgesetzt in P4 (Teil 1: Unterschriften)
- **Elektronisch erfasste Unterschrift/Quittierung** – ausdrücklich keine qualifizierte elektronische Signatur nach eIDAS (SIG-005). Fachliche und rechtliche Eignung ist vor Einsatz zu prüfen.
- Je Klient bzw. Mitarbeiter einzeln, gebunden an Versionsnummer **und** SHA-256-Inhalts-Hash der unterschriebenen Fassung; Erfassungskontext: erfassende Person, Serverzeit, Eingabegerät (SIG-002/003).
- Nach einer Unterschrift ist die Fassung gesperrt: keine Korrektur, nur Nachtrag (DOK-006, SIG-004). Tabelle `signatures` ist append-only.
- Bilder: Prüfung auf echtes PNG, Größe, „nicht leer“; Neukodierung in Graustufen ohne Metadaten; zufälliger Dateiname im Volume `files`; Abruf nur mit Zugriff auf den betroffenen Klienten (AUTH-010); keine Bilddaten in Logs (SEC-003).
- Mitarbeiter unterschreiben nur für sich selbst; Klientenunterschriften nur für sichtbare Teilnehmer.
- Offen (Pflichtenheft §16): Vertretung/gesetzliche Betreuung, Verweigerung, fehlende Unterschriften.

## Umgesetzt in P4 (Teil 2: Anhänge, PDF)
- **Anhänge** (DAT-001…003, AT-13): Whitelist nach Inhalt (PDF, DOCX, XLSX, JPG, PNG), Endung muss passen; Makro-Dokumente, auffällige ZIP-Strukturen und PDFs mit Skripten werden abgelehnt; Bilder ohne Metadaten neu kodiert; ClamAV-Prüfung, **fail closed**; zufällige Dateinamen außerhalb des Webverzeichnisses; Download nur mit Rechteprüfung der Dokumentation, `Content-Disposition: attachment`, `nosniff`, CSP `sandbox`; Downloads werden protokolliert. Entfernen nur im Entwurf (Datei gelöscht, Metadaten bleiben). Anhänge vor Abschluss sind Teil von Snapshot und Hash.
- **PDF-Export** (DAT-004/005, AT-14): aus der berechtigungsgefilterten Ansicht; nicht berechtigte Teilnehmer und deren Unterschriften erscheinen nicht; Kopf mit Organisationslogo, Fuß mit Zeitpunkt, Benutzer, Dokument-/Versionskennung; Entwürfe mit Wasserzeichen; jeder Export wird protokolliert.
- **Kollegen-Auswahl** liefert nur Anzeigenamen aktiver Benutzer.
- **Eigenes Profil** (`/api/me/…`): wirkt ausschließlich auf das Konto der Sitzung – keine Benutzer-ID in der Adresse. Passwortwechsel nur mit aktuellem Passwort, mit Fehlversuchs-Sperre; danach werden alle anderen Sitzungen beendet. Profilbild wird neu kodiert (ohne Metadaten) und nur dem Benutzer selbst ausgeliefert (`no-store`). Prüfprotokoll nennt nur das geänderte Feld, keine Werte.
- **Offline-Schnelldokumentation** (ADR 0007): auf dem Gerät liegen nur die eigene Klientenliste (Name, Kundennummer) und nicht übertragene Kurznotizen – AES-GCM-verschlüsselt mit nicht auslesbarem Schlüssel, je Benutzer getrennt, Profil höchstens 12 Stunden und beim Abmelden gelöscht. Die Übertragung durchläuft dieselben Zugriffs- und Rechteprüfungen wie online; eine Gerätekennung (`client_ref`) verhindert Dubletten. Der Service Worker speichert weiterhin keine API-Antworten. Restrisiko: Wer ein entsperrtes Gerät in der Hand hat, sieht innerhalb der Frist die Namen der Klienten – Gerätesperre ist Pflicht.
- **Mitteilungen per WhatsApp** (ADR 0006, standardmäßig aus): Versand nur mit Recht `messages.send` und nur für zugängliche Klienten; Empfänger ermittelt der Server (Zweck + WhatsApp-Freigabe an der Rufnummer, Notfallkontakte nur bei „Notfallinfo“), eine manipulierte Auswahl kann keine fremden Empfänger hinzufügen. Nur bei Meta freigegebene Vorlagen; Platzhalter werden geprüft. Rückmeldungen von Meta nur mit gültiger HMAC-Signatur; eingehende Antworten werden nicht gespeichert. Zugangsdaten nur in `.env`. Logs und Prüfprotokoll ohne Rufnummern und Texte. An Meta gehen Rufnummer, Vorlagenname und Platzhalterwerte.
- **Meine Klienten** (`/api/clients/overview`): liefert ausschließlich zugängliche Klienten; Favoriten sind je Benutzer gespeichert, gewähren **keinen** Zugriff und verschwinden aus der Ansicht, sobald der Zugriff endet. „Zuletzt geöffnet“ liegt nur im Browser des Geräts (Kennungen ohne Namen, je Benutzer getrennt). Profilfotos kommen über den zugriffsgeprüften Foto-Endpunkt (`no-store`).
- **Benachrichtigungen** werden bei jedem Abruf frisch berechnet (nichts gespeichert oder verschickt); Hinweise zu Klientenakten nur für Klienten mit Zugriff (AUTH-010).
- **Spracherfassung** (ADR 0005): Aufnahme nur an den eigenen Container `stt` (internes Netz, kein Internet, read-only, ohne Capabilities); keine Speicherung von Aufnahme oder Text auf dem Server; Logs und Prüfprotokoll nur mit Dauer/Größe; Recht `speech.use`; Formatprüfung nach Inhalt, Größen- und Dauergrenzen; `Permissions-Policy: microphone=(self)`. Die Browser-Spracherkennung wird bewusst **nicht** verwendet (würde Ton an Dritte senden).

## Rollen & Rechte (konfigurierbar, ADR 0004)

Die Systemadministration vergibt (seit VAMIREO.doku 0.3.0, vorher die Organisationsadministration)
unter *sys → Benutzer und Rechte → Rollen und Rechte* per Häkchen, welche Rolle welche Aktion ausführen darf. Der Server
prüft jede Aktion gegen diese Tabelle (default deny); Änderungen stehen im Prüfprotokoll.
**Nicht** konfigurierbar sind: welche Klienten jemand sieht (nur Zuordnungen, AUTH-002), Rechte
mit Zugriff auf alle Klienten (nur Org.-Administration), Benutzerverwaltung, Rechtevergabe selbst
und die Grundrechte der Dokumentation. Die folgende Matrix zeigt die **Standardwerte**.

## Berechtigungsmatrix (Standardwerte)

Entschieden (offene Fragen Nr. 10/11): Die Organisationsadministration verwaltet alle Fachbereiche;
die Leitung sieht – wie alle anderen – nur Klienten der ihr zugewiesenen Gruppen bzw. direkte Zuordnungen.

| Aktion | Betreuungskraft | Leitung | Org.-Admin | System-Admin |
|---|---|---|---|---|
| Eigene/zugeordnete Klienten sehen | ✔ (Zuordnung) | ✔ (Zuordnung) | ✔ (Zuordnung) | ✔ (Zuordnung) |
| Benutzer anlegen, sperren, Rollen | – | – | – | ✔ |
| Gruppen, Klienten-Grunddaten, Zuordnungen | – | – | ✔ | – |
| CSV-Import/-Export, Fotos, Archiv, Verlauf | – | – | ✔ | – |
| Profilfoto ansehen | ✔ (Zuordnung) | ✔ (Zuordnung) | ✔ | – |
| Dokumentation anlegen/eigene Entwürfe | ✔ (Zuordnung) | ✔ (Zuordnung) | nur mit Zuordnung | nur mit Zuordnung |
| Abgeschlossene Doku lesen, Nachtrag | ✔ (≥ 1 Teilnehmer) | ✔ (≥ 1 Teilnehmer) | nur mit Zuordnung | nur mit Zuordnung |
| Korrektur (neue Version) | nur eigene | ✔ (Zugriff auf alle Teilnehmer) | – | – |
| Kategorien und Fachbereiche pflegen | – | – | ✔ | – |
| Kontaktpersonen anlegen/ändern (Nr. 25) | ✔ | ✔ | ✔ | – |
| Kontaktpersonen archivieren, Kontaktrollen pflegen | – | ✔ | ✔ | – |
| Kontakte einem Klienten zuordnen/beenden | ✔ (Zuordnung) | ✔ (Zuordnung) | ✔ (alle) | – |
| Akte lesen: Hinweise, Dokumente, Einwilligungen | ✔ (Zuordnung) | ✔ (Zuordnung) | ✔ (alle) | – |
| Hinweise pflegen, Dokumente hochladen/bearbeiten | ✔ (Zuordnung) | ✔ (Zuordnung) | ✔ (alle) | – |
| Dokumente archivieren/wiederherstellen | – | ✔ (Zuordnung) | ✔ (alle) | – |
| Einwilligungen erfassen/widerrufen (Nr. 24) | ✔ (Zuordnung) | ✔ (Zuordnung) | ✔ (alle) | – |
| Dokumentarten, Einwilligungszwecke pflegen | – | ✔ | ✔ | – |

## E-Mail-Versand (ADR 0008)
- Standardmäßig aus; Versand nur an den Mailserver der Einrichtung, STARTTLS/SSL mit
  Zertifikatsprüfung; unverschlüsselt nur ohne Anmeldung (sonst startet die API nicht).
  Bei Anbindung über IP-Adresse wird gegen `LH_SMTP_TLS_NAME` geprüft. Die Prüfung lässt sich
  nur ausdrücklich abschalten (`LH_SMTP_TLS_VERIFY=false`, für selbst ausgestellte Zertifikate
  im eigenen Netz) – dann ist der Mailserver nicht mehr gegen Verwechslung geschützt.
- Inhalt ausschließlich Versionshinweise – keine Klientendaten; je Empfänger eine eigene E-Mail.
- Empfänger: aktive Konten mit Rolle Leitung, Organisations- oder Systemadministration und
  freiwillig hinterlegter Adresse. Adressen fremder Konten sieht und pflegt nur die
  Systemadministration (AUTH-009); Status und Testnachricht (nur an die eigene Adresse) ebenso.
- Audit `version.announced`, `mail.test`: nur Zahlen/Fehlercodes; Logs ohne Adressen (SEC-003).

## Zugangsdaten per E-Mail (0.19.0, Nr. 39)
- Neue Konten brauchen eine E-Mail-Adresse; die Zugangsdaten gehen nur an diese Adresse.
- Von der Administration vergebene Passwörter (Anlegen, Zurücksetzen) müssen bei der ersten
  Anmeldung geändert werden. Die Sperre prüft der Server bei jeder Anfrage; erlaubt sind nur
  `/api/auth/me`, `/api/auth/logout` und `/api/me/password` (Antwort sonst 403 mit Kopfzeile
  `X-Password-Change-Required`).
- Passwörter erscheinen weder in Protokollen, Audit-Einträgen noch API-Antworten.

## Konten, Active Directory und öffentliche Seiten
- Active Directory (0.25.0, ADR 0011): LDAPS/StartTLS mit geprüftem Zertifikat und Namensprüfung (keine Abschaltung vorgesehen); Dienstkonto nur lesend, Zugangsdaten nur in `.env`; keine AD-Passwörter in VAMIREO; Zuordnung über `objectGUID`; nur aktive Mitglieder der VAMIREO-Gruppe (auch verschachtelt). Laufende Sitzungen werden alle 15 Minuten nachgeprüft (Austritt/Sperre → Abmeldung); nach 30 Tagen außerhalb der Gruppe wird das Konto gesperrt (Abgleich alle 6 Stunden, Audit
`user.directory_missing`, `user.deactivated` mit `via=directory_sync`; leere Gruppe oder AD-Ausfall ändern
nichts); bei AD-Ausfall keine neuen AD-Anmeldungen, lokale Konten bleiben. Gleichnamige lokale Konten werden nie still übernommen. Einstellungen und Verbindungstest nur Verzeichnisadministration (AT-03); erste Vergabe dieser Rolle nur über die Server-Konsole. Logs enthalten nur Fehlerart, keine Namen oder Passwörter. Audit: `user.created_from_directory`, `user.linked_to_directory`, `auth.directory_revoked`, `directory.tested`.
- Konten löschen (0.25.1, Nr. 47): nur ohne fachliche Spuren; geprüft werden automatisch alle Fremdschlüssel auf `users` (auch künftige Tabellen). Das Prüfprotokoll hat keinen Fremdschlüssel mehr auf `users` (in der Quelle seit Migration 0023, hier Teil der Grundmigration), bleibt unveränderlich und verweist weiter auf die Kennung; Audit `user.deleted` ohne Namen. AD-Zuordnung lösen sperrt das Konto (`user.unlinked_from_directory`). Erste AD-Anmeldung legt kein zweites Konto an, wenn ein lokales mit gleichem Namen/E-Mail existiert (`auth.directory_conflict`).
- Zuordnungen kopieren (0.25.0): nur Systemadministration, ergänzend, mit Vorschau; Teile nur mit dem jeweiligen Recht (Doku-Gruppen `groups.manage`); Administrationsrollen und direkte Klientenzuordnungen werden nie kopiert. Audit `user.assignments_copied`.
- Impressum und Datenschutzerklärung (0.24.0): einzige Endpunkte ohne Anmeldung neben dem Health-Check: `GET /api/public/imprint` und `/api/public/privacy` liefern nur Organisationsname und Text; Pflege nur mit `organization.manage`, Audit `organization.imprint_set` / `organization.privacy_set`. Darstellung als Text (kein HTML).

## Fachdaten entfernen (0.5.5, Nr. 77)

- Nur auf dem Server (`scripts/fachdaten-entfernen`, Befehl `python -m app.cli fachdaten-entfernen`), kein Endpunkt in der Anwendung. Ohne `--ja` nur Vorschau; das Skript verlangt die Eingabe „LÖSCHEN“ und sichert vorher.
- Auf PostgreSQL leert `TRUNCATE` die Fachtabellen. Das umgeht bewusst die Zeilen-Trigger, die Fassungen, Nachträge, Unterschriften und den Klientenverlauf unveränderlich machen – nur hier und nur für die Inbetriebnahme; ohne `CASCADE`, damit keine Tabelle außerhalb der Liste mitgelöscht wird. Das Prüfprotokoll bleibt unangetastet.
- Wartezeit auf Sperren höchstens 60 Sekunden (`lock_timeout`); danach Abbruch ohne Änderung.
- Audit `fachdaten.removed` mit Anzahlen je Tabelle, ohne Namen und Inhalte (SEC-003). Demokonten werden über die normale Kontolöschung entfernt (Nr. 47) oder, falls noch Verweise bestehen, gesperrt.
- Nur vor dem Echtbetrieb; danach gelten die Aufbewahrungsvorgaben (KL-004).

## Windows-Anmeldung über Kerberos (0.5.0, ADR 0020)
- Nur Tickets mit AES (aes256/aes128-cts-hmac-sha1-96) für den eigenen Dienstnamen und aus dem eingestellten Kerberos-Bereich; NTLM wird abgelehnt, RC4- und DES-Einträge der Keytab werden nicht verwendet.
- Schutz gegen Wiederholung: Der Hash jedes Tickets wird 15 Minuten gespeichert (`kerberos_replay`), ein zweites Vorzeigen wird abgewiesen. Die Tabelle wird nicht aus VAMIREO übernommen.
- Anfragen brauchen den Kopf `X-VAMIREO-Login: 1` (kein Auslösen über fremde Seiten); Fehlversuche zählen zur Begrenzung der Anmeldeversuche – seit 0.5.4 **je Person**, sobald der Absender des Tickets feststeht (5 in 15 Minuten), sonst je Adresse mit höherer Grenze (100), damit am Terminalserver nicht ein Benutzer alle anderen aussperrt.
- Angemeldet wird nur, wer im AD in der VAMIREO-Gruppe ist; Anlage und Zuordnung wie bei der AD-Anmeldung, nie stille Übernahme eines lokalen Kontos. Windows-Konten erhalten keine Sys-Rechte (HL-402).
- Die Keytab liegt nur lesbar als Docker-Secret im Container; angezeigt werden nur Prinzipal, Schlüsselversion und Verschlüsselungsart. Einstellungen nur für die Verzeichnisadministration, Audit `config.kerberos.updated`, `auth.login` mit `method=kerberos`, `auth.login_failed` nur mit Grund und bei `invalid_ticket` einem Kürzel der Ursache (z. B. `wrong_kvno`), ohne Namen, ohne Ticket und ohne Fehlertext der Bibliothek. Der Selbsttest `python -m app.cli kerberos-test` zeigt Fehlermeldungen nur auf der Konsole des Servers; Konfiguration und Ticket-Zwischenspeicher liegen nur während des Tests in einem temporären Verzeichnis.

## Offen (geplant)
| Thema | Paket |
|---|---|
| AD-Gruppen auf Rollen abbilden (bewusst nicht gewünscht, Nr. 46) | bei Bedarf |
| Prüfer/Revision: zeitlich begrenzte Lese-/Exportrechte | P3/P4 |
| Upload-Prüfung, ClamAV, Quarantäne | P4 |
| MFA für privilegierte Zugänge – erledigt: Pflicht für die Systemadministration (0.3.0), für fachliche Rollen freiwillig (Nr. 76) | – |
| Swagger-UI (`/api/docs`) lädt Skripte von einem CDN – nur Entwicklung, in Produktion abgeschaltet | – |
| Unabhängiger Sicherheitstest, DSFA, TOM – laut Projektleitung vor 1.0.0 erledigt (15.12.2026); die Unterlagen liegen nicht im Repository | – |

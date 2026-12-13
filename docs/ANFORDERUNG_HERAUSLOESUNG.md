# Anforderung: Herauslösung von VAMIREO.doku als eigenständige Anwendung

| | |
|---|---|
| Stand | 13.12.2026, Fassung 1.3 (Nr. 75: Inbetriebnahme voraussichtlich mit leerer Datenbank) |
| Auftrag | Projektleitung, 12.12.2026 |
| Quelle | Repository `tomi-w80/VAMIREO`, Version 0.37.5 (Commit `25d33ec`) |
| Ziel | Repository `tomi-w80/VAMIREO.doku` |
| Maßgeblich | `TECHNISCHE_ANFORDERUNGEN_VAMIREO.md` in `tomi-w80/VAMIREO.sys`, Fassung 1.3 (im Folgenden **TA**) |
| Begleitende Entscheidung | ADR 0014 und offene Frage Nr. 71 im Repository `tomi-w80/VAMIREO` |

Anforderungen tragen die Kennung **HL-nnn**. Die Stufe folgt der TA:
- **MUSS** ist Voraussetzung für die Abnahme.
- **SOLL** wird umgesetzt oder die Abweichung begründet.

## 1. Ziel und Rahmen

VAMIREO.doku (Betreuungsdokumentation) ist heute ein Modul des VAMIREO-Gesamtsystems, zusammen mit erp, project und sys. Es wird als **eigenständige Anwendung** in ein eigenes Repository herausgelöst:
- eigener Server,
- eigene Datenbank,
- eigene Versionen,
- betrieben unter einer **eigenen Domain hinter dem bestehenden nginx** der Einrichtung.

Damit lassen sich doku und das Gesamtsystem künftig getrennt weiterentwickeln (TA-G03, TA-OE-05).

**Gewählter Weg: Herauslösen statt Neubau.**
- Der vorhandene, getestete Code von doku wird übernommen.
- Er wird auf die Grundausstattung der TA gebracht, soweit sie heute fehlt (Abschnitt 4.5).
- Ein Neubau auf der Technik von VAMIREO.recruiting ist nicht Teil dieses Auftrags.
- Die verbleibenden technischen Abweichungen von TA §2.1 werden per ADR begründet (Abschnitt 4.8).
- TA §16.1 lässt das zu: Der Umstieg bestehender Anwendungen ist nicht verlangt.

**Nicht Teil des Auftrags:**
- Neue Fachfunktionen für doku. Die Herauslösung ändert das Verhalten für Anwender nicht, außer bei Anmeldung, Adresse und Handbuch (Abschnitt 4.5).
- Änderungen an **VAMIREO.erp** und **VAMIREO.project**. Sie bleiben von der Herauslösung **unangetastet** (HL-702).
- Die gemeinsame Anmeldung über den zentralen Anmeldedienst (TA-SSO01–SSO11). Ihre Einzelheiten sind noch offen (TA-OE-11).

## 2. Begriffe

| Begriff | Bedeutung |
|---|---|
| Quelle | Das VAMIREO-Gesamtsystem (`tomi-w80/VAMIREO`) mit seiner laufenden Datenbank |
| Ziel | Die neue Anwendung VAMIREO.doku (`tomi-w80/VAMIREO.doku`) |
| Übernahme | Einmaliges Kopieren der doku-Daten aus der Quelle in das Ziel (Abschnitt 4.4) |
| Umstellung | Der Zeitpunkt, ab dem doku nur noch im Ziel genutzt wird |

## 3. Umfang

### 3.1 Was in das Ziel wandert

| Bereich | Backend (Quelle `apps/backend/app/…`) | Oberfläche (Quelle `apps/frontend/src/…`) | Tabellen |
|---|---|---|---|
| Klienten, Gruppen, Zuordnungen, CSV-Import | `stammdaten/`, `api/clients.py`, `api/admin_clients.py`, `api/imports.py`, `api/departments.py` | `components/MyClients*`, `components/admin/…` | `clients`, `client_history`, `care_groups`, `client_group_memberships`, `user_group_memberships`, `client_assignments`, `client_favorites`, `csv_import_jobs`, `csv_import_rows`, `departments` |
| Klientenakte | `api/client_record.py`, `api/phones.py` | `components/akte/…`, `ClientView.tsx` | `client_doc_types`, `client_documents`, `client_notes`, `consent_purposes`, `client_consents`, `phone_purposes`, `client_phones`, `client_phone_purposes` |
| Kontakte | `api/contacts.py` | `ContactsSection.tsx` | `contact_roles`, `contact_person_roles`, `contact_persons`, `client_contacts` |
| Dokumentation, Unterschriften, Anhänge | `documentation/`, `files/`, `api/documentations.py`, `api/doc_categories.py` | `components/docs/…`, `QuickNote.tsx` | `doc_categories`, `documentations`, `documentation_participants`, `documentation_versions`, `documentation_addenda`, `documentation_staff`, `signatures`, `attachments` |
| Mitteilungen (ADR 0006) | `messaging/`, `api/messages.py` | `Messages.tsx` | `message_templates`, `message_batches`, `message_recipients` |
| Spracherkennung (ADR 0005) | `api/speech.py`, Container `stt` | `Dictate.tsx` | – |
| Offline-Schnelldokumentation (ADR 0007) | Offline-Kennung | `offline/`, `OfflineView.tsx`, Service Worker | – |
| Verlaufsbericht | `api/reports.py`, `reports/pdf.py` | – | – |
| Grundausstattung (Anmeldung, AD, Benutzer, Rollen und Rechte, Organisation, Audit, Mail, Profil, Info) | `auth/`, `accounts.py`, `access.py`, `permissions.py`, `audit.py`, `mail/`, `worker.py`, `core/`, `db/`, `api/admin.py`, `api/directory.py`, `api/organization.py`, `api/permissions.py`, `api/profile.py`, `api/me.py`, `api/mail.py`, `api/health.py` | Kopfzeile, Navigation, Anmeldung, Profil, Software-Info, Administration | `users`, `user_roles`, `role_permissions`, `auth_sessions`, `audit_events`, `app_settings` sowie die Versandaufträge (HL-103) |

Dazu kommen:
- die zugehörigen Tests;
- das Pflichtenheft `docs/pflichtenheft.md`: Es beschreibt bereits ausschließlich die Betreuungsdokumentation;
- die ADRs 0001–0008 und 0011;
- die doku-bezogenen offenen Fragen;
- die Teile A, B und D (ohne Kapitel 34) des Handbuchs mit ihren Bildern.

### 3.2 Was in der Quelle bleibt

- Alles mit dem Präfix `erp`/`erp_` oder `project`/`prj_` in Backend, Oberfläche, Tabellen, Migrationen und Tests.
- Die ERP-PDF-Berichte (`reports/erp_pdf.py`, `reports/sales_pdf.py`, `reports/pdfa.py`).
- Die Handbuchteile C und E sowie Kapitel 34 (ERP-Einstellungen).
- Die ADRs 0009, 0010, 0012 und 0013.

## 4. Anforderungen

### 4.1 Repository und Versionierung

| Nr. | Anforderung | Stufe |
|---|---|---|
| HL-001 | Oberste Ordnerstruktur nach TA §14 (`backend/`, `frontend/`, `e2e/`, `scripts/`, `docs/`, `assets/branding/`, `compose.yaml`, `compose.test.yaml`, `.env.example`). Die innere Paketstruktur des Backends bleibt wie in der Quelle und wird in `docs/ARCHITEKTUR.md` beschrieben; eine Angleichung an TA §14 (`authz/`, `services/`, `workers/`) ist nicht verlangt (HL-801). | MUSS |
| HL-002 | Der Code wird mit einem Herkunftsvermerk übernommen: Quelle, Version 0.37.5 und Commit `25d33ec` stehen im ersten Commit, im README und im CHANGELOG. Die Git-Historie der Quelle wird **nicht** übernommen, weil sie untrennbar ERP- und project-Code enthält. | MUSS |
| HL-003 | Eigene Versionszählung mit der Datei `VERSION` als einziger Quelle und `CHANGELOG.md` nach „Keep a Changelog“ (TA-V01–V05). Die erste Version ist **0.1.0**. Version 1.0.0 ist der abgenommene Echtbetrieb. | MUSS |
| HL-004 | Lizenz GPL-3.0-or-later, © Thomas Warnecke (TA-G11); `LICENSE` ist vorhanden. | MUSS |
| HL-005 | `CLAUDE.md` wird aus der Quelle übernommen und auf doku zugeschnitten. Die harten Regeln bleiben unverändert: keine echten Klientendaten, Kundennummern als Text, Default deny, keine Inhalte in Logs, keine Secrets, keine Telemetrie, offene Fragen nicht erfinden. | MUSS |
| HL-006 | Die Dokumente nach TA §13.2 liegen vor (Zuordnung siehe unter der Tabelle). | MUSS |
| HL-007 | Änderungen nur per Pull Request mit grüner CI; Releases als Tag `vX.Y.Z` (TA-V04). | MUSS |

Zuordnung der Dokumente zu HL-006:

| Dokument | Herkunft bzw. Inhalt |
|---|---|
| `PFLICHTENHEFT.md` | aus `docs/pflichtenheft.md` |
| `ARCHITEKTUR.md` | neu |
| `DATENMODELL.md` | neu |
| `ROLLEN_RECHTE.md` | neu |
| `ENTWICKLUNGSPLAN.md` | mit Abschnitt 7 dieser Anforderung |
| `ANFORDERUNGSMATRIX.md` | Pflichtenheft-IDs → Tests |
| `TESTPLAN.md`, `TESTREPORT.md` | neu |
| `OFFENE_ENTSCHEIDUNGEN.md` | die doku-bezogenen Einträge aus `docs/offene-fragen.md`, Nummern beibehalten |
| `INSTALLATION.md`, `ADMINISTRATION.md`, `BENUTZERHANDBUCH.md` | siehe HL-406 und HL-505 |
| ADRs | 0001–0008 und 0011 mit ihren Nummern unter `docs/decisions/` |

### 4.2 Herauslösen des Codes

| Nr. | Anforderung | Stufe |
|---|---|---|
| HL-101 | Backend, Oberfläche, Tests und Werkzeuge (`tools/handbuch_demodaten.py`, `tools/handbuch-bilder.cjs`) enthalten keinen ERP- oder project-Code mehr. Der Modulreiter entfällt, die Anwendung hat nur noch die Reiter **doku \| sys** (TA-N01). | MUSS |
| HL-102 | Die Kopplungen der Grundausstattung an erp und project werden gelöst (Liste unter der Tabelle). | MUSS |
| HL-103 | Die Versandaufträge für E-Mails (heute Tabelle `prj_mail_jobs` im project-Modul, ADR 0012) werden zu einer allgemeinen Warteschlange (`mail_jobs`) der Grundausstattung, ohne project-Bezüge. Der Worker-Dienst bleibt und versendet daraus Willkommens-Mail, Passwort-Mail und Versionshinweis mit Wiederholung (TA-M01–M05). *Umsetzung 0.1.0: nur der Versionshinweis läuft über die Warteschlange; Willkommens- und Passwort-Mail gehen weiter direkt, damit kein Passwort gespeichert wird (Abweichung in ADR 0015, Abschnitt c).* | MUSS |
| HL-104 | Rollen und Rechte enthalten nur doku- und sys-Rechte, Rollen nach Pflichtenheft §4.1. Die Rechte-Matrix unter Sys → Rollen und Rechte zeigt keine ERP- oder project-Rechte mehr. | MUSS |
| HL-105 | **Fachlich unverändert:** Alle doku-Funktionen aus Handbuch Teil A, B und D (Kapitel 1–12, 28–33) stehen im Ziel im selben Umfang zur Verfügung. Nachweis: Alle doku-bezogenen Backend- und Frontend-Tests der Quelle laufen im Ziel grün. | MUSS |
| HL-106 | Die Bezeichnungen in Oberfläche, Mails und PDFs lauten „VAMIREO.doku“ statt „VAMIREO“, z. B. „VAMIREO.doku wurde auf Version … aktualisiert“. | MUSS |
| HL-107 | Die Umgebungsvariablen behalten ihre Namen (`LH_*`), damit die Betriebsdokumentation übertragbar bleibt. Variablen, die nur ERP oder project betreffen, entfallen. | SOLL |

Die Kopplungen zu HL-102 (Stand 0.37.5):

| Stelle in der Quelle | Kopplung | Ziel |
|---|---|---|
| `accounts.py` | ERP-Gruppen und ERP-Lager eines Benutzers | entfällt |
| `mail/welcome.py` | sichtbare ERP-Lager in der Willkommens-Mail | entfällt |
| `worker.py`, `api/mail.py` | Versandaufträge von project | siehe HL-103 |
| `auth/directory_sync.py`, `api/directory.py`, `api/admin.py` | Freigabe von Projektaufgaben beim Deaktivieren und Löschen | entfällt |
| `models.py` | Import der ERP- und project-Modelle | entfällt |
| `main.py` | ERP- und project-Router | entfällt |

### 4.3 Datenbank

| Nr. | Anforderung | Stufe |
|---|---|---|
| HL-201 | **PostgreSQL 17** (TA §2.1). | MUSS |
| HL-202 | Eine neue Grundmigration `0001` erzeugt das doku-Schema auf dem Stand der Quelle 0.37.5, ohne `erp_*`- und `prj_*`-Tabellen und mit der Warteschlange nach HL-103. Weitere Schemaänderungen nur als Alembic-Migration mit Up und Down. | MUSS |
| HL-203 | Ein Test vergleicht die Spalten (Name, Typ, Nullbarkeit) aller übernommenen Tabellen im Ziel mit dem Schema der Quelle 0.37.5. Abweichungen sind nur dort zulässig, wo diese Anforderung sie verlangt. | MUSS |
| HL-204 | Kundennummern bleiben Text (`VARCHAR`, DB-001, CSV-002). Kennungen (UUID) bleiben unverändert. | MUSS |

### 4.4 Übernahme der Testdaten

Im doku-Bereich der Quelle liegen derzeit **ausschließlich Testdaten**. Sie werden vollständig in das Ziel übernommen.

> **Fassung 1.3 (Nr. 75):** Voraussichtlich startet das Ziel mit einer **leeren Datenbank**; die
> Übernahme entfällt dann (Variante A in Abschnitt 5). HL-301–308 sind umgesetzt und werden in der
> CI weiter geprüft, damit die Übernahme bei Bedarf möglich bleibt (Variante B).

Das Verfahren wird trotzdem so gebaut, dass es auch für personenbezogene Daten zulässig wäre:
- keine Inhalte in Logs,
- verschlüsselte Übergabe,
- Löschnachweis.

So bleibt es für spätere Fälle wiederverwendbar.

| Nr. | Anforderung | Stufe |
|---|---|---|
| HL-301 | Übernommen werden alle Tabellen aus 3.1 mit allen Zeilen, außer den Ausnahmen in HL-303 und HL-304, sowie die Dateien unter `/data/files/photos`, `/data/files/attachments`, `/data/files/signatures` und `/data/files/organization`. ERP-Dateien (Formulare, Belegarchiv) werden nicht übernommen. | MUSS |
| HL-302 | **Ausfuhr ohne Codeänderung an der Quelle:** Die Daten werden mit einem in `docs/INSTALLATION.md` dokumentierten Befehl ausgeführt: `pg_dump --data-only` mit fester Tabellenliste einschließlich `alembic_version` sowie ein Archiv der vier Dateiordner. Daraus entsteht eine Übergabedatei, verschlüsselt wie die Sicherungen (TA §3). | MUSS |
| HL-303 | Benutzer, Rollen und Rechte werden übernommen, damit Verfasser und Zuordnungen erhalten bleiben. Lokale Passwörter bleiben gültig (Hashes unverändert). AD-Konten gleichen sich beim nächsten Abgleich ab. ERP- und project-Rollen und -Rechte sowie **Anmeldesitzungen** (`auth_sessions`) werden nicht übernommen; nach der Umstellung meldet sich jeder neu an. | MUSS |
| HL-304 | Aus dem Audit-Protokoll werden alle Einträge übernommen, deren Aktion **nicht** mit `erp.` oder `project.` beginnt. Das Audit-Protokoll bleibt dabei nur anfügbar. | MUSS |
| HL-305 | Einspielen mit `scripts/import-from-vamireo` im Ziel: Das Skript prüft den Migrationsstand der Ausfuhr: Die Tabelle `alembic_version` ist Teil der Ausfuhr und muss auf `0042` stehen, also Quelle 0.37.5; jeder andere Stand braucht eine eigene Anpassung. Es bricht ab, wenn die Zieldatenbank bereits doku-Daten enthält, und spielt alles in **einer** Transaktion ein. | MUSS |
| HL-306 | Ein **Übernahmeprotokoll** zeigt nur Zeilenzahlen je Tabelle in Quelle und Ziel sowie Anzahl und Prüfsummen der Dateien. Abweichungen führen zum Abbruch. Es enthält keine Inhalte, Namen oder Kennungen (SEC-003). | MUSS |
| HL-307 | **Probelauf in der CI:** Die Quelle wird mit den Demodaten des Handbuchs (nur synthetische Daten) befüllt, ausgeführt und im Ziel eingespielt. Danach muss die Prüfung nach HL-306 bestehen und die doku-Abnahmetests müssen grün sein. | MUSS |
| HL-308 | Die Übergabedatei wird nach erfolgreicher Übernahme gelöscht; das Löschen wird im Übernahmeprotokoll vermerkt. | SOLL |

### 4.5 Grundausstattung nach TA

Was in der Quelle vorhanden ist (TA §16.1), wird übernommen. Folgende Lücken werden geschlossen:

| Nr. | Anforderung | TA | Stufe |
|---|---|---|---|
| HL-401 | Lokale Administration mit **nicht abschaltbarer Zwei-Faktor-Anmeldung** (TOTP) und 10 Wiederherstellungscodes, Skript `create-admin`, Passwortregeln nach TA §7.3. | TA-P01–P06, TA-OE-02 | MUSS |
| HL-402 | **Sys-Rechte nur für lokale Konten.** AD-Konten erhalten keine Sys-Rechte, die Sys-Administration hat keine fachlichen Rechte. | TA-OE-01, §7.1 | MUSS |
| HL-403 | **Windows-Anmeldung über Kerberos** (nur AES, ohne Sys-Rechte) für Terminalserver und Domänen-PCs. VAMIREO.doku wird auf dem Terminalserver genutzt (Nr. 71 c), daher **vor 1.0.0** Pflicht. | TA-SSO19–SSO27 | MUSS |
| HL-404 | Sys-Bereich in der **Pflichtgliederung** nach TA §5.1. Bisherige Einträge, z. B. Klienten und Gruppen sowie Kontakte und Kataloge, werden einsortiert; Fachliches bleibt im Reiter doku. | §5.1 | MUSS |
| HL-405 | **Links zu anderen VAMIREO-Anwendungen** in Sys → Einstellungen frei pflegbar, mindestens VAMIREO (erp, project) und VAMIREO.recruiting. | TA-Q01–Q04 | MUSS |
| HL-406 | **Info:** Software-Info aus `VERSION`, Changelog-Seite aus `CHANGELOG.md`. Zwei Handbücher als Markdown in der Anwendung, durchsuchbar, mit Inhaltsverzeichnis und Druckansicht: `docs/BENUTZERHANDBUCH.md` (heute Teil A und B) und `docs/ADMINISTRATION.md` (heute Teil D ohne Kapitel 34). Handbuchbilder und Bildunterschriften mit „(Demodaten)“ bleiben. Das bisherige PDF-Handbuch entfällt (TA-OE-06). | §9 | MUSS |
| HL-407 | **E-Mail:** Die vorhandene Mail-Funktion wird mit TA §8 abgeglichen. Lücken werden geschlossen: Vorlagen in Sys bearbeitbar, Versandprotokoll, Testmail, Mailpit in den Tests. | TA-M01–M09 | MUSS |
| HL-408 | **PWA** mit eigenem Namen „VAMIREO.doku“, eigenem Manifest und Service Worker. Die Offline-Schnelldokumentation (ADR 0007) bleibt wie in der Quelle erhalten (Nr. 71 c). | TA-W01–W05 | MUSS |
| HL-409 | **Navigationsfarbe:** Das bisherige doku-Grün (`#0d3d30` / `#155343`, Markierung `#3fd6a8`) wird die feste Farbe der Anwendung. Kontrast messen und in `ARCHITEKTUR.md` dokumentieren; Eintrag in TA §16.2 nachziehen. | TA-F01–F04 | MUSS |
| HL-410 | **Sicherheit:** CSP `default-src 'self'` und Sicherheits-Header im Proxy-Container, Uploads mit Typprüfung und ClamAV, Audit nur anfügbar, JSON-Logs ohne Inhalte. | §12 | MUSS |
| HL-411 | Test, dass **jeder Endpunkt** Authentifizierung und Autorisierung prüft (Default deny). | §7, TA-T02 | MUSS |
| HL-412 | **Mobile Endgeräte** wie in der Quelle (Nr. 71 c): Bedienung ab 360 px Breite ohne waagerechtes Scrollen, Navigation als Schublade, Bedienelemente auf Touch-Geräten mindestens 44 × 44 px. Nachweis mit E2E-Tests in Telefon- und Tablet-Größe, auch für die Offline-Schnelldokumentation. | TA-D02, TA-N04 | MUSS |
| HL-413 | **Mitteilungen per WhatsApp** (ADR 0006) werden mit übernommen (Nr. 71 d). Standard bleibt **aus**: ohne Konfiguration keine Verbindung nach außen (TECH-006). Die Anbindung war in der Quelle weder konfiguriert noch mit dem echten Dienst erprobt; Daten gehen dadurch nicht verloren. In der CI wird sie gegen einen simulierten Dienst getestet. Vor dem ersten Einschalten folgt eine Erprobung mit dem Konto der Einrichtung, deren Ablauf in `ADMINISTRATION.md` steht. | – | MUSS |

### 4.6 Betrieb hinter nginx unter eigener Domain

| Nr. | Anforderung | Stufe |
|---|---|---|
| HL-501 | Docker Compose mit eigenem Projektnamen `vamireo-doku` sowie eigenen Netzen und Volumes (TA-G01, TA-G04). Container: `proxy` (nginx mit der Oberfläche), `api`, `worker`, `db` (kein veröffentlichter Port), `clamav`, `stt`. Ausgehende Verbindungen (SMTP, AD, Kerberos, WhatsApp falls eingeschaltet) nur über ein eigenes egress-Netz. | MUSS |
| HL-502 | Genau **ein** veröffentlichter Port, standardmäßig nur an `127.0.0.1` gebunden und in `.env` änderbar. Er ist für den vorgeschalteten nginx der Einrichtung bestimmt. | MUSS |
| HL-503 | Der **vorgeschaltete nginx** beendet TLS und leitet an den Proxy-Container weiter. `docs/INSTALLATION.md` enthält eine geprüfte Beispielkonfiguration mit: `X-Forwarded-Proto`, `X-Forwarded-For` und `Host`; `client_max_body_size` passend zur Uploadgrenze (Anhänge, Fotos, Diktate); `proxy_read_timeout` passend zur Spracherkennung. Sicherheits-Header und HSTS setzt nur **eine** Stelle, damit sie nicht doppelt gesendet werden. | MUSS |
| HL-504 | Das Backend wertet weitergeleitete Header nur von konfigurierten Proxy-Adressen aus (`LH_TRUSTED_PROXIES`). Begrenzung der Anmeldeversuche und Audit sehen die echte Client-Adresse. Heute steht in der Quelle `--forwarded-allow-ips=*`; das wird ersetzt. | MUSS |
| HL-505 | Die Adresse der Anwendung ist **anpassbar** und steht nur in `LH_PUBLIC_URL`. Im Echtbetrieb lautet sie `https://doku.vamireo.meine-lebenshilfe.cloud` (Nr. 71 a). Davon hängen ab: Links in Mails, die erlaubte Herkunft für Anfragen, PWA und Kerberos. Code und Images enthalten keine fest eingetragene Domain. `INSTALLATION.md` beschreibt, was bei einem Wechsel der Domain zu tun ist: Zertifikat, SPN und Keytab, App neu installieren. Cookies sind `Secure`, `HttpOnly`, `SameSite=Strict` und ohne `Domain`-Attribut, also nur für die eigene Domain gültig. | MUSS |
| HL-506 | Für Kerberos werden in `docs/INSTALLATION.md` beschrieben: SPN `HTTP/<domain>`, Keytab (nur lesbar eingebunden), DNS als A-Record (kein CNAME). | MUSS |
| HL-507 | Skripte `install`, `update`, `backup`, `restore`, `uninstall` und `create-admin` unter `scripts/` (TA-B01–B08). Secrets werden bei der Installation erzeugt. Sicherungen sind verschlüsselt und schließen die Datenbank und das Datei-Volume ein; die Wiederherstellung wird in der CI geprüft. | MUSS |
| HL-508 | Das Ziel läuft parallel zur Quelle auf demselben Host, ohne Konflikte bei Namen, Ports und Volumes (TA-G04). | MUSS |
| HL-509 | Images sind reproduzierbar gebaut. Keine CDNs, keine Webfonts von außen, keine Telemetrie (TA-G02, TECH-006). | MUSS |

### 4.7 Qualität und CI

| Nr. | Anforderung | Stufe |
|---|---|---|
| HL-601 | GitHub Actions: Lint, Backend- und Frontend-Tests, Build, Migration Up/Down auf PostgreSQL 17, Probelauf der Übernahme (HL-307), Prüfung von Sicherung und Wiederherstellung (HL-507), **Trivy**, **Playwright mit axe** (TA §13). | MUSS |
| HL-602 | Die doku-Abnahmetests aus Pflichtenheft §13 laufen im Ziel und sind im Testreport nachgewiesen (ehrlicher Testreport, TA §13). | MUSS |
| HL-603 | Ziel ist WCAG 2.2 AA; axe meldet in den E2E-Tests keine schweren Verstöße. | MUSS |

### 4.8 Abweichungen von TA §2.1

| Nr. | Abweichung | Begründung | Stufe |
|---|---|---|---|
| HL-801 | React 18 statt 19, Datenabruf ohne TanStack Query, eigene Jobtabelle mit Worker statt Celery und Redis, innere Backend-Paketstruktur wie in der Quelle. | Herauslösung ohne Neubau. Die Angleichung wird im `ENTWICKLUNGSPLAN.md` als eigene Versionen nach 1.0.0 eingeplant. | ADR im Ziel, MUSS |

## 5. Umstellung

| Nr. | Anforderung | Stufe |
|---|---|---|
| HL-701 | Ablauf der Umstellung (Liste unter der Tabelle), als Checkliste in `docs/INSTALLATION.md`. | MUSS |
| HL-702 | **ERP und project bleiben unangetastet.** Bei der Umstellung wird doku in der Quelle **ohne neue Version** gesperrt: Allen Benutzern werden die doku-Rollen entzogen. Vorher wird geprüft, dass danach kein doku-Zugriff mehr besteht. So ändert sich an der Instanz, auf der der ERP-Pilot läuft, kein Code (Nr. 71 b). Das Entfernen von Reitern, Endpunkten und Rechten von doku und das Löschen der doku-Daten mit Löschnachweis folgen in einer eigenen Version der Quelle **nach dem ERP-Pilot**. Es sind nur Testdaten, deshalb ist der Aufschub unkritisch. Tabellen und Funktionen von ERP und project sowie die gemeinsame Benutzer-, AD- und sys-Verwaltung bleiben dabei unverändert. **Achtung Fachbereiche:** Das Recht „Fachbereiche pflegen“ hat heute nur die Organisationsadministration, also eine doku-Rolle. Die Fachbereiche werden aber auch von ERP-Standorten genutzt. Sie müssen deshalb vor der Sperre fertig gepflegt sein. Spätere Änderungen in der Quelle brauchen bis zur Folgeversion die vorübergehende Vergabe dieser Rolle an eine Person aus der Administration. | MUSS |
| HL-703 | Nach der Abschaltung verweist der bisherige doku-Reiter der Quelle nicht mehr auf die alte Funktion. Statt dessen kann die Quelle über die Links zu anderen Anwendungen auf die neue Adresse verweisen. | SOLL |

Ablauf der Umstellung zu HL-701. Seit Fassung 1.3 gibt es zwei Varianten; **vorgesehen ist
Variante A** (Nr. 75).

Variante A – Inbetriebnahme mit leerer Datenbank:
1. Das Ziel ist installiert und mit Demodaten abgenommen (Abschnitt 6), danach leer neu installiert.
2. Erstes Administratorkonto, Grundeinrichtung (Organisation, Anbindungen, Rollen und Rechte), Konten, Fachbereiche, Gruppen und Klienten werden im Ziel neu angelegt.
3. Das Ende der doku-Nutzung in der Quelle wird angekündigt. Noch nicht gesendete Offline-Einträge in der Quelle sind Pilotdaten und ziehen nicht mit um.
4. Freigabe durch die Projektleitung nach der Prüfung der Inbetriebnahme.
5. Die Anwender installieren die App unter der neuen Adresse und melden sich an.
6. Sperre von doku in der Quelle durch Entzug der doku-Rollen, geprüft mit `scripts/check-vamireo-sperre` (HL-702); Entfernen und Löschen der Pilotdaten in der Quelle nach dem ERP-Pilot.

Variante B – Übernahme der Testdaten (bisheriger Ablauf):
1. Das Ziel ist installiert und mit Demodaten abgenommen (Abschnitt 6).
2. Alle Geräte, die die Offline-Schnelldokumentation nutzen, übertragen ihre noch nicht gesendeten Einträge an die Quelle. Der Offline-Speicher gehört zur alten Adresse und zieht nicht mit um.
3. In der Quelle wird doku auf „nur lesen“ gestellt oder die Nutzung angekündigt beendet.
4. Ausfuhr nach HL-302, Einspielen nach HL-305, Protokoll nach HL-306.
5. Stichprobe durch die Projektleitung im Ziel, danach Freigabe.
6. Die Anwender installieren die App unter der neuen Adresse und melden sich neu an.
7. Sperre von doku in der Quelle wie in Variante A Schritt 6.

Zu HL-703: VAMIREO blendet den doku-Reiter aus, sobald ein Konto keine doku-Rolle mehr hat. Die
Sperre nach HL-702 erfüllt damit den ersten Teil. Links zu anderen Anwendungen gibt es in
VAMIREO 0.37.5 nicht; der Verweis auf die neue Adresse erfolgt bis zur Folgeversion der Quelle
durch Ankündigung an die Anwender.

## 6. Abnahme

Das Ziel ist abgenommen, wenn alle vier Punkte erfüllt sind:
1. Alle MUSS-Anforderungen dieses Dokuments sind erfüllt und im Testreport nachgewiesen.
2. Die Checkliste Grundausstattung (TA §15) ist vollständig abgehakt, einschließlich Kerberos.
3. Das Übernahmeprotokoll (HL-306) aus dem Probelauf zeigt keine Abweichung; bei Variante B auch das aus der echten Übernahme.
4. Die Projektleitung hat die Inbetriebnahme freigegeben (Variante A Schritt 4) bzw. die Stichprobe bestätigt (Variante B Schritt 5).

Das Abnahmeprotokoll mit allen Punkten steht in [`ABNAHME.md`](ABNAHME.md).

## 7. Arbeitspakete und Versionen

Die Aufwände sind grobe Schätzungen in Arbeitstagen (AT). Sie werden im `ENTWICKLUNGSPLAN.md` fortgeschrieben.

| Version | Inhalt | Anforderungen | Aufwand |
|---|---|---|---|
| 0.1.0 | Lauffähiges Ziel: Code herausgelöst, Kopplungen gelöst, Grundmigration, PostgreSQL 17, Compose mit Proxy-Container, Betrieb hinter nginx, CI-Grundgerüst | HL-001–007, 101–107, 201–204, 501–506, 508, 509 | 8–12 AT |
| 0.2.0 | Übernahme der Testdaten mit Probelauf in der CI; Skripte für Betrieb, Sicherung und Wiederherstellung | HL-301–308, 507 | 4–6 AT |
| 0.3.0 | Zwei-Faktor für die Administration, Sys-Rechte nur lokal, Sys-Pflichtgliederung, Links zu anderen Anwendungen, Navigationsfarbe | HL-401, 402, 404, 405, 409 | 4–6 AT |
| 0.4.0 | Handbücher in der Anwendung, E-Mail nach TA §8, PWA-Name, mobile Endgeräte, WhatsApp-Anbindung mit Test, Sicherheits-Header, Endpunkt-Test, E2E mit axe, Trivy, Dokumente nach TA §13.2 | HL-406–408, 410–413, 601–603 | 5–8 AT |
| 0.5.0 | Windows-Anmeldung über Kerberos | HL-403 | 3–5 AT |
| 1.0.0 | Umstellung und Echtbetrieb vor dem ERP-Pilot; Sperre von doku in der Quelle (Entfernen dort nach dem Pilot) | HL-701–703 | 1–3 AT |

Gesamt: **ca. 25–40 Arbeitstage.**

**Zeitplan (Nr. 71 b):** Die Umstellung soll vor dem ERP-Pilot stattfinden, weil der Pilot auf der bisherigen Instanz weiterläuft. Kerberos (0.5.0) gehört wegen des Terminalservers vor 1.0.0 (Nr. 71 c). Der Pilot kann deshalb erst nach 1.0.0 von VAMIREO.doku beginnen, wenn die Reihenfolge streng gelten soll.

Muss der Pilot früher starten, ist auch eine Umstellung während des Pilots möglich. Dann berührt sie die Quelle nur durch den Entzug der doku-Rollen (HL-702): kein neuer Code und keine Ausfallzeit für ERP.

## 8. Entscheidungen und offene Punkte

Die Entscheidungen stehen als **Nr. 71** in `docs/offene-fragen.md` der Quelle. Nach dem Aufbau des Ziels ziehen sie in dessen `OFFENE_ENTSCHEIDUNGEN.md` um.

| Punkt | Frage | Entscheidung (12.12.2026, Projektleitung) |
|---|---|---|
| (a) | Domain | `doku.vamireo.meine-lebenshilfe.cloud`, muss anpassbar bleiben (HL-505). |
| (b) | Zeitpunkt der Umstellung | **Vor dem ERP-Pilot**, der auf der bisherigen Instanz weiterläuft (HL-702, Abschnitt 7). |
| (c) | Terminalserver und mobile Geräte | Ja, VAMIREO.doku wird auf dem Terminalserver genutzt: Kerberos vor 1.0.0 (HL-403). Außerdem auf mobilen Geräten mit den Eigenschaften der Quelle: Offline-Schnelldokumentation und Anpassung an mobile Displays (HL-408, HL-412). |
| (d) | WhatsApp-Mitteilungen | Ja, die Anbindung kommt wieder mit (HL-413). Sie ist derzeit weder konfiguriert noch erprobt; es gehen keine Daten verloren. |
| (e) | Host und Ausstattung | Der Host der Einrichtung hat ausreichend Kapazität, auch für die lokale Spracherkennung der Diktierfunktion. Die Mindestausstattung steht in `INSTALLATION.md` Abschnitt 1. |

Damit sind alle Punkte von Nr. 71 entschieden.

Nachtrag (Fassung 1.3): **Nr. 75** – voraussichtlich Start mit leerer Datenbank, keine Übernahme
(Variante A in Abschnitt 5); die Übernahme bleibt möglich. Vorläufig entschieden am 13.12.2026,
endgültig mit der Inbetriebnahme.

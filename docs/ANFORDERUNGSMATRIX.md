# Anforderungsmatrix

Stand: VAMIREO.doku 1.0.0 (15.12.2026). Erzeugt am 12.12.2026 aus dem Quelltext der Tests, seitdem je Version von Hand ergänzt.

Die Matrix ordnet jeder Anforderung die Testdateien zu, die ihre Kennung nennen (im Testnamen,
Docstring oder Kommentar). Durchsucht werden `backend/tests/**/*.py` und
`frontend/src/**/*.test.ts(x)`.

**Bitte beachten:**
- „noch ohne Test“ heißt: **kein Test nennt diese Kennung**. Es kann Tests geben, die die
  Anforderung prüfen, ohne die Kennung zu nennen; diese sind hier nicht erfasst. Solche Tests
  sollen nach und nach mit der Kennung versehen werden (CLAUDE.md).
- Eine Nennung im Test sagt nicht, dass die Anforderung vollständig abgedeckt ist.
- Prüfungen außerhalb von Testdateien (z. B. Schritte in `.github/workflows/ci.yml`) und manuelle
  Prüfungen stehen nicht in der Matrix, sondern im [`TESTREPORT.md`](TESTREPORT.md).

Neu erzeugen (Überblick, welche Kennung wie oft vorkommt):

```bash
grep -rhoE "\b(AT-[0-9]{2}|HL-[0-9]{3}|[A-Z]{2,4}-[0-9]{3})\b" backend/tests frontend/src \
  --include=*.py --include=*.test.ts --include=*.test.tsx | sort | uniq -c
```

## Übersicht

| Gruppe | mit Test | gesamt |
|---|---:|---:|
| Pflichtenheft-Anforderungen | 43 | 83 |
| Abnahmetests (Pflichtenheft §13) | 17 | 20 |
| Anforderungen der Herauslösung (HL) ¹ | 16 | 54 |

¹ Ohne HL-801: Diese Anforderung ist eine begründete Abweichung (ADR 0015) und wird nicht getestet.

## 1. Pflichtenheft

Kennungen und Stufen aus [`PFLICHTENHEFT.md`](PFLICHTENHEFT.md); die Kurzfassung ist der Anfang
des Anforderungstextes.

| Kennung | Stufe | Anforderung (Anfang) | Testdateien |
|---|---|---|---|
| AUTH-001 | MUSS | Jeder API-Endpunkt und jeder Dateidownload prüft Authentifizierung und … | `backend/tests/test_klientenstamm.py`<br>`backend/tests/test_permissions.py`<br>`backend/tests/test_profile.py`<br>`backend/tests/test_willkommensmail.py` |
| AUTH-002 | MUSS | Ein Mitarbeiter darf einen Klienten bearbeiten, wenn eine aktive direkte … | `backend/tests/test_access.py`<br>`backend/tests/test_client_overview.py`<br>`backend/tests/test_klientenstamm.py` |
| AUTH-003 | MUSS | Ein Klient kann mehreren Gruppen und mehreren Mitarbeitern, ein Mitarbeiter … | `backend/tests/test_access.py` |
| AUTH-004 | MUSS | AD-/LDAP-Benutzer können sich gegen das unternehmensinterne Verzeichnis … | `backend/tests/test_ad_anmeldung.py` |
| AUTH-005 | MUSS | Mitarbeiter können ohne AD-Konto lokal angelegt werden. Passwörter lokaler … | `backend/tests/test_auth.py` |
| AUTH-006 | MUSS | Nur Benutzer mit explizit autorisierter AD-Administrationsgruppe dürfen … | `backend/tests/test_ad_anmeldung.py`<br>`backend/tests/test_admin.py`<br>`backend/tests/test_cli.py` |
| AUTH-007 | MUSS | AD-Gruppen werden auf Anwendungsrollen bzw. Bereiche gemappt. Bei … | `backend/tests/test_ad_anmeldung.py`<br>`backend/tests/test_auth.py` |
| AUTH-008 | MUSS | Sessions mit sicheren, HttpOnly-, Secure- und SameSite-Cookies (oder … | `backend/tests/test_auth.py`<br>`backend/tests/test_profile.py` |
| AUTH-009 | MUSS | Organisatorische und technische Admin-Rechte dürfen getrennt vergeben werden; … | `backend/tests/test_ad_anmeldung.py`<br>`backend/tests/test_admin.py`<br>`backend/tests/test_permissions.py`<br>`backend/tests/test_willkommensmail.py` |
| AUTH-010 | MUSS | Berechtigungen gelten identisch für Listen, Suche, Detailansicht, Export, … | `backend/tests/test_access.py`<br>`backend/tests/test_admin_clients.py`<br>`backend/tests/test_client_overview.py`<br>`backend/tests/test_signatures.py` |
| KL-001 | MUSS | Klientenstammdaten umfassen mindestens: interne UUID, Kundennummer als Text, … | `backend/tests/test_admin_clients.py`<br>`backend/tests/test_klientenstamm.py` |
| KL-002 | MUSS | Klienten besitzen ein optionales Profilfoto. Das Bild wird serverseitig auf … | `backend/tests/test_admin_clients.py` |
| KL-003 | MUSS | Klienten besitzen eine eigene Übersicht mit Stammdaten, Gruppen, zugeordneten … | `backend/tests/test_admin_clients.py`<br>`backend/tests/test_client_record.py` |
| KL-004 | MUSS | Klienten können archiviert, aber bei vorhandenen Fachdatensätzen nicht … | `backend/tests/test_admin_clients.py` |
| KL-005 | SOLL | Optional erweiterbare, fachlich freizugebende Felder: Besonderheiten, … | `backend/tests/test_client_record.py` |
| GR-001 | MUSS | Fachbereiche, Gruppen und Zuordnungen können verwaltet werden; Mitarbeitende … | noch ohne Test |
| GR-002 | MUSS | Inaktive Gruppen und Zuordnungen bleiben historisch nachvollziehbar; neue … | `backend/tests/test_admin.py` |
| MA-001 | MUSS | Mitarbeiterprofile mit Name, Kennung, Status, Authentifizierungsart (AD/lokal), … | `backend/tests/test_ad_anmeldung.py` |
| CSV-001 | MUSS | CSV-Dateien mit mindestens den Spalten … | `backend/tests/test_csv_parser.py`<br>`backend/tests/test_klientenstamm.py` |
| CSV-002 | MUSS | Die Kundennummer ist der unveränderliche Fremdschlüssel des führenden Systems. … | `backend/tests/test_csv_parser.py`<br>`backend/tests/test_klientenstamm.py` |
| CSV-003 | MUSS | Ist die Kundennummer unbekannt, wird nach Validierung neu angelegt. Ist sie … | `backend/tests/test_import.py` |
| CSV-004 | MUSS | Beispiel: Bestehender Datensatz 0815;Monika;Meyer;... wird mit … | `backend/tests/test_import.py` |
| CSV-005 | MUSS | Vor dem Import: Mapping-/Validierungsvorschau, Anzahl „neu“, „geändert“, … | `backend/tests/test_import.py` |
| CSV-006 | MUSS | Dubletten derselben Kundennummer innerhalb einer Datei, ungültige Datumswerte … | `backend/tests/test_csv_parser.py`<br>`frontend/src/components/admin/CsvImport.test.tsx` |
| CSV-007 | MUSS | Leere CSV-Felder überschreiben standardmäßig keine bestehenden Werte; ein … | `backend/tests/test_klientenstamm.py` |
| CSV-008 | MUSS | Ein identischer Wiederholungsimport ist idempotent: keine unnötigen DB-Updates, … | noch ohne Test |
| CSV-009 | MUSS | Import und Export sind auf berechtigte Rollen beschränkt. … | `backend/tests/test_admin_clients.py`<br>`backend/tests/test_import.py` |
| DOK-001 | MUSS | Für jeden berechtigten Klienten kann eine Betreuungsdokumentation angelegt … | `backend/tests/test_care_and_pdf.py`<br>`backend/tests/test_documentation.py` |
| DOK-002 | MUSS | Dokumentationstypen sind getrennt und fachlich eindeutig: … | noch ohne Test |
| DOK-003 | MUSS | Eine Schnelldokumentation kann mit minimalem Text und Klientenzuordnung als … | noch ohne Test |
| DOK-004 | MUSS | Eine Gruppendokumentation erfasst eine Maßnahme oder Beobachtung für mehrere … | `backend/tests/test_documentation.py` |
| DOK-005 | MUSS | Maßnahmennachweise dokumentieren z. B. Unterweisungen/Belehrungen in einer … | noch ohne Test |
| DOK-006 | MUSS | Entwürfe können von Berechtigten gespeichert, weiterbearbeitet oder verworfen … | `backend/tests/test_signatures.py` |
| DOK-007 | MUSS | Statusmodell mindestens Entwurf → Finalisiert → (ggf.) Korrigiert/Nachtrag; für … | noch ohne Test |
| DOK-008 | MUSS | Erfassungszeit (Serverzeit) und fachliches Leistungsdatum sind gesondert … | `backend/tests/test_documentation.py` |
| DOK-009 | MUSS | Dokumentationseinträge können kategorisiert und nach Klient, Gruppe, Zeitraum, … | noch ohne Test |
| DOK-010 | MUSS | Gleichzeitige Bearbeitung wird geschützt, z. B. durch optimistisches Locking … | `backend/tests/test_admin_clients.py`<br>`backend/tests/test_documentation.py` |
| DOK-011 | MUSS | Anhänge und digital gezeichnete Unterschriften können sowohl einer Einzel- als … | noch ohne Test |
| DOK-012 | SOLL | Strukturierte Einträge für Arztbesuche, aufgewendete Betreuungszeit, … | noch ohne Test |
| SIG-001 | MUSS | Mitarbeiter und Klienten können ihre Unterschrift auf Smartphone/Tablet per … | `backend/tests/test_signatures.py` |
| SIG-002 | MUSS | Für jede Unterschrift werden Signierende Person/Rolle, betroffener … | noch ohne Test |
| SIG-003 | MUSS | Unterschriften werden pro betroffenen Klienten bzw. Mitarbeiter gespeichert. … | `backend/tests/test_signatures.py` |
| SIG-004 | MUSS | Nach Signatur darf der bestätigte Inhalt nicht unbemerkt verändert werden. … | `backend/tests/test_signatures.py` |
| SIG-005 | MUSS | Das System bezeichnet diese Funktion als „elektronisch erfasste … | `backend/tests/test_signatures.py` |
| DAT-001 | MUSS | Geschützter Upload von mindestens PDF, DOCX, XLSX, JPG und PNG für … | `backend/tests/test_attachments.py`<br>`backend/tests/test_client_record.py` |
| DAT-002 | MUSS | Der Upload prüft tatsächlich erkannten Dateityp, MIME, Größe, Dateinamen und … | `backend/tests/test_config.py` |
| DAT-003 | MUSS | Jedes Dokument besitzt Dateiname, Dateityp, Größe, Prüfsumme, Ersteller, … | noch ohne Test |
| DAT-004 | MUSS | Fachlich passende Berichte als PDF: Einzelbericht, Verlauf je Klient, … | `backend/tests/test_care_and_pdf.py`<br>`backend/tests/test_client_report.py` |
| DAT-005 | MUSS | Export, Druck und Massendownload erfordern gesonderte Berechtigungsprüfung, … | `backend/tests/test_client_report.py` |
| DAT-006 | SOLL | Export aus berechtigten Suchergebnissen als datensparsame CSV/PDF-Liste, … | noch ohne Test |
| AUF-001 | SOLL | Persönliche und gruppenbezogene Aufgaben mit Titel, Fälligkeit, Zuständigkeit, … | noch ohne Test |
| LEI-001 | SOLL | Katalog abrechenbarer/nicht abrechenbarer Tätigkeiten; erfasste Dauer, … | noch ohne Test |
| TER-001 | SOLL | Termine und Arztbesuchsnotizen als strukturiertes Dokumentationselement. Ohne … | noch ohne Test |
| ZIE-001 | SOLL | Betreuungsziele, Verlauf, Maßnahmen, Evaluationstermine und nachvollziehbare … | noch ohne Test |
| SPR-001 | KANN | Spracheingabe vorzugsweise über lokalen/on-premises Dienst, erst nach … | noch ohne Test |
| KI-001 | KANN | On-Premises-Zusammenfassungen aus bereits autorisierten Dokumentationen; kein … | noch ohne Test |
| INT-001 | KANN | Spätere versionierte, dokumentierte REST-/Dateischnittstelle zu ERP- oder … | noch ohne Test |
| OFF-001 | KANN | Offline-Modus erst nach eigenständigem Sicherheitskonzept für lokale … | noch ohne Test |
| UI-001 | MUSS | Responsive Webanwendung für aktuelle Desktop-, Tablet- und Smartphone-Browser; … | noch ohne Test |
| UI-002 | MUSS | Lebenshilfe-Corporate-Design mit Grundfarbe #0069B4, zurückhaltenden … | noch ohne Test |
| UI-003 | MUSS | Startseite mit „Meine Klienten“, „Neue Dokumentation“, „Offene Entwürfe“ und … | `frontend/src/App.test.tsx` |
| UI-004 | MUSS | Verständliche deutsche Bezeichnungen, gut sichtbare … | noch ohne Test |
| UI-005 | SOLL | Konfigurierbare Schnelleingaben/Textbausteine ohne Übernahme personenbezogener … | noch ohne Test |
| DB-001 | MUSS | PostgreSQL mit Migrationen und referenzieller Integrität. Keine Logik, die … | `backend/tests/test_admin.py`<br>`backend/tests/test_grundschema.py` |
| DB-002 | MUSS | Zeitangaben intern als UTC mit Zeitzonenbezug speichern; Anzeige in … | noch ohne Test |
| TECH-001 | MUSS | Webanwendung mit sauber getrenntem Frontend, Backend-API und Datenbank. … | noch ohne Test |
| TECH-002 | MUSS | Lokales Deployment über docker compose auf einer Linux-VM (beispielsweise unter … | noch ohne Test |
| TECH-003 | MUSS | HTTPS über geeigneten lokalen Reverse Proxy, gesicherte Secrets außerhalb des … | noch ohne Test |
| TECH-004 | MUSS | Datenbank-Backups und Dateianhänge/Signaturen/Schlüssel/konfigurationsrelevante … | noch ohne Test |
| TECH-005 | MUSS | Versionierte Datenbankmigrationen, Update-/Rollback-Anleitung, … | noch ohne Test |
| TECH-006 | MUSS | Keine Pflichtverbindung zu externen Diensten für den Standardbetrieb. … | `backend/tests/test_mail.py` |
| TECH-007 | MUSS | OpenAPI-Dokumentation für eigene API, modulare Domänenschichten, testbare … | noch ohne Test |
| SEC-001 | MUSS | Personenbezogene und potenziell besonders schutzbedürftige Daten werden nach … | noch ohne Test |
| SEC-002 | MUSS | Schutz gegen OWASP-typische Risiken: IDOR/Broken Access Control, SQL-Injection, … | noch ohne Test |
| SEC-003 | MUSS | Keine fachlichen Inhaltsdaten, Klartext-Passwörter, Signaturbilder oder … | `backend/tests/test_auth.py`<br>`backend/tests/test_csv_parser.py`<br>`backend/tests/test_klientenstamm.py`<br>`backend/tests/test_logging.py`<br>`backend/tests/test_mail.py`<br>`backend/tests/test_messages.py`<br>`backend/tests/test_profile.py`<br>`backend/tests/test_speech.py`<br>`backend/tests/test_willkommensmail.py` |
| SEC-004 | MUSS | Verschlüsselung bei Übertragung; Schutz der Daten im Ruhezustand durch … | noch ohne Test |
| SEC-005 | MUSS | Definierte Lösch-, Sperr-, Berichtigungs- und Auskunftsprozesse; gesetzliche … | noch ohne Test |
| SEC-006 | MUSS | Vor Produktivfreigabe: Risikoanalyse, Prüfung einer erforderlichen … | noch ohne Test |
| NFR-001 | MUSS | Bei typischer Pilotlast von 50 gleichzeitig angemeldeten Nutzern und 10.000 … | `backend/tests/test_lasttest.py`, `backend/tests/test_parallelitaet.py`; Lasttest `tools/lasttest.py` (Ergebnis im Testreport 1.0.0) |
| NFR-002 | MUSS | Fehler beim Speichern werden verständlich angezeigt und führen weder zu stiller … | noch ohne Test |
| NFR-003 | MUSS | Automatisierte Tests: Unit-Tests für Import und Fachlogik, Integrationstests … | noch ohne Test |
| NFR-004 | MUSS | Administrationsdokumentation, Betriebshandbuch, Datenmodell, API-Dokumentation … | noch ohne Test |
| NFR-005 | SOLL | RPO-Ziel 24 Stunden und RTO-Ziel 4 Stunden als Planungsannahmen; erst nach … | noch ohne Test |

## 2. Abnahmetests (Pflichtenheft §13)

HL-602 verlangt, dass die doku-Abnahmetests im Ziel laufen und im Testreport nachgewiesen sind.

| Kennung | Abnahmetest | Testdateien |
|---|---|---|
| AT-01 | Gruppenrechte | `backend/tests/test_access.py`<br>`backend/tests/test_documentation.py` |
| AT-02 | Direkte Zuordnung | `backend/tests/test_access.py` |
| AT-03 | LDAP-Berechtigung | `backend/tests/test_ad_anmeldung.py`<br>`backend/tests/test_admin.py`<br>`frontend/src/components/admin/AdminDirectory.test.tsx`<br>`backend/tests/test_kerberos.py` |
| AT-04 | Lokalkonto | `backend/tests/test_auth.py` |
| AT-05 | CSV-Neuanlage | `backend/tests/test_csv_parser.py`<br>`backend/tests/test_import.py` |
| AT-06 | CSV-Namensänderung | `backend/tests/test_import.py` |
| AT-07 | CSV-Idempotenz | `backend/tests/test_import.py` |
| AT-08 | CSV-Fehler | `backend/tests/test_csv_parser.py`<br>`backend/tests/test_import.py` |
| AT-09 | Schnelldokumentation | `backend/tests/test_documentation.py` |
| AT-10 | Gruppenmaßnahme | `backend/tests/test_documentation.py` |
| AT-11 | Unterschriften | `backend/tests/test_signatures.py` |
| AT-12 | Mehrfachrechte | `backend/tests/test_access.py` |
| AT-13 | Uploadschutz | `backend/tests/test_admin_clients.py`<br>`backend/tests/test_attachments.py` |
| AT-14 | PDF-Ausgabe | `backend/tests/test_care_and_pdf.py` |
| AT-15 | Schreibkonflikt | `backend/tests/test_documentation.py` |
| AT-16 | Logging | `backend/tests/test_auth.py`<br>`backend/tests/test_documentation.py`<br>`backend/tests/test_logging.py` |
| AT-17 | Backup/Restore | – (CI-Job `probelauf`) ³ |
| AT-18 | Mobil | noch ohne Test |
| AT-19 | Deployment | noch ohne Test |
| AT-20 | Sicherheit | `backend/tests/test_access.py`<br>`backend/tests/test_documentation.py`<br>`backend/tests/test_kerberos.py` |

Anmerkungen:
- AT-17 (Sicherung und Wiederherstellung) prüft seit 0.2.0 der CI-Job `probelauf` mit den Skripten
  `backup` und `restore`, nicht eine Testdatei (³).
- AT-18 (mobile Ansichten) prüfen seit 0.4.0 die E2E-Tests `e2e/browser/tests/mobil.spec.ts` und
  `offline.spec.ts` (Telefon 360 px, Tablet 768 px; HL-412, HL-601).
- AT-19 (Deployment) prüft die CI über einen Start mit Docker Compose und den Healthcheck,
  nicht über eine Testdatei.

## 3. Herauslösung (HL)

Kennungen aus [`ANFORDERUNG_HERAUSLOESUNG.md`](ANFORDERUNG_HERAUSLOESUNG.md); Version laut
[`ENTWICKLUNGSPLAN.md`](ENTWICKLUNGSPLAN.md). Viele HL-Anforderungen betreffen Dokumente,
Compose-Dateien oder die CI und werden nicht durch eine Testdatei nachgewiesen.

| Kennung | Stufe | Version | Anforderung (Anfang) | Testdateien |
|---|---|---|---|---|
| HL-001 | MUSS | 0.1.0 | Oberste Ordnerstruktur nach TA §14 (backend/, frontend/, e2e/, … | noch ohne Test |
| HL-002 | MUSS | 0.1.0 | Der Code wird mit einem Herkunftsvermerk übernommen: Quelle, Version … | noch ohne Test |
| HL-003 | MUSS | 0.1.0 | Eigene Versionszählung mit der Datei VERSION als einziger Quelle und … | `backend/tests/test_health.py`<br>`backend/tests/test_mail.py` |
| HL-004 | MUSS | 0.1.0 | Lizenz GPL-3.0-or-later, © Thomas Warnecke (TA-G11); LICENSE ist … | noch ohne Test |
| HL-005 | MUSS | 0.1.0 | CLAUDE.md wird aus der Quelle übernommen und auf doku zugeschnitten. … | noch ohne Test |
| HL-006 | MUSS | 0.1.0 | Die Dokumente nach TA §13.2 liegen vor (Zuordnung siehe unter der … | noch ohne Test |
| HL-007 | MUSS | 0.1.0 | Änderungen nur per Pull Request mit grüner CI; Releases als Tag … | noch ohne Test |
| HL-101 | MUSS | 0.1.0 | Backend, Oberfläche, Tests und Werkzeuge … | `frontend/src/navigation.test.tsx` |
| HL-102 | MUSS | 0.1.0 | Die Kopplungen der Grundausstattung an erp und project werden gelöst … | noch ohne Test |
| HL-103 | MUSS | 0.1.0 | Die Versandaufträge für E-Mails (heute Tabelle prj_mail_jobs im … | `backend/tests/test_grundschema.py`<br>`backend/tests/test_mail.py` |
| HL-104 | MUSS | 0.1.0 | Rollen und Rechte enthalten nur doku- und sys-Rechte, Rollen nach … | noch ohne Test |
| HL-105 | MUSS | 0.1.0 | Fachlich unverändert: Alle doku-Funktionen aus Handbuch Teil A, B und … | noch ohne Test |
| HL-106 | MUSS | 0.1.0 | Die Bezeichnungen in Oberfläche, Mails und PDFs lauten „VAMIREO.doku“ … | noch ohne Test |
| HL-107 | SOLL | 0.1.0 | Die Umgebungsvariablen behalten ihre Namen (LH_*), damit die … | noch ohne Test |
| HL-201 | MUSS | 0.1.0 | PostgreSQL 17 (TA §2.1). | `backend/tests/test_grundschema.py` |
| HL-202 | MUSS | 0.1.0 | Eine neue Grundmigration 0001 erzeugt das doku-Schema auf dem Stand … | `backend/tests/test_grundschema.py` |
| HL-203 | MUSS | 0.1.0 | Ein Test vergleicht die Spalten (Name, Typ, Nullbarkeit) aller … | `backend/tests/test_grundschema.py` |
| HL-204 | MUSS | 0.1.0 | Kundennummern bleiben Text (VARCHAR, DB-001, CSV-002). Kennungen … | `backend/tests/test_grundschema.py` |
| HL-301 | MUSS | 0.2.0 | Übernommen werden alle Tabellen aus 3.1 mit allen Zeilen, außer den … | `backend/tests/test_uebernahme.py` |
| HL-302 | MUSS | 0.2.0 | Ausfuhr ohne Codeänderung an der Quelle: Die Daten werden mit einem … | `backend/tests/test_uebernahme.py` |
| HL-303 | MUSS | 0.2.0 | Benutzer, Rollen und Rechte werden übernommen, damit Verfasser und … | `backend/tests/test_uebernahme.py` |
| HL-304 | MUSS | 0.2.0 | Aus dem Audit-Protokoll werden alle Einträge übernommen, deren Aktion … | `backend/tests/test_uebernahme.py` |
| HL-305 | MUSS | 0.2.0 | Einspielen mit scripts/import-from-vamireo im Ziel: Das Skript prüft … | `backend/tests/test_uebernahme.py` |
| HL-306 | MUSS | 0.2.0 | Ein Übernahmeprotokoll zeigt nur Zeilenzahlen je Tabelle in Quelle … | `backend/tests/test_uebernahme.py` |
| HL-307 | MUSS | 0.2.0 | Probelauf in der CI: Die Quelle wird mit den Demodaten des Handbuchs … | `backend/tests/test_uebernahme.py` ³ |
| HL-308 | SOLL | 0.2.0 | Die Übergabedatei wird nach erfolgreicher Übernahme gelöscht; das … | – (CI-Job `probelauf`) ³ |
| HL-401 | MUSS | 0.3.0 | Lokale Administration mit nicht abschaltbarer Zwei-Faktor-Anmeldung … | `backend/tests/test_zwei_faktor.py`, `backend/tests/test_cli.py`, `frontend/src/components/Mfa.test.tsx`, `Header.test.tsx` |
| HL-402 | MUSS | 0.3.0 | Sys-Rechte nur für lokale Konten. AD-Konten erhalten keine … | `backend/tests/test_sys_rechte.py`, `backend/tests/test_admin.py` |
| HL-403 | MUSS | 0.5.0 | Windows-Anmeldung über Kerberos (nur AES, ohne Sys-Rechte) für … | `backend/tests/test_kerberos.py` (echte Tickets eines lokalen MIT-KDC), `test_endpunkte.py`, `frontend/src/components/Login.test.tsx`, `admin/WindowsLogin.test.tsx`; ADR 0020; seit 0.5.4 Sperre je Person (`test_rate_limit_per_person`), Ursache im Audit (`test_invalid_ticket_logs_cause_only`), Selbsttest (`test_self_test_ok_and_wrong_keytab`). Prüfung mit dem echten AD: Abnahme M4 auf dem Terminalserver bestanden (14.12.2026), Domänen-PC offen |
| HL-404 | MUSS | 0.3.0 | Sys-Bereich in der Pflichtgliederung nach TA §5.1. Bisherige … | `frontend/src/navigation.test.tsx`, `backend/tests/test_system.py`, `test_anpassungen_024.py` |
| HL-405 | MUSS | 0.3.0 | Links zu anderen VAMIREO-Anwendungen in Sys → Einstellungen frei … | `backend/tests/test_system.py`, `frontend/src/components/Sidebar.test.tsx`, `admin/AdminSystem.test.tsx` |
| HL-406 | MUSS | 0.4.0 | Info: Software-Info aus VERSION, Changelog-Seite aus CHANGELOG.md. … | `backend/tests/test_handbuch.py`, `frontend/src/help/help.test.tsx`, `frontend/src/navigation.test.tsx` (TA-H09), CI-Hinweis TA-H03 im Job `frontend`; ADR 0019 |
| HL-407 | MUSS | 0.4.0 | E-Mail: Die vorhandene Mail-Funktion wird mit TA §8 abgeglichen. … | `backend/tests/test_mail_sys.py`, `test_mail.py`, `test_mailpit.py` (Simulation, TA-M09), `frontend/src/components/admin/AdminMail.test.tsx`; Abweichungen TA-M08 und Empfängerkreis TA-M07: Nr. 72, 73 |
| HL-408 | MUSS | 0.4.0 | PWA mit eigenem Namen „VAMIREO.doku“, eigenem Manifest und Service … | `frontend/src/pwa/pwa.test.tsx` (Manifest, Seite „Keine Verbindung“, Service Worker, neue Version), CI-Job `compose`; Installation auf echten Geräten (TA-W04): manueller Test, siehe TESTPLAN |
| HL-409 | MUSS | 0.3.0 | Navigationsfarbe: Das bisherige doku-Grün (#0d3d30 / #155343, … | `frontend/src/navigation-colors.test.ts`, `Sidebar.test.tsx` |
| HL-410 | MUSS | 0.4.0 | Sicherheit: CSP default-src 'self' und Sicherheits-Header im … | `backend/tests/test_proxy_header.py`, `test_health.py`, `test_attachments.py`, CI-Job `compose` (Header genau einmal) |
| HL-411 | MUSS | 0.4.0 | Test, dass jeder Endpunkt Authentifizierung und Autorisierung prüft … | `backend/tests/test_endpunkte.py` (alle Endpunkte aus dem OpenAPI-Schema: ohne Anmeldung 401, ohne Rolle 403, Sys-Konto außerhalb von Sys 403, fachliche Leitung in Sys 403; Ausnahmen begründet) |
| HL-412 | MUSS | 0.4.0 | Mobile Endgeräte wie in der Quelle (Nr. 71 c): Bedienung ab 360 px … | `e2e/browser/tests/mobil.spec.ts` (Telefon 360 px, Tablet 768 px: kein waagerechtes Scrollen, Schublade, 44 px), `offline.spec.ts` (Schnelldokumentation offline und Übertragung); CI-Job `e2e` |
| HL-413 | MUSS | 0.4.0 | Mitteilungen per WhatsApp (ADR 0006) werden mit übernommen (Nr. 71 … | `backend/tests/test_whatsapp_simulation.py`, `test_messages.py` (beide **Simulation** gegen nachgebauten Dienst, TA-T03); Erprobung mit echtem Konto: `ADMINISTRATION.md` B11, Nr. 74 |
| HL-501 | MUSS | 0.1.0 | Docker Compose mit eigenem Projektnamen vamireo-doku sowie eigenen … | noch ohne Test |
| HL-502 | MUSS | 0.1.0 | Genau ein veröffentlichter Port, standardmäßig nur an 127.0.0.1 … | noch ohne Test |
| HL-503 | MUSS | 0.1.0 | Der vorgeschaltete nginx beendet TLS und leitet an den … | noch ohne Test |
| HL-504 | MUSS | 0.1.0 | Das Backend wertet weitergeleitete Header nur von konfigurierten … | noch ohne Test |
| HL-505 | MUSS | 0.1.0 | Die Adresse der Anwendung ist anpassbar und steht nur in … | `backend/tests/test_herkunft.py` |
| HL-506 | MUSS | 0.1.0 | Für Kerberos werden in docs/INSTALLATION.md beschrieben: SPN … | `backend/tests/test_kerberos.py` (`test_installation_describes_kerberos_setup`) ² |
| HL-507 | MUSS | 0.2.0 | Skripte install, update, backup, restore, uninstall und create-admin … | `test_startpruefung.py`; CI-Jobs `probelauf` (mit Update), `images` (`tools/image-rechte.sh`) ³ |
| HL-508 | MUSS | 0.1.0 | Das Ziel läuft parallel zur Quelle auf demselben Host, ohne Konflikte … | noch ohne Test |
| HL-509 | MUSS | 0.1.0 | Images sind reproduzierbar gebaut. Keine CDNs, keine Webfonts von … | noch ohne Test |
| HL-601 | MUSS | 0.4.0 | GitHub Actions: Lint, Backend- und Frontend-Tests, Build, Migration … | `.github/workflows/ci.yml`: Jobs `backend` (Lint, Tests, Migration auf PostgreSQL 17, Mailpit), `frontend`, `compose`, `skripte`, `probelauf`, `e2e` (Playwright mit axe), `images` und `trivy` (Trivy für Images und Repository) |
| HL-602 | MUSS | 0.4.0 | Die doku-Abnahmetests aus Pflichtenheft §13 laufen im Ziel und sind … | Tabelle „Abnahmetests nach Pflichtenheft §13“ je Version in `docs/TESTREPORT.md`; Zuordnung AT → Tests oben in diesem Dokument; AT-18 seit 0.4.0 über `e2e/browser/tests/mobil.spec.ts` und `offline.spec.ts` |
| HL-603 | MUSS | 0.4.0 | Ziel ist WCAG 2.2 AA; axe meldet in den E2E-Tests keine schweren … | `e2e/browser/tests/barrierefreiheit.spec.ts` (axe WCAG 2.2 AA, hell und dunkel, keine schweren Verstöße), axe auch in `mobil.spec.ts` und `offline.spec.ts`; CI-Job `e2e` |
| HL-701 | MUSS | 1.0.0 | Ablauf der Umstellung (Liste unter der Tabelle), als Checkliste in … | `backend/tests/test_fachdaten.py` (16.4, Nr. 77); Ablauf in `docs/INSTALLATION.md` 16.1/16.2/16.4; Abnahme `docs/ABNAHME.md`; Teile im CI-Job `probelauf` ³ |
| HL-702 | MUSS | 1.0.0 | ERP und project bleiben unangetastet. Bei der Umstellung wird doku in … | – (`scripts/check-vamireo-sperre`, geprüft im CI-Job `probelauf`) ³ |
| HL-703 | SOLL | 1.0.0 | Nach der Abschaltung verweist der bisherige doku-Reiter der Quelle … | – (durch die Sperre nach HL-702: VAMIREO blendet doku ohne doku-Rolle aus; Links in der Quelle nicht vorhanden, siehe `ANFORDERUNG_HERAUSLOESUNG.md` §5) |
| HL-801 | MUSS | 0.1.0 (ADR 0015) | React 18 statt 19, Datenabruf ohne TanStack Query, eigene Jobtabelle … | – (Abweichung, begründet in `docs/decisions/0015-abweichungen-ta.md`) |

² Bis 0.3.0 war hier `backend/tests/test_handbuch.py` eingetragen; der Test prüfte aber das
Handbuch (HL-406), nicht die Kerberos-Beschreibung. Seit 0.4.0 ist er HL-406 zugeordnet. Seit
0.5.0 prüft `test_kerberos.py` die Kerberos-Beschreibung.

³ Geprüft im CI-Job `probelauf` (`e2e/uebernahme/probelauf.sh`), nicht in einer Testdatei und
deshalb nicht mitgezählt: Ausfuhr aus einer Quelle mit Demodaten, Übernahme, Prüfung über die API,
Löschen der Übergabedatei (HL-308), Abweisen einer zweiten Übernahme, Sicherung, Neuinstallation
und Wiederherstellung mit gemessener Dauer (HL-507, AT-17). Ergebnisse im
[`TESTREPORT.md`](TESTREPORT.md).

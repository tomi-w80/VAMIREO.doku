# Datenmodell

Stand: VAMIREO.doku 0.5.0. Quelle: `backend/app/models.py`, Grundmigration
`backend/migrations/versions/20261212_0001_grundschema.py`, die Migrationen danach und der Schema-Abzug
`backend/migrations/grundschema_0_37_5.sql` (ADR 0015 b).

Die Datenbank hat **41 Tabellen** (dazu `alembic_version` für den Migrationsstand):
- 39 Tabellen wie in VAMIREO 0.37.5 ohne `erp_*` und `prj_*`. Ihre Spalten (Name, Typ, Länge,
  Nullbarkeit) stehen in `backend/tests/fixtures/schema_0_37_5.json`;
  `backend/tests/test_grundschema.py` vergleicht sie mit Modellen und migrierter Datenbank (HL-203).
- 2 neue Tabellen: `mail_jobs`, die E-Mail-Warteschlange (HL-103), und seit 0.5.0
  `kerberos_replay` (HL-403).

Migrationen nach der Grundmigration:

| Migration | Version | Änderung |
|---|---|---|
| `0002` Zwei-Faktor | 0.3.0 | `users`: `mfa_secret_enc`, `mfa_pending_secret_enc` (AES-GCM-verschlüsselt), `mfa_enabled_at`, `mfa_last_step`, `mfa_recovery_hashes` (Argon2); `auth_sessions`: `mfa_passed`; Recht `organization.manage` aus der Rechtetabelle entfernt, Organisation pflegt nur noch die Systemadministration (HL-401, HL-402) |
| `0003` Kerberos | 0.5.0 | neue Tabelle `kerberos_replay`; die Einstellungen stehen in `app_settings` unter `kerberos` (HL-403, ADR 0020) |

## Grundsätze

- **Kennungen** sind UUIDs; sie bleiben bei der Übernahme aus der Quelle unverändert (HL-204).
- **Kundennummern sind Text** (`clients.customer_number`, `csv_import_rows.customer_number`:
  `VARCHAR(50)`), niemals Zahlen – führende Nullen bleiben erhalten (DB-001, CSV-002). Auch
  Rufnummern, PLZ und Personalnummern sind Text.
- **Zeitstempel** mit Zeitzone (`timestamptz`), gespeichert in UTC.
- **Nur anfügbar (append-only):** Für fünf Tabellen verhindern Datenbank-Trigger jedes `UPDATE`
  und `DELETE`:

  | Tabelle | Trigger | Funktion |
  |---|---|---|
  | `audit_events` | `audit_events_append_only` | `audit_events_append_only()` |
  | `client_history` | `client_history_append_only` | `client_history_append_only()` |
  | `documentation_versions` | `documentation_versions_append_only` | `forbid_update_delete()` |
  | `documentation_addenda` | `documentation_addenda_append_only` | `forbid_update_delete()` |
  | `signatures` | `signatures_append_only` | `forbid_update_delete()` |

  Die Trigger gibt es nur in PostgreSQL; ein Test prüft sie gegen die migrierte Datenbank.
- **Archivieren statt Löschen:** Klienten, Kontaktpersonen, Dokumente der Klientenakte, Hinweise
  und Kataloge haben einen Aktiv- bzw. Archivstatus.
- **Zuordnungen mit Zeitraum:** Gruppen- und Direktzuordnungen haben `valid_from` und optional
  `valid_until` (Ende ausschließlich). Frühere Zuordnungen geben keinen heutigen Zugriff (AUTH-003).
- **Keine Inhalte in Protokoll und Warteschlange:** `audit_events` und `mail_jobs` enthalten nur
  Metadaten und Verweise (SEC-003).

## Identität & Rechte (4)

| Tabelle | Zweck |
|---|---|
| `users` | Benutzerkonten: Anmeldename (klein geschrieben), Anzeigename, Herkunft `local` oder `ldap`, AD-Kennung (`objectGUID`), Passwort-Hash (Argon2id, nur lokale Konten), E-Mail, Profilbild, Kennzeichen „Passwort bei nächster Anmeldung ändern“, Stand des AD-Abgleichs. |
| `user_roles` | Rollen je Konto (siehe [`ROLLEN_RECHTE.md`](ROLLEN_RECHTE.md)), mit Zeitpunkt und vergebender Person. |
| `role_permissions` | Rechte je Rolle (Rollen & Rechte, ADR 0004). Fehlt eine Zeile, gibt es das Recht nicht. Startwerte aus der Grundmigration. |
| `auth_sessions` | Serverseitige Sitzungen: Hash des Sitzungstokens, CSRF-Token, letzte Aktivität, Ablauf. Werden bei der Übernahme nicht übernommen (HL-303). |

## Klienten & Akte (20)

Stammdaten, Struktur und Zuordnungen:

| Tabelle | Zweck |
|---|---|
| `clients` | Klientenstamm: Kundennummer (Text, eindeutig), Name, Geburtsdaten, Eintritt, Fachbereich, Anschrift, Vertragsbeginn, Personalnummer, Profilfoto-Verweis, Aktiv-/Archivstatus, Versionszähler für Schreibkonflikte. |
| `client_history` | Änderungsverlauf der Stammdaten mit alten und neuen Werten, Quelle (z. B. CSV-Import) und Begründung. Nur anfügbar; sichtbar nur für die Organisationsadministration. |
| `departments` | Fachbereiche (z. B. Werkstatt, Wohnen), zentral unter sys gepflegt. |
| `care_groups` | Organisatorische Gruppen (GR-001), je einem Fachbereich zugeordnet. |
| `client_group_memberships` | Klient ↔ Gruppe mit Zeitraum (n:m). |
| `user_group_memberships` | Benutzer ↔ Gruppe mit Zeitraum (n:m). |
| `client_assignments` | Direkte Zuordnung Benutzer ↔ Klient mit Zeitraum (AUTH-002). |
| `client_favorites` | Persönliche Favoriten unter „Meine Klienten“. Geben keinen Zugriff. |

Klientenakte:

| Tabelle | Zweck |
|---|---|
| `client_doc_types` | Katalog der Dokumentarten (z. B. Gesamtplan/Teilhabeplan, Bescheid, Vertrag). |
| `client_documents` | Dateien der Klientenakte mit Dokumentart, Datum, Gültigkeit, Wiedervorlage, Prüfsumme und Ergebnis der Virenprüfung; Archivieren statt Löschen. |
| `client_notes` | Wichtige Hinweise/Besonderheiten (KL-005), ohne medizinische Angaben, optional befristet. |
| `consent_purposes` | Katalog der Einwilligungszwecke (z. B. Profilfoto, elektronisch erfasste Unterschrift, Weitergabe an Dritte). |
| `client_consents` | Erklärungen zu Einwilligungen (erteilt/verweigert), optional befristet und mit Dokument; ein Widerruf wird ergänzt, nie gelöscht. |
| `phone_purposes` | Katalog der Rufnummernzwecke, zugleich Anlass von Mitteilungen (Kontakt, Notfallinfo, Terminmitteilung, Marketing). |
| `client_phones` | Rufnummern eines Klienten im Format E.164 (Text), mit Kennzeichen „WhatsApp erlaubt“. |
| `client_phone_purposes` | Rufnummer ↔ Zweck (n:m). |

Kontakte:

| Tabelle | Zweck |
|---|---|
| `contact_roles` | Katalog der Kontaktrollen (z. B. Arzt/Ärztin, Gesetzliche Betreuung, Kostenträger). |
| `contact_persons` | Externe Personen oder Stellen mit Anschrift und Kontaktdaten; archivieren statt löschen. |
| `contact_person_roles` | Kontaktperson ↔ Kontaktrolle (n:m). |
| `client_contacts` | Kontaktperson ↔ Klient mit Rolle, Zeitraum und Kennzeichen „Notfallkontakt“; beendete Zuordnungen bleiben als Historie. |

## Dokumentation (8)

| Tabelle | Zweck |
|---|---|
| `doc_categories` | Katalog der Dokumentationskategorien (DOK-009). |
| `documentations` | Dokumentationen: Typ (Betreuungs-, Gruppen-, Schnelldokumentation, Maßnahmennachweis), Status (Entwurf, abgeschlossen, korrigiert), Verfasser, Datum und Zeit, Kategorie, Gruppe, Texte und Fachfelder, Sperrversion gegen stilles Überschreiben, aktuelle Versionsnummer. |
| `documentation_participants` | Teilnehmende bzw. betroffene Klienten mit Anwesenheit und Quittierungsstand (DOK-004, SIG-003). |
| `documentation_staff` | Weitere beteiligte Mitarbeitende neben dem Verfasser. |
| `documentation_versions` | Unveränderlicher Stand jeder abgeschlossenen Version (Abschluss oder Korrektur) mit Inhalts-Hash (DOK-006). Nur anfügbar. |
| `documentation_addenda` | Nachträge zu abgeschlossenen Dokumentationen, ohne den Inhalt zu ändern. Nur anfügbar. |
| `signatures` | Elektronisch erfasste Unterschriften/Quittierungen (keine qualifizierte Signatur nach eIDAS), gebunden an Version und Inhalts-Hash; Bild als Datei mit Prüfsumme. Nur anfügbar. |
| `attachments` | Datei-Anhänge zu Dokumentationen: bereinigter Name, am Inhalt erkannter Typ, Größe, Prüfsumme, Ergebnis der Virenprüfung, Kennzeichen „nach Abschluss angefügt“, Status. |

## Mitteilungen (3)

| Tabelle | Zweck |
|---|---|
| `message_templates` | Textvorlagen mit dem Namen der bei Meta freigegebenen WhatsApp-Vorlage, Sprache und Zweck (ADR 0006). |
| `message_batches` | Ein Versandvorgang an einen Klienten oder eine Gruppe: Absender, Vorlage, Text, Platzhalterwerte, Zweck. Nachweis, wer wen informiert hat. |
| `message_recipients` | Empfänger je Vorgang (Klient oder Notfallkontakt) mit Rufnummer, Zustellstatus, Kennung bei Meta und Fehlercode. |

## Import (2)

| Tabelle | Zweck |
|---|---|
| `csv_import_jobs` | CSV-Importvorgänge: Prüfsumme und Größe der Datei (die Rohdatei wird nie gespeichert), Kodierung, Trennzeichen, Datumsformat, Spaltenzuordnung, Fehler, Vorschau- und Ergebniszahlen, Strategie, Ausführung. |
| `csv_import_rows` | Geparste Zeilen eines Imports mit Kundennummer (Text), Status, Änderungen, Fehlern und Warnungen. Die eingelesenen Werte (`data`, `changes`) werden nach der Ausführung bzw. spätestens nach `LH_IMPORT_STAGING_HOURS` geleert. |

## Einstellungen & Audit (3)

| Tabelle | Zweck |
|---|---|
| `app_settings` | Schlüssel-Wert-Einstellungen, u. a. Name und Logo der Organisation (`org_name`, `org_logo`), Impressum (`imprint`), Datenschutzerklärung (`privacy`), zuletzt gemeldete Version (`announced_version`), letzter Lauf des Worker-Dienstes (`worker_seen`), Windows-Anmeldung (`kerberos`: eingeschaltet, Kerberos-Bereich, automatisch anmelden, Versionsstand). |
| `kerberos_replay` | **Neu in 0.5.0 (HL-403).** SHA-256 jedes angenommenen Kerberos-Tickets mit Zeitpunkt, damit ein Ticket nur einmal gilt; Einträge älter als 15 Minuten werden gelöscht. Kein Personenbezug; wird bei der Übernahme nicht übernommen. |
| `audit_events` | Prüfprotokoll: Zeit, handelnde Person (Kennung), Aktion, betroffenes Objekt, Details ohne Inhalte. Nur anfügbar. |

## Versand (1)

| Tabelle | Zweck |
|---|---|
| `mail_jobs` | **Neu in VAMIREO.doku (HL-103).** Versandaufträge der E-Mail-Warteschlange: Art (derzeit nur `version_notice`), Empfänger-Kennung, `meta` ohne Personenbezug, Status (`pending`, `sending`, `sent`, `suppressed`, `skipped`, `failed`, `review`, `discarded`), Versuche, nächster Versuch, Übernahme bis, Fehlerkategorie, `dedupe_key` (eindeutig). Keine Adressen, keine Betreffe oder Texte. Hervorgegangen aus `prj_mail_jobs` von VAMIREO.project. |

## Startwerte der Grundmigration

Wie in den Migrationen 0008–0011 und 0014 der Quelle legt Migration 0001 an:
- Kontaktrollen, Dokumentarten, Einwilligungszwecke (`photo`, `e_signature`, `third_party`) und
  Rufnummernzwecke (`contact`, `emergency`, `appointment`, `marketing`);
- die Standardrechte je Rolle. `backend/tests/test_permissions.py` prüft, dass sie mit
  `app.permissions.default_grants()` übereinstimmen.

## Änderungen am Schema

Nur als neue Alembic-Migration mit Up und Down (`cd backend && alembic revision -m "…"`). Die Datei
`grundschema_0_37_5.sql` wird nie geändert. Nach einer Modelländerung muss `alembic check` in der
CI ohne Unterschiede durchlaufen.

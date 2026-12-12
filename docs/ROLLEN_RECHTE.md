# Rollen und Rechte

Stand: VAMIREO.doku 0.1.0. Quelle: `backend/app/models.py` (Rollen), `backend/app/permissions.py`
(Rechte-Katalog und Standardwerte), `backend/app/auth/deps.py` und die Router unter
`backend/app/api/`. Grundlage: Pflichtenheft §4, ADR 0004, offene Entscheidungen Nr. 10, 11, 16,
17, 22–26 und 40.

## 1. Grundsätze

- **Default deny:** Jeder Endpunkt prüft serverseitig Anmeldung und, wo nötig, Rolle oder Recht.
  Die Oberfläche blendet nur ein und aus; sie ist keine Zugriffskontrolle (AUTH-001).
- **Welche Klienten** jemand sieht, regeln allein die Zuordnungen: aktive direkte Zuordnung oder
  aktive gemeinsame Gruppe (AUTH-002, AUTH-003, `backend/app/access.py`). Das gilt für **alle**
  Rollen, auch für Leitung und Organisationsadministration (Nr. 10, 11). Rechte erweitern nie den
  Kreis der sichtbaren Klienten – Ausnahme sind die drei Rechte „betrifft alle Klienten“ (§4).
- **Reiter doku** nur mit einer doku-Rolle (Betreuungskraft, Leitung, Organisationsadministration,
  Prüfung/Revision), serverseitig für Klienten, Klientenakte, Dokumentation, Rufnummern und
  Berichte (Nr. 40). Die Systemadministration hat keinen fachlichen Zugriff.
- Rechte und Rollen enthalten nur doku und sys; ERP- und project-Rechte gibt es nicht (HL-104).

## 2. Rollen

| Schlüssel | Bezeichnung | Bereich | Aufgabe |
|---|---|---|---|
| `staff` | Betreuungskraft | doku | Dokumentieren für die zugeordneten Klienten |
| `lead` | Leitung | doku | wie Betreuungskraft; zusätzlich z. B. Korrektur fremder Dokumentationen, Archivieren, Kataloge |
| `auditor` | Prüfung/Revision | doku | Lesen und Prüfen; sieht den Reiter doku, Klienten nur über Zuordnungen |
| `org_admin` | Organisationsadministration | doku | Klienten, Gruppen, Zuordnungen, Kontakte, Kataloge, Fachbereiche |
| `system_admin` | Systemadministration | sys | Benutzerkonten, **Rollen und Rechte**, Organisation, Verzeichnisdienst, E-Mail-Versand, Einstellungen, Audit-Protokoll; **kein** doku-Zugriff |
| `directory_admin` | Verzeichnis-Administration (AD) | sys | Einstellungen und Verbindungstest der AD-Anbindung (AUTH-006) |

Ein Konto kann mehrere fachliche Rollen haben. **Administrationsrollen** (`system_admin`,
`directory_admin`) gibt es nur an **lokalen** Konten, immer mit Zwei-Faktor-Anmeldung und nie
zusammen mit fachlichen Rollen (HL-401, HL-402, TA-P01, TA-A04). `python -m app.cli create-admin`
legt ein lokales Konto nur mit Systemadministration an.

## 3. Rollengebundene Rechte (nicht konfigurierbar)

Diese Rechte hängen fest an einer Rolle. Sie erscheinen nicht in der Rechte-Matrix und lassen sich
nicht umverteilen – damit sich niemand aussperren kann und technische und fachliche Administration
getrennt bleiben (AUTH-006, AUTH-009, ADR 0004).

| Rolle | Feste Rechte | Prüfung im Code |
|---|---|---|
| Systemadministration | Benutzer anlegen, ändern, sperren, entsperren, löschen (nur nie genutzte Konten, Nr. 47); Rollen setzen; Passwort zurücksetzen; Begrüßung erneut senden; AD-Konten übernehmen, verknüpfen und lösen; AD-Abgleich; Zuordnungen kopieren; E-Mail-Status, Testnachricht und Warteschlange | `require_roles(Role.SYSTEM_ADMIN)` in `api/admin.py`, `api/directory.py`, `api/mail.py` |
| Systemadministration | Rollen und Rechte ansehen, ändern, zurücksetzen, Änderungsverlauf; Organisation und Logo, Impressum, Datenschutz; Zwei-Faktor anderer Konten zurücksetzen; Einstellungen (VAMIREO-Anwendungen); Audit-Protokoll | `SystemAdmin` in `api/permissions.py`, `api/organization.py`, `api/admin.py`, `api/system.py` |
| Verzeichnis-Administration | AD-Verbindung testen; AD-Status ansehen (auch Systemadministration) | `require_roles(Role.DIRECTORY_ADMIN)` in `api/directory.py` |

Weitere feste Regeln:
- Die Rolle Verzeichnis-Administration kann in der Oberfläche nur vergeben oder entziehen, wer sie
  selbst hat. Die erste Vergabe geht über die Server-Konsole:
  `python -m app.cli grant-directory-admin <benutzername>` (Nr. 5).
- Die eigene Rolle Systemadministration kann man sich nicht selbst entziehen.
- „Zuordnungen kopieren“ überträgt keine Administrationsrollen und keine direkten
  Klientenzuordnungen (Nr. 46, `backend/app/accounts.py`).
- Administrationsrollen an AD-Konten sind unwirksam (`User.role_names`) und lassen sich nicht
  vergeben; ein Administrationskonto lässt sich nicht auf das AD umstellen (HL-402,
  `auth/role_rules.py`).
- Administrations- und fachliche Rollen auf einem Konto lehnt der Server ab. Bestehende Mischkonten
  bleiben bis zur Trennung erhalten und sind unter sys → Benutzer markiert (`role_warning`).
- Niemand kann die eigenen Rollen erweitern (TA-A04).

### Grundrechte der Dokumentation (nicht konfigurierbar)

Nach Nr. 15–18 und `backend/app/documentation/service.py`:
- Anlegen und Teilnehmer hinzufügen nur für Klienten mit Zugriff (DOK-004).
- Entwürfe sieht und bearbeitet nur der Verfasser.
- Eine abgeschlossene Dokumentation ist sichtbar, wenn man auf **mindestens einen** Teilnehmer
  Zugriff hat; andere Teilnehmer erscheinen nicht namentlich (Nr. 17).
- **Korrektur** (neue Version): Verfasser oder Leitung, jeweils nur mit Zugriff auf **alle**
  Teilnehmer (Nr. 16) und nur, solange die Version noch nicht unterschrieben ist.
- **Nachtrag:** alle, die die abgeschlossene Dokumentation sehen.

## 4. Rechte-Katalog (konfigurierbar)

Die Systemadministration vergibt diese Rechte unter **sys → Benutzer und Rechte → Rollen und
Rechte** per Häkchen an die Rollen Betreuungskraft, Leitung und Organisationsadministration (Nr. 26,
seit 0.3.0 Systemadministration). Gespeichert wird
in `role_permissions`; jede Änderung steht im Prüfprotokoll. Prüfung am Endpunkt mit
`Perm(…)`/`require_permission` bzw. `check(…)`.

Die Rollen Prüfung/Revision, Systemadministration und Verzeichnis-Administration sind keine
Spalten der Matrix und erhalten keine dieser Rechte.

Standardwerte (Startwerte der Grundmigration, gleich `app.permissions.default_grants()`):

| Bereich | Recht (Schlüssel) | Bezeichnung | Betreuungskraft | Leitung | Org.-Admin |
|---|---|---|:-:|:-:|:-:|
| Dokumentation | `speech.use` | Spracherfassung (Diktat) in Textfeldern nutzen | ✔ | ✔ | ✔ |
| Mitteilungen | `messages.send` | Mitteilungen (WhatsApp) an Klienten und Notfallkontakte senden | ✔ | ✔ | ✔ |
| Mitteilungen | `messages.templates.manage` | Nachrichtenvorlagen pflegen | – | ✔ | ✔ |
| Mitteilungen | `phone_purposes.manage` | Rufnummernzwecke pflegen | – | ✔ | ✔ |
| Klientenakte | `record.notes.edit` | Wichtige Hinweise pflegen | ✔ | ✔ | ✔ |
| Klientenakte | `record.phones.edit` | Telefonnummern pflegen | ✔ | ✔ | ✔ |
| Klientenakte | `record.contacts.assign` | Kontakte zuordnen und beenden | ✔ | ✔ | ✔ |
| Klientenakte | `record.documents.edit` | Dokumente hochladen und bearbeiten | ✔ | ✔ | ✔ |
| Klientenakte | `record.documents.archive` | Dokumente archivieren und wiederherstellen | – | ✔ | ✔ |
| Klientenakte | `record.consents.edit` | Einwilligungen erfassen und widerrufen | ✔ | ✔ | ✔ |
| Kontakte | `contacts.read` | Kontaktpersonen ansehen (mit Kontaktdaten) | ✔ | ✔ | ✔ |
| Kontakte | `contacts.edit` | Kontaktpersonen anlegen und ändern | ✔ | ✔ | ✔ |
| Kontakte | `contacts.archive` | Kontaktpersonen archivieren und reaktivieren | – | ✔ | ✔ |
| Kontakte | `contact_roles.manage` | Kontaktrollen pflegen | – | ✔ | ✔ |
| Kataloge | `client_doc_types.manage` | Dokumentarten pflegen | – | ✔ | ✔ |
| Kataloge | `consent_purposes.manage` | Einwilligungszwecke pflegen | – | ✔ | ✔ |
| Kataloge | `doc_categories.manage` | Doku-Kategorien pflegen | – | – | ✔ |
| Kataloge | `departments.manage` | Fachbereiche pflegen | – | – | ✔ |
| Klienten & Gruppen | `clients.manage` | Klientenstammdaten, Profilfotos, Archiv ¹ | – | – | ✔ |
| Klienten & Gruppen | `clients.csv` | CSV-Import und -Export ¹ | – | – | ✔ |
| Klienten & Gruppen | `groups.manage` | Gruppen und Zuordnungen ¹ | – | – | ✔ |

¹ „Betrifft alle Klienten“: Diese drei Rechte geben Zugriff über die eigenen Zuordnungen hinaus und
können **nur** der Organisationsadministration gegeben werden (`assignable` im Katalog, Nr. 11).
Alle übrigen Rechte darf die Systemadministration jeder der drei Rollen geben oder nehmen. Das
frühere Recht `organization.manage` ist mit 0.3.0 entfallen; die Organisation pflegt die
Systemadministration (Migration 0002).

Rechte, die in der Klientenakte wirken (`record.*`, `record.contacts.assign`), gelten immer nur
für Klienten, auf die die Person Zugriff hat.

Den aktuellen Katalog mit Standardwerten zeigt:

```bash
cd backend && python -c "from app.permissions import PERMISSIONS
for p in PERMISSIONS: print(p.area, p.key, sorted(p.defaults), sorted(p.assignable))"
```

## 5. Neue Rechte

Ein neues Recht wird im Katalog `backend/app/permissions.py` eingetragen **und** per
Alembic-Migration mit seinen Standardrollen befüllt. `backend/tests/test_permissions.py` prüft,
dass Migration und Katalog übereinstimmen.

## 6. Hinweis zum E-Mail-Versionshinweis

Den Hinweis auf eine neue Version erhalten aktive Konten mit Rolle Leitung, Organisations- oder
Systemadministration und hinterlegter E-Mail-Adresse (Nr. 36, `mail/version_notice.py`).

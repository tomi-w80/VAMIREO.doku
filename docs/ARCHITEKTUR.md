# Architektur

Stand: VAMIREO.doku 0.1.0 (in Arbeit). Grundlage ist `docs/architecture.md` aus VAMIREO 0.37.5,
angepasst an dieses Repository. Das Dokument beschreibt, was im Code tatsächlich vorhanden ist;
Geplantes ist als solches gekennzeichnet.

## 1. Überblick

VAMIREO.doku ist eine eigenständige Webanwendung (React-Oberfläche, FastAPI-Backend,
PostgreSQL). Sie läuft als Docker-Compose-Projekt `vamireo-doku` hinter dem vorhandenen nginx der
Einrichtung. Dieser beendet TLS und leitet an den einzigen veröffentlichten Port weiter.

```text
 Browser / installierte App (Desktop, Tablet, Smartphone)
        │ HTTPS  (Adresse nur in LH_PUBLIC_URL, z. B. https://doku.vamireo.meine-lebenshilfe.cloud)
        ▼
 nginx der Einrichtung  ← TLS-Zertifikat
        │ HTTP an 127.0.0.1:8090 (DOKU_BIND:DOKU_PORT, einziger veröffentlichter Port)
        ▼
 ┌─────────────────────────── Compose-Projekt "vamireo-doku" ───────────────────────────┐
 │ Netz "edge"                                                                          │
 │   proxy   nginx: Oberfläche (SPA) + Sicherheits-Header, leitet /api/ an api:8000      │
 │      │                                                                               │
 │ Netz "intern" (internal: true, kein Internet, kein Host-Port)                        │
 │      ▼                                                                               │
 │   api     FastAPI (uvicorn)  ──►  db      PostgreSQL 17                              │
 │      │  ├──► clamav   Virenprüfung der Uploads                                       │
 │      │  ├──► stt      Spracherkennung (Whisper)                                      │
 │      │  └──► Volume "files" (/data/files)                                            │
 │   worker  gleiches Image wie api: E-Mail-Warteschlange                               │
 │                                                                                      │
 │ Netz "egress"  (nur api, worker): SMTP, Active Directory, WhatsApp (falls an)        │
 │ Netz "updates" (nur clamav): Signatur-Updates                                        │
 └──────────────────────────────────────────────────────────────────────────────────────┘
```

## 2. Container (`compose.yaml`)

| Dienst | Aufgabe | Image / Quelle | Netze |
|---|---|---|---|
| `proxy` | nginx mit der gebauten Oberfläche; leitet `/api/` an `api:8000`; setzt die Sicherheits-Header (CSP `default-src 'self'` u. a., `frontend/docker/security-headers.conf`); einziger veröffentlichter Port | `frontend/Dockerfile` (Node 22 zum Bauen, `nginx-unprivileged` zur Laufzeit) | `edge`, `intern` (feste Adresse `DOKU_PROXY_IP`, Standard `172.30.71.10`) |
| `api` | REST-API unter `/api`; führt beim Start `alembic upgrade head` aus (`backend/docker-entrypoint.sh`) | `backend/Dockerfile` (Python 3.12) | `intern`, `egress` |
| `worker` | verschickt die Aufträge der E-Mail-Warteschlange (`python -m app.worker`); Healthcheck über ein Lebenszeichen in `/tmp` | wie `api` | `intern`, `egress` |
| `db` | PostgreSQL 17 (`postgres:17-alpine`), Volume `db-data`; **kein** veröffentlichter Port | – | `intern` |
| `clamav` | Virenprüfung der Uploads (ADR 0003); ohne Scanner lehnt die API Uploads ab | `clamav/clamav:1.4` | `intern`, `updates` |
| `stt` | Spracherkennung mit faster-whisper (ADR 0005); Modell im Image, kein Internet zur Laufzeit, nichts wird gespeichert | `stt/Dockerfile` | `intern` |

Netze:

| Netz | Eigenschaften | Wer hängt daran |
|---|---|---|
| `intern` | `internal: true` (kein Internet), fester Bereich `DOKU_INTERN_SUBNET` (Standard `172.30.71.0/24`) | proxy, api, worker, db, clamav, stt |
| `edge` | nur für den veröffentlichten Port; fester Bereich `DOKU_EDGE_SUBNET` (Standard `172.30.72.0/24`), damit die Adresse eines nginx auf demselben Host (Gateway `.1`) bekannt ist | proxy |
| `egress` | ausgehende Verbindungen: SMTP, AD, WhatsApp (Kerberos braucht keine Verbindung zum AD: das Ticket wird mit der Keytab geprüft) | api, worker |
| `updates` | Signatur-Updates des Virenscanners | clamav |

Volumes: `db-data` (Datenbank), `files` (Dateiablage unter `/data/files`), `clamav-db`
(Virensignaturen). Mit dem Projektnamen heißen sie auf dem Host z. B. `vamireo-doku_files`.

Weitere Compose-Dateien: `compose.dev.yaml` (Entwicklung) und `compose.test.yaml` (Teststapel
für CI und Probeläufe).

Secret: `kerberos_keytab` aus `secrets/kerberos.keytab` (oder `DOKU_KERBEROS_KEYTAB`), im
Container `api` nur lesbar unter `/run/secrets/kerberos.keytab`. Ohne Windows-Anmeldung ist die
Datei leer; `scripts/lib.sh` legt sie bei Bedarf an.

### Vertrauen in weitergeleitete Header

- Der Proxy-Container übernimmt die Client-Adresse nur vom vorgeschalteten nginx, dessen Adresse
  in `UPSTREAM_PROXIES` steht (`TRUSTED_PROXIES` im Container, `frontend/docker/15-realip.sh`).
  Einen vom Browser mitgeschickten `X-Forwarded-For` verwirft er.
- Die API wertet `X-Forwarded-*` nur von der Adresse des Proxy-Containers aus
  (`LH_TRUSTED_PROXIES`, an uvicorn `--forwarded-allow-ips` übergeben). Begrenzung der
  Anmeldeversuche und Audit sehen so die echte Client-Adresse (HL-504).
- Ändernde Anfragen mit einem `Origin`, der nicht zu `LH_PUBLIC_URL` passt, weist die API ab
  (`backend/app/core/origin.py`, HL-505).

## 3. Backend (`backend/`)

Python 3.12, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, Argon2id, ReportLab (PDF), ldap3 (AD).
Die innere Paketstruktur ist die der Quelle (ADR 0015 a).

```text
backend/
├── app/
│   ├── main.py            App-Fabrik: Middleware, Router unter /api, Start-Aufgaben
│   ├── models.py          alle ORM-Modelle (40 Tabellen, siehe DATENMODELL.md)
│   ├── access.py          einzige Stelle für Klientenzugriff (AUTH-002, AUTH-010)
│   ├── permissions.py     Rechte-Katalog und Prüfung je Rolle (ADR 0004, ROLLEN_RECHTE.md)
│   ├── accounts.py        Zuordnungen kopieren, Löschprüfung von Konten (Nr. 46, 47)
│   ├── audit.py           Prüfprotokoll, nur Metadaten (SEC-003)
│   ├── changelog.py       Version und Versionshistorie aus VERSION / CHANGELOG.md
│   ├── cli.py             create-admin, grant-directory-admin, seed-demo
│   ├── worker.py          Worker-Dienst (E-Mail-Warteschlange)
│   ├── api/               HTTP-Router, je Bereich eine Datei (s. u.)
│   ├── auth/              Anmeldung, Sitzungen, CSRF, Rollenprüfung, AD (LDAP), Abgleich, Sperre
│   ├── core/              Konfiguration (LH_*), Logging, Passwort-Hash, Sicherheits-Header, Herkunftsprüfung
│   ├── db/                Basismodell, Session
│   ├── documentation/     Fachlogik Dokumentation (Entwurf, Abschluss, Korrektur), Unterschriften
│   ├── files/             Anhänge (Typprüfung, ClamAV), Organisationsdaten und Logo
│   ├── mail/              SMTP-Versand, Warteschlange (outbox.py), Willkommens- und Versionshinweis
│   ├── messaging/         Mitteilungen per WhatsApp (ADR 0006), Rufnummern (E.164)
│   ├── reports/           PDF-Berichte (Dokumentation, Verlaufsbericht)
│   └── stammdaten/        CSV-Import (Parser, Abgleich), Profilfotos
├── migrations/
│   ├── grundschema_0_37_5.sql      Schema-Abzug der Quelle 0.37.5 ohne erp_/prj_ (ADR 0015 b)
│   └── versions/20261212_0001_grundschema.py
└── tests/                 pytest (siehe TESTPLAN.md)
```

Router in `backend/app/api/` (alle unter `/api`):

| Datei | Pfad | Inhalt |
|---|---|---|
| `health.py` | `/health`, `/health/ready`, `/info` | Betrieb (Lebenszeichen, Bereitschaft, Produkt und Version) |
| `../auth/router.py` | `/auth/…` | Anmelden, Abmelden, aktueller Benutzer |
| `me.py`, `profile.py` | `/me/…` | eigene Gruppen, Profil, Passwort, Benachrichtigungen |
| `clients.py`, `client_record.py`, `phones.py`, `reports.py` | `/clients/…` | Klienten, Klientenakte, Rufnummern, Verlaufsbericht – nur mit doku-Rolle |
| `documentations.py` | `/documentations/…` | Dokumentation – nur mit doku-Rolle |
| `doc_categories.py`, `contacts.py`, `messages.py` | verschieden | Kategorien, Kontakte, Mitteilungen (inkl. Webhook `/webhooks/whatsapp`) |
| `admin.py`, `admin_clients.py`, `departments.py`, `imports.py` | `/admin/…` | Benutzer, Gruppen, Zuordnungen, Klientenstamm, Fachbereiche, CSV-Import |
| `directory.py` | `/admin/directory…` | Active Directory |
| `organization.py` | `/admin/organization`, `/public/…` | Organisation, Logo; Impressum und Datenschutz ohne Anmeldung |
| `permissions.py` | `/admin/permissions` | Rollen & Rechte |
| `mail.py` | `/admin/mail…` | E-Mail-Status, Testnachricht, Warteschlange |
| `speech.py` | `/speech` | Spracherfassung |

Für die Router `clients`, `client_record`, `documentations`, `phones` und `reports` verlangt
`main.py` zusätzlich eine doku-Rolle (`require_doku`, Nr. 40). Alle anderen Prüfungen stehen am
Endpunkt (Anmeldung, Rolle oder Recht) und für Klientendaten in `access.py`.

Beim Start der API (nicht in Tests):
- Versionshinweis: Ist die Version neu, legt `mail/version_notice.py` Versandaufträge an (ADR 0008).
- AD-Abgleich: Bei `LH_LDAP=ad` startet ein Hintergrund-Abgleich in der API (Nr. 46).

## 4. Oberfläche (`frontend/`)

React 18, TypeScript, Vite 5, Vitest; ohne TanStack Query (ADR 0015, HL-801).

```text
frontend/
├── src/
│   ├── main.tsx, App.tsx      Einstieg, Anmeldung, Seitenwahl
│   ├── api.ts                 Zugriff auf /api (Cookie, CSRF-Token), Rollenbezeichnungen
│   ├── changelog.ts           liest die beim Bau eingebundene CHANGELOG.md
│   ├── theme.ts, styles.css   Farbrollen hell/dunkel
│   ├── components/            Seiten und Bausteine: Header, Sidebar, Home, MyClients, ClientView,
│   │   │                      QuickNote, Dictate, Messages, Profile, SoftwareInfo, Login …
│   │   ├── akte/              Klientenakte: Hinweise, Dokumente, Einwilligungen, Rufnummern
│   │   ├── docs/              Dokumentation: Liste, Editor, Ansicht, Anhänge, Unterschriften
│   │   └── admin/             sys: Benutzer, AD, Rollen & Rechte, Klienten, Gruppen, CSV-Import,
│   │                          Kataloge, Organisation, E-Mail-Versand
│   ├── help/                  Handbücher in der Anwendung (ADR 0019): Anzeige, Suche, Druck, „?“-Verweise
│   ├── offline/               Offline-Schnelldokumentation (ADR 0007): verschlüsselter Speicher, Sync
│   └── assets/brand/          Markenlogos
├── public/                    manifest.webmanifest, sw.js (Service Worker), theme.js, Symbole
├── docker/                    security-headers.conf, 15-realip.sh
├── nginx.conf                 Konfiguration des Proxy-Containers
└── vite.config.ts
```

- Navigation mit zwei Reitern: **doku** und **sys** (HL-101). Der Sys-Bereich folgt der
  Pflichtgliederung von VAMIREO.sys (TA §5.1, HL-404): Benutzer und Rechte, Organisation,
  Anbindungen, System (Einstellungen, Audit-Protokoll), Info. Die fachliche Verwaltung
  (Klienten & Gruppen, Kontakte, Kataloge) steht unter doku. Struktur: `NAV` in `App.tsx`,
  geprüft in `navigation.test.tsx`.
- Unten in der Navigation: Links zu anderen VAMIREO-Anwendungen aus `GET /api/settings/apps`
  (nur Einträge mit Adresse, TA-Q01–Q04).
- Service Worker: speichert nur statische Programmdateien, nie `/api/`-Antworten.
  Ohne Verbindung steht nur die Schnelldokumentation bereit (ADR 0007).
- Die PWA heißt „VAMIREO.doku“ (eigenes Manifest, HL-408).
- Farben: Grundfarbe `#0069B4` (Interaktion). **Navigationsfarbe von VAMIREO.doku (TA-F01–F04,
  HL-409):** „Doku-Grün“, fest für alle Reiter und in hellem wie dunklem Modus gleich, weil die
  Leiste immer dunkel ist. Die Werte stehen als Variablen `--nav-*` in den Paletten von
  `styles.css` (hell und beide Stellen der dunklen Palette); Komponenten verwenden nur diese
  Variablen. `navigation-colors.test.ts` misst die Kontraste bei jedem Testlauf:

  | Variable | Wert | Rolle |
  | --- | --- | --- |
  | `--nav-bg` | `#0d3d30` | Hintergrund |
  | `--nav-bg-2` | `#155343` | gewählter Reiter |
  | `--nav-hover` | `#204d41` | Hover |
  | `--nav-selected` | `#2f584d` | aktive Seite |
  | `--nav-text` | `#ffffff` | Schrift |
  | `--nav-muted` | `#cad4d2` | Nebenschrift |
  | `--nav-mark` | `#3fd6a8` | Markierung, Symbole |
  | `--nav-focus` | `#ffffff` | Fokusrahmen |

  Kontraste (Mindestwerte: Schrift 4,5 : 1, Symbole, Fokus und Markierung 3 : 1):

  | Hintergrund | Schrift | Nebenschrift | Markierung | Fokus |
  | --- | --- | --- | --- | --- |
  | `--nav-bg` | 12,16 | 8,02 | 6,60 | 12,16 |
  | `--nav-bg-2` | 8,94 | 5,90 | 4,85 | 8,94 |
  | `--nav-hover` | 9,55 | 6,30 | 5,18 | 9,55 |
  | `--nav-selected` | 8,00 | 5,28 | 4,34 | 8,00 |

## 5. Version und Versionshistorie

`VERSION` und `CHANGELOG.md` im Wurzelverzeichnis sind die **einzige Quelle** (HL-003, TA-V01–V05).

- Backend: `backend/app/changelog.py` liest beide Dateien (im Container unter `/`, im Repository
  zwei Ebenen über dem Paket). `pyproject.toml` führt nur den Platzhalter `version = "0"`.
- Oberfläche: `frontend/vite.config.ts` liest beide Dateien beim Bau und bindet sie als
  `__APP_VERSION__` und `__APP_CHANGELOG__` ein; `src/changelog.ts` zerlegt den Text.
- Die Dockerfiles holen beide Dateien über den Build-Kontext `root` (`additional_contexts` in
  `compose.yaml`).
- Tests: `backend/tests/test_mail.py` prüft, dass `VERSION`, `CHANGELOG.md` und die Version der
  API übereinstimmen und `vite.config.ts` dieselben Dateien liest; `backend/tests/test_health.py`
  prüft, dass `pyproject.toml` keine eigene Version führt.

## 6. E-Mail-Warteschlange (HL-103)

- Tabelle `mail_jobs`: Art, Empfänger-ID, Angaben ohne Personenbezug (`meta`), Status, Versuche,
  Zeitpunkte, Fehlerkategorie, `dedupe_key` (verhindert doppelte Aufträge). Keine Adressen, keine
  Inhalte.
- `backend/app/mail/outbox.py`: Aufträge anlegen (`queue`), übernehmen mit
  `FOR UPDATE SKIP LOCKED` und Ablaufzeit, senden, bis zu 5 Versuche mit wachsendem Abstand
  (1, 5, 15, 60 Minuten). Ein beim Senden abgebrochener Auftrag geht „zur Prüfung“ und wird
  nicht von selbst wiederholt.
- `backend/app/worker.py`: Schleife im Takt `LH_WORKER_INTERVAL_S` (Standard 60 s); vermerkt
  den letzten Lauf in `app_settings` (`worker_seen`) für die Übersicht unter sys.
- Einzige Auftragsart ist derzeit `version_notice`. Willkommens- und Passwort-Mail gehen direkt
  hinaus, weil sie ein Passwort enthalten (ADR 0015 c).
- Ohne laufenden Worker arbeitet die Anwendung normal; die Aufträge warten dann.

## 7. Daten und Dateien

- Datenbank: 40 Tabellen, siehe [`DATENMODELL.md`](DATENMODELL.md). Schema aus der
  Grundmigration 0001 (ADR 0015 b), weitere Änderungen nur als Alembic-Migration.
- Dateien im Volume `files` unter `/data/files`, außerhalb des Web-Verzeichnisses, mit
  zufälligen Namen: `photos/`, `attachments/`, `signatures/`, `organization/`. Abruf nur über
  die API mit Rechteprüfung (DAT-002).

## 8. Sicherheit und Berechtigungen (Kurzfassung)

- **Default deny:** Jeder Endpunkt prüft Anmeldung und – wo nötig – Rolle oder Recht serverseitig
  (`auth/deps.py`, `permissions.py`). Klientenzugriff nur bei aktiver direkter Zuordnung oder
  aktiver gemeinsamer Gruppe (`access.py`, AUTH-002/003), gleich für Liste, Suche, Detail,
  Export und Dateien (AUTH-010). Einzelheiten: [`ROLLEN_RECHTE.md`](ROLLEN_RECHTE.md).
- **Sitzungen:** serverseitig (`auth_sessions`), im Cookie nur ein zufälliges Token; CSRF-Token;
  Begrenzung fehlgeschlagener Anmeldungen (im Speicher des API-Prozesses).
- **Zwei-Faktor (HL-401, ADR 0017):** `auth_sessions.mfa_passed`; `deps.get_current_session` lässt
  vor der Bestätigung nur `/auth/mfa/verify` zu, bei Pflichtkonten ohne Einrichtung nur
  `/auth/mfa/setup` und `/activate` (Antwort-Header `X-MFA-Required`). TOTP-Schlüssel mit
  AES-GCM verschlüsselt (`core/crypto.py`), Wiederherstellungscodes als Argon2-Hash.
- **Windows-Anmeldung (HL-403, ADR 0020):** `POST /api/auth/kerberos` (SPNEGO) prüft das Ticket
  mit der Keytab (`auth/kerberos.py`, python-gssapi, nur AES, kein NTLM), sperrt Wiederholungen
  über `kerberos_replay` und legt Konten wie die AD-Anmeldung an (`directory_login.provision`).
  Die Keytab ist ein Docker-Secret (`/run/secrets/kerberos.keytab`, nur lesbar).
- **Administrationsrollen (HL-402):** `User.role_names` lässt Administrationsrollen an
  Nicht-Lokalkonten weg; `auth/role_rules.py` lehnt Vergabe an AD-Konten und Mischungen ab.
- **Nur anfügbar:** Trigger in der Datenbank schützen `audit_events`, `client_history`,
  `documentation_versions`, `documentation_addenda` und `signatures`.
- **Logs:** nur technische Metadaten, keine Inhalte, Namen oder Passwörter (SEC-003,
  `core/logging.py`); der Proxy-Container schreibt kein Zugriffslog.
- **Externe Dienste:** E-Mail, AD und WhatsApp sind standardmäßig aus (TECH-006).

## 9. Noch nicht vorhanden (laut Entwicklungsplan)

- Umstellung und Echtbetrieb – 1.0.0 (HL-701–703). `e2e/` enthält seit 0.4.0 die Browser-Tests
  mit Playwright und axe, `e2e/uebernahme/` seit 0.2.0 den Probelauf für Übernahme und Sicherung.

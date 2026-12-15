# Entwicklungsplan

Stand: 15.12.2026 (1.0.0). Grundlage ist Abschnitt 7 von [`ANFORDERUNG_HERAUSLOESUNG.md`](ANFORDERUNG_HERAUSLOESUNG.md).
Die Aufwände sind grobe Schätzungen in Arbeitstagen (AT) und werden hier fortgeschrieben.

Versionen nach „Keep a Changelog“ und Semantic Versioning; die Nummer steht nur in `VERSION`
(HL-003). Version 1.0.0 ist der abgenommene Echtbetrieb. Releases erhalten den Tag `vX.Y.Z`
(HL-007).

## Versionen bis 1.0.0

| Version | Status | Inhalt | Anforderungen | Aufwand |
|---|---|---|---|---|
| 0.1.0 | fertig | Lauffähiges Ziel: Code herausgelöst, Kopplungen gelöst, Grundmigration, PostgreSQL 17, Compose mit Proxy-Container, Betrieb hinter nginx, CI-Grundgerüst | HL-001–007, 101–107, 201–204, 501–506, 508, 509 | 8–12 AT |
| 0.2.0 | fertig, abgenommen mit 1.0.0 | Übernahme der Testdaten mit Probelauf in der CI; Skripte für Betrieb, Sicherung und Wiederherstellung | HL-301–308, 507 | 4–6 AT |
| 0.3.0 | fertig, abgenommen mit 1.0.0 | Zwei-Faktor für die Administration, Sys-Rechte nur lokal, Sys-Pflichtgliederung, Links zu anderen Anwendungen, Navigationsfarbe | HL-401, 402, 404, 405, 409 | 4–6 AT |
| 0.4.0 | fertig, abgenommen mit 1.0.0 | Handbücher in der Anwendung, E-Mail nach TA §8, PWA-Name, mobile Endgeräte, WhatsApp-Anbindung mit Test, Sicherheits-Header, Endpunkt-Test, E2E mit axe, Trivy, Dokumente nach TA §13.2 | HL-406–408, 410–413, 601–603 | 5–8 AT |
| 0.5.0 | fertig, abgenommen mit 1.0.0 | Windows-Anmeldung über Kerberos | HL-403 | 3–5 AT |
| 0.5.1 | fertig, abgenommen mit 1.0.0 | Inbetriebnahme vorbereitet: leere Datenbank statt Übernahme (Nr. 75), Prüfskript für die Sperre in der Quelle, Abnahmeprotokoll | HL-701, 702 | 1 AT |
| 0.5.2 | fertig, abgenommen mit 1.0.0 | Erfahrungen aus der Probeinstallation: Startprüfung für `.env` und Datenbank-Passwort, richtige Verweise auf die Kataloge, Anleitung für nginx auf eigenem Server und selbst signierte Mailzertifikate | HL-507 | 1 AT |
| 0.5.3 | fertig, abgenommen mit 1.0.0 | Update legt Programmdateien für die Container lesbar an; Images setzen die Rechte selbst; CI prüft beides | HL-507 | 0,5 AT |
| 0.5.4 | fertig, abgenommen mit 1.0.0 | Erfahrungen aus der Abnahme M4: Sperre der Windows-Anmeldung je Person statt je Adresse, Ursache bei `invalid_ticket` im Audit-Protokoll, Selbsttest `kerberos-test`, Anleitung Abschnitt 15 überarbeitet | HL-403, 506 | 1 AT |
| 0.5.5 | fertig, abgenommen mit 1.0.0 | Probeinstallation weiterverwenden (Nr. 77): `scripts/fachdaten-entfernen` entfernt Klientendaten und Demokonten, Einstellungen und Konten bleiben; Anleitung 16.4, Abnahme Teil 3 angepasst | HL-701 | 0,5 AT |
| 1.0.0 | **fertig, freigegeben 15.12.2026** | Inbetriebnahme und Echtbetrieb vor dem ERP-Pilot nach `ABNAHME.md`; Sperre von doku in der Quelle (Entfernen dort nach dem Pilot). Lasttest (NFR-001); er fand einen Deadlock unter starker Last, behoben durch eine Begrenzung gleichzeitiger Anfragen | HL-701–703, NFR-001 | 1–3 AT |

Gesamt: **ca. 25–40 Arbeitstage.**

## Zeitplan (Nr. 71 b, c)

- Die Umstellung soll **vor dem ERP-Pilot** stattfinden, weil der Pilot auf der bisherigen
  Instanz weiterläuft.
- Kerberos (0.5.0) gehört wegen des Terminalservers vor 1.0.0.
- Gilt die Reihenfolge streng, kann der ERP-Pilot erst nach 1.0.0 von VAMIREO.doku beginnen.
- Muss der Pilot früher starten, ist eine Umstellung während des Pilots möglich. Sie berührt die
  Quelle dann nur durch den Entzug der doku-Rollen (HL-702): kein neuer Code, keine Ausfallzeit
  für ERP.

## Nach 1.0.0: Angleichung an die TA (HL-801, ADR 0015)

Diese Punkte weichen in 1.0.0 bewusst von TA §2.1 bzw. §14 ab. Sie werden als eigene Versionen
nach 1.0.0 eingeplant; Reihenfolge und Aufwand sind noch nicht geschätzt.

| Thema | Heute | Ziel nach TA |
|---|---|---|
| Oberfläche | React 18 | React 19 |
| Datenabruf | eigene Funktionen in `frontend/src/api.ts` | TanStack Query |
| Hintergrundaufgaben | Worker-Dienst mit eigener Jobtabelle (`mail_jobs`) | Celery mit Redis |
| Backend-Pakete | Struktur der Quelle (ADR 0015 a) | `authz/`, `services/`, `workers/` nach TA §14 |

## Offen

Stand 15.12.2026. Alle Punkte vor 1.0.0 sind erledigt: die Abnahme nach [`ABNAHME.md`](ABNAHME.md),
die [Checkliste vor echten Daten](INSTALLATION.md#checkliste-vor-echten-daten) und der Lasttest
(NFR-001, Testreport 1.0.0). Die Projektleitung hat 1.0.0 am 15.12.2026 freigegeben.

### Nachzutragen

| Punkt | Zuständig |
|---|---|
| Inhalt der Entscheidungen Nr. 1–4 und 6–8 in [`OFFENE_ENTSCHEIDUNGEN.md`](OFFENE_ENTSCHEIDUNGEN.md) (dort als „laut Projektleitung erledigt“ vermerkt) | Projektleitung |
| Datum und Kürzel der Abnahmeprüfungen in [`ABNAHME.md`](ABNAHME.md) (optional) | Projektleitung |
| Tag `v1.0.0` auf dem Merge-Commit des Pull Requests für 1.0.0 (HL-007) | Entwicklung, nach dem Merge |
| Lasttest auf der Hardware der Einrichtung wiederholen, auf einer Testinstanz – nie im Echtbetrieb ([`tools/README.md`](../tools/README.md)) | IT, wenn eine Testinstanz bereitsteht |

### Nach 1.0.0

- Angleichung an die TA (Abschnitt oben, HL-801, ADR 0015).
- Benachrichtigungen per E-Mail (Nr. 72) und Empfängerkreis der Update-Mitteilung (Nr. 73);
  bis dahin als Abweichung geführt (ADR 0018).
- Erprobung der WhatsApp-Anbindung (Nr. 74); bis dahin `LH_WHATSAPP=disabled`.
- Liste der benötigten CSV-Exporte statt SQL-Browser (Nr. 61).
- In der [`ANFORDERUNGSMATRIX.md`](ANFORDERUNGSMATRIX.md) stehen 59 Kennungen „noch ohne Test“,
  davon 44 MUSS (kein Test nennt die Kennung). Für die MUSS-Anforderungen Tests zuordnen oder
  ergänzen.

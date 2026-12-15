# Abnahme von VAMIREO.doku 1.0.0

Stand: VAMIREO.doku 1.0.0 (15.12.2026). Protokoll zur Abnahme nach Abschnitt 6 von
[`ANFORDERUNG_HERAUSLOESUNG.md`](ANFORDERUNG_HERAUSLOESUNG.md). Die automatischen Nachweise stehen im
[`TESTREPORT.md`](TESTREPORT.md); dieses Protokoll ergänzt, was nur auf dem Server der Einrichtung
geprüft werden kann. Die Abnahme führt die Projektleitung durch, mit der IT für Server, AD und Geräte.

Ablauf:
1. VAMIREO.doku nach `INSTALLATION.md` Abschnitte 1–4 und 6 installieren und mit Demodaten befüllen:

   ```bash
   docker compose --env-file .env exec -e LH_ENVIRONMENT=development api python -m app.cli seed-demo
   ```

   Im Betrieb (`LH_ENVIRONMENT=production`) lehnt `seed-demo` Demodaten ab. `-e` setzt den
   Entwicklungsmodus nur für diesen einen Befehl; die laufende Anwendung bleibt im Betriebsmodus.
   Der Befehl gibt das gemeinsame Passwort der Demokonten aus (`demo.admin` Systemadministration,
   `olga.orga` Organisationsadministration, `anna.beispiel`, `bernd.muster`, `carla.leitung`).
   Weil es bekannt ist, die Probeinstallation nur für die Dauer der Abnahme erreichbar lassen; der
   Schritt 3 entfernt die Demokonten.
2. **Teil 1** und **Teil 2** prüfen und abhaken.
3. Fachdaten und Demokonten entfernen (`INSTALLATION.md` 16.4, Nr. 77) – oder leer neu
   installieren (16.1) –, in Betrieb nehmen, dann **Teil 3**.
4. Nach der Freigabe: Version 1.0.0 mit Tag `v1.0.0` (HL-007).

Nur synthetische Daten bis Teil 3 abgeschlossen ist.

**Stand der Abnahme (15.12.2026): abgeschlossen, freigegeben.** Teil 2 ist bis auf M9 (entfällt)
bestanden, wie im [`TESTREPORT.md`](TESTREPORT.md) unter 0.5.4 und 0.5.5 festgehalten. Die
Sichtprüfungen in Teil 1 und alle Punkte von Teil 3 hat die Projektleitung am 15.12.2026 als
erledigt gemeldet und 1.0.0 nach bestandenem Lasttest (NFR-001) freigegeben. Datum und Kürzel der
einzelnen Prüfungen stehen nicht im Repository; die Projektleitung kann sie hier nachtragen.

---

## Teil 1 – Grundausstattung nach TA §15

Spalte „Automatisch“: Nachweis in Tests und CI. Spalte „Auf dem Server“: Sichtprüfung oder Probe
bei der Abnahme.

| | Punkt der TA-Checkliste | Automatisch | Auf dem Server |
|---|---|---|---|
| ☑ | Kopfzeile: Organisationslogo links, Glocke, Zahnrad, Profilbild rechts (TA-K01–K05) | `Header.test.tsx`, E2E | ansehen, hell und dunkel |
| ☑ | Navigation: Reiter Anwendung \| sys, Gruppen, Rechte, einklappbar, mobil als Schublade (TA-N01–N05) | `navigation.test.tsx`, `Sidebar.test.tsx`, `mobil.spec.ts` | ansehen, auch auf dem Telefon |
| ☑ | Navigationsfarbe festgelegt, Kontrast gemessen und dokumentiert (TA-F01–F04) | `navigation-colors.test.ts`, `ARCHITEKTUR.md` §4 | – |
| ☑ | Links zu anderen VAMIREO-Anwendungen pflegbar (TA-Q01–Q04) | `test_system.py` | Link auf VAMIREO eintragen und öffnen |
| ☑ | Sys-Pflichtgliederung vollständig (TA §5.1) | `navigation.test.tsx` | ansehen |
| ☑ | Organisation mit Logo-Upload (TA-O01–O05) | `test_auth.py` | Logo hochladen |
| ☑ | AD-Anbindung mit geprüftem Zertifikat, eine Zugangsgruppe, Verbindungstest (TA-L01–L09) | `test_ad_anmeldung.py` (AD nachgebildet) | Teil 2, M3 |
| – | Gemeinsame Anmeldung über den VAMIREO-Anmeldedienst (TA-SSO01–SSO11) | entfällt: nicht Teil der Herauslösung, Einzelheiten in den TA noch offen (TA-OE-11, `ANFORDERUNG_HERAUSLOESUNG.md` §1) | – |
| ☑ | Windows-Anmeldung (Kerberos), nur AES, ohne Sys-Rechte (TA-SSO19–SSO27) | `test_kerberos.py` (lokaler Test-KDC) | Teil 2, M4 |
| ☑ | Lokale Administration mit nicht abschaltbarer Zwei-Faktor-Anmeldung (TA-P01–P06) | `test_zwei_faktor.py`, `Mfa.test.tsx` | Teil 2, M2 |
| ☑ | E-Mail-Versand mit Warteschlange, Vorlagen, Protokoll (TA-M01–M09) | `test_mail_sys.py`, `test_mailpit.py` (Simulation); Abweichungen Nr. 72, 73 | Teil 2, M5 |
| ☑ | Software-Info mit Release-Stand, Changelog, Handbuch durchsuchbar und druckbar (TA §9) | `test_handbuch.py`, `help.test.tsx` | Suche und Druckansicht ausprobieren |
| ☑ | Als App installierbar auf Android, iOS und PC (TA-W01–W05) | `pwa.test.tsx`, `offline.spec.ts` | Teil 2, M6 |
| ☑ | Sicherheits-Header, Uploads, Audit-Protokoll (TA §12) | `test_proxy_header.py`, `test_attachments.py`, `test_endpunkte.py`, CI-Job `compose` | Teil 2, M1 |
| ☐ | CI grün, Pflichttests vorhanden, Testreport ehrlich (TA §13) | CI-Lauf der Version, `TESTREPORT.md` (1.0.0: CI-Lauf des Pull Requests, siehe Testreport) | – |

## Teil 2 – Manuelle Prüfungen auf dem Server (mit Demodaten)

| | Nr. | Prüfung | Anleitung | Erledigt (Datum, Kürzel) |
|---|---|---|---|---|
| ☑ | M1 | Aufruf über `https://DOMAIN` hinter dem nginx der Einrichtung; Sicherheits-Header kommen **genau einmal** (`curl -sI https://DOMAIN/ \| grep -ci content-security-policy` ergibt 1) | `INSTALLATION.md` §6 | bestanden laut Testreport 0.5.4 (14.12.2026); Datum, Kürzel: ____ |
| ☑ | M2 | Lokale Systemadministration: erste Anmeldung mit Startpasswort, eigenes Passwort, Zwei-Faktor mit Authenticator-App, Wiederherstellungscode notiert | §5 | bestanden laut Testreport 0.5.4 (14.12.2026); Datum, Kürzel: ____ |
| ☑ | M3 | AD: Verbindungstest grün, Anmeldung mit AD-Kennung eines Mitglieds der Zugangsgruppe; Konto außerhalb der Gruppe wird abgewiesen | §13 | bestanden laut Testreport 0.5.4 (14.12.2026); Datum, Kürzel: ____ |
| ☑ | M4 | Windows-Anmeldung auf dem **Terminalserver** und einem **Domänen-PC** ohne Passworteingabe; im Audit-Protokoll `auth.login` mit `method: kerberos` | §15.7 | bestanden laut Testreport 0.5.5 (14.12.2026), Terminalserver und Domänen-PC; Datum, Kürzel: ____ |
| ☑ | M5 | Testmail über den Mailserver der Einrichtung an eine dienstliche Adresse kommt an | §12 | bestanden laut Testreport 0.5.4 (14.12.2026); Datum, Kürzel: ____ |
| ☑ | M6 | App installieren auf **Android**, **iOS** und **PC**; Schnelldokumentation ohne Verbindung erfassen und nach Wiederverbindung übertragen (AT-18, TA-W04) | Benutzerhandbuch Kap. 5 | bestanden laut Testreport 0.5.4 (14.12.2026); Datum, Kürzel: ____ |
| ☑ | M7 | Diktierfunktion: kurzer Text wird auf dem Host in angemessener Zeit erkannt (Nr. 71 e) | `ADMINISTRATION.md` | bestanden laut Testreport 0.5.4 (14.12.2026); Datum, Kürzel: ____ |
| ☑ | M8 | Sicherung mit `scripts/backup`, Ablage außerhalb der VM; Wiederherstellung mit `scripts/restore` auf dem Server, danach Stichprobe (AT-17, TECH-004) | §9 | bestanden laut Testreport 0.5.4 (14.12.2026); Datum, Kürzel: ____ |
| – | M9 | Parallelbetrieb: VAMIREO (mit VAMIREO.erp) läuft auf demselben Host unverändert weiter (HL-508) | §10 | entfällt laut Testreport 0.5.4: doku wird in der Quelle erst nach dem ERP-Pilot entfernt (HL-702) |
| ☑ | M10 | Fachlicher Durchgang der Projektleitung mit Demodaten: Klienten, Dokumentation mit Anhang und Unterschrift, PDF, Gruppenmaßnahme | Benutzerhandbuch | bestanden laut Testreport 0.5.4 (14.12.2026); Datum, Kürzel: ____ |

## Teil 3 – Inbetriebnahme und Freigabe

| | Punkt | Erledigt (Datum, Kürzel) |
|---|---|---|
| ☑ | Fachdaten und Demokonten entfernt nach `INSTALLATION.md` 16.4 (Nr. 77), Audit `fachdaten.removed` vorhanden; oder leer neu installiert nach 16.1 (Nr. 75); bei Übernahme statt dessen 16.2 mit Protokoll ohne Abweichung | erledigt laut Projektleitung, 15.12.2026 |
| ☑ | [Checkliste vor echten Daten](INSTALLATION.md#checkliste-vor-echten-daten) vollständig | erledigt laut Projektleitung, 15.12.2026 |
| ☑ | Erste Sicherung nach der Inbetriebnahme | erledigt laut Projektleitung, 15.12.2026 |
| ☑ | Sperre in VAMIREO: `scripts/check-vamireo-sperre` meldet „doku ist in VAMIREO gesperrt“ (HL-702, `INSTALLATION.md` 16.3) | erledigt laut Projektleitung, 15.12.2026 |
| ☑ | **Freigabe durch die Projektleitung** | 15.12.2026, nach bestandenem Lasttest (NFR-001) |

Nach der Freigabe trägt der Pull Request für 1.0.0 dieses Protokoll in den Testreport ein und setzt
die Version auf 1.0.0 – erledigt mit 1.0.0 (Testreport, Abschnitt „Version 1.0.0“).

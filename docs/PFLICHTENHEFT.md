# Pflichtenheft – Webbasierte Betreuungsdokumentation

> **Herkunft:** Übernommen aus VAMIREO 0.37.5 (Commit `25d33ec`, dort `docs/pflichtenheft.md`). Inhalt unverändert – das Pflichtenheft beschreibt ausschließlich die Betreuungsdokumentation und enthält keine Abschnitte zu VAMIREO.erp oder VAMIREO.project. Die Projektstruktur in §15 ist der ursprüngliche Sollvorschlag; die tatsächliche Struktur dieses Repositorys steht in [`ARCHITEKTUR.md`](ARCHITEKTUR.md), offene Fachentscheidungen (§16) in [`OFFENE_ENTSCHEIDUNGEN.md`](OFFENE_ENTSCHEIDUNGEN.md).

**Auftraggeber:** Lebenshilfe Harzkreis-Quedlinburg gGmbH  
**Arbeitstitel:** LH Betreuungsdokumentation  
**Dokumentenstand:** 1.0 – fachlich-technischer Entwurf zur Prüfung  
**Datum:** 09.11.2026  
**Realisierung:** Eigenentwicklung mit Claude Code, Self-Hosting mittels Docker Compose  
**Vertraulichkeit:** Intern – keine Klientendaten in externen KI-Diensten verwenden

> **Wichtige Einordnung:** Dieses Dokument beschreibt eine eigenständige Neuentwicklung anhand betrieblicher Anforderungen. MICOSnext.Betreuungskraft dient ausschließlich als öffentlich dokumentierte **funktionale Orientierung**. Quellcode, Datenmodelle, Markenauftritt und konkrete Oberflächen von MICOS dürfen nicht übernommen werden. Das Pflichtenheft ist ein zur fachlichen Freigabe vorgesehenes Ausgangsdokument, keine Bestätigung der Rechtskonformität oder Produktionsreife.

## 1. Ausgangslage und Projektziel

Die Lebenshilfe Harzkreis-Quedlinburg gGmbH benötigt eine zentrale, browserbasierte Anwendung für die Dokumentation von Betreuung und Maßnahmen, zunächst für **Außenarbeitsplätze**, perspektivisch auch für **Ambulant Betreutes Wohnen** und **Werkstattbereiche**. Mitarbeitende sollen Dokumentationen unmittelbar nach einer Betreuung am Büro-PC, Tablet oder Smartphone erfassen können. Informationen sollen nachvollziehbar, zeitnah, sicher und entsprechend den jeweiligen Gruppen- und Klientenzuordnungen verfügbar sein.

Die Anwendung wird **auf eigener Infrastruktur** betrieben und darf keine Abhängigkeit von einer externen Software-as-a-Service-Plattform voraussetzen. Sie wird modular erweitert und kann über definierte Schnittstellen künftig an bestehende Systeme angebunden werden. Die fachliche Dateneigentümerschaft bleibt bei der Lebenshilfe.

### 1.1 Erfolgskriterien

- Eine autorisierte Betreuungskraft kann nach Anmeldung in höchstens wenigen Schritten eine Betreuungsdokumentation erstellen, speichern und wiederfinden.
- Mitarbeitende sehen nur die Klienten und Dokumente, für die eine wirksame Berechtigung besteht; unberechtigte API-Aufrufe bleiben ebenfalls gesperrt.
- Ein wiederholter Stammdatenimport ändert ausschließlich tatsächlich geänderte, importverwaltete Felder; Kundennummern mit führenden Nullen bleiben unverändert.
- Einzel- und Gruppendokumentationen sowie Maßnahmennachweise mit Teilnehmern und Unterschriften können vollständig erfasst werden.
- Ein vollständiger Neuaufbau aus Docker-Konfiguration und dokumentiertem Backup ist möglich.

### 1.2 Begriffsabgrenzung

- **Klient:** Betreute Person, eindeutig identifiziert durch eine Kundennummer aus dem führenden Fremdsystem.
- **Mitarbeiter:** Berechtigter Anwender; wahlweise über AD/LDAP oder als lokaler Nutzer verwaltet.
- **Gruppe:** Organisatorische Einheit, der Klienten und Mitarbeiter zugeordnet werden; Mitgliedschaft kann zeitlich begrenzt sein.
- **Betreuungsdokumentation:** Fachlicher Verlaufs-/Besuchsbericht für einen oder mehrere explizit ausgewählte Klienten.
- **Maßnahmennachweis:** Nachweis einer gruppen- oder klientenbezogenen Tätigkeit, beispielsweise einer Belehrung, mit Teilnehmern und gegebenenfalls Quittierung.
- **Schnelldokumentation:** Unvollständiger Entwurf, der später zu einer vollständigen Dokumentation ergänzt und finalisiert wird.
- **Quittierung/Unterschrift:** Erfassung einer gezeichneten Bestätigung; **keine** Behauptung einer qualifizierten elektronischen Signatur nach eIDAS.

## 2. Funktionale Referenz und Abgrenzung

Die öffentlich zugängliche Produktbeschreibung **MICOSnext.Betreuungskraft** nennt mobile Dokumentation, Schnelldokumentation und Umwandlung, Stammdateneinsicht, Aufgaben, Arztbesuche, Filter/Suche, Tätigkeitsquittierung, das Bearbeiten abrechenbarer und nicht abrechenbarer Leistungen sowie KI-Zusammenfassungen. Die Eigenentwicklung übernimmt **diese Funktionskategorien als Anforderungen**, soweit sie für die Lebenshilfe erforderlich sind; fachliche Abläufe und technische Umsetzung werden eigenständig gestaltet.

**Referenz:** https://vrg.de/micosnextbetreuung (abgerufen 09.11.2026).  
**Abgrenzung:** Keine Übernahme von Originalcode, proprietären APIs, geschützten Gestaltungselementen, Logos oder nicht öffentlich dokumentierten Abläufen. Die Schnittstelle zu MICOSkonzept ist **nicht Bestandteil des MVP** und setzt später eine abgestimmte technische Grundlage voraus.

## 3. Umfang und Priorisierung

**MUSS / MVP:** Voraussetzung für den ersten fachlichen Pilotbetrieb.  
**SOLL / Stufe 2:** Funktion nach dem ersten abgesicherten Pilotbetrieb.  
**KANN / Stufe 3:** Perspektivische Erweiterung, nicht stillschweigend in das MVP aufnehmen.

| Funktionsblock | Priorität | Zielstufe |
|---|---|---|
| Anmeldung, Rollen, AD/LDAP, lokale Konten | MUSS | MVP |
| Klienten, Gruppen, Mitarbeiter, Berechtigungen | MUSS | MVP |
| CSV-Neuanlage und delta-basierter Stammdatenabgleich | MUSS | MVP |
| Betreuungsdokumentation und Schnelldokumentation | MUSS | MVP |
| Gruppendokumentation und Maßnahmennachweise | MUSS | MVP |
| Unterschriften, Foto und Dokumenten-Upload | MUSS | MVP |
| Suche, Filter, PDF-Ausgabe, Prüfprotokoll | MUSS | MVP |
| Tätigkeiten, Aufgaben, Arztbesuchsnotizen | SOLL | Stufe 2 |
| Abrechenbar/nicht abrechenbar, Einsatzzeiten, Fahrtstrecken | SOLL | Stufe 2 |
| Entwicklungsziele, Maßnahmenplanung, Auswertungen | SOLL | Stufe 2 |
| On-Premises-Spracherkennung und KI-Zusammenfassung | KANN | Stufe 3 |
| Import/Export zu ERP/MICOS und Abrechnungsübergabe | KANN | Stufe 3 |
| Echte Offline-Bearbeitung mit Synchronisation | KANN | Stufe 3 |

## 4. Benutzergruppen und Berechtigungsmodell

### 4.1 Rollen

| Rolle | Grundrechte | Besonderheiten |
|---|---|---|
| Systemadministrator | Technik, Systemkonfiguration, Benutzer-/Rollenverwaltung | Kein pauschaler Zugriff auf Betreuungsinhalte; fachlicher Zugriff nur als gesonderte, protokollierte Rolle |
| Organisationsadministrator | Gruppen, Zuordnungen, Klientenstammdaten, Import | Kann nur ausdrücklich freigegebene Fachbereiche verwalten |
| Leitung/Fachadministration | Freigegebene Klienten lesen, Dokumentationen prüfen, Berichte | Gruppenumfang bzw. Bereich muss explizit zugeordnet sein |
| Mitarbeiter/Betreuungskraft | Zugeordnete Klienten einsehen, eigene/zugelassene Dokumentationen anlegen und bearbeiten | Zugriff durch direkte Klientenzuordnung oder Mitgliedschaft in einer berechtigten Gruppe |
| Prüfer/Revision | Zeitlich und sachlich begrenzter Lese-/Exportzugriff | Separat zu genehmigen und umfassend zu protokollieren |
| Deaktivierter Benutzer | Kein Login, keine neuen Zugriffe | Verfasste Einträge bleiben mit historischer Urheberkennung erhalten |

### 4.2 Verbindliche Zugriffslogik

**AUTH-001 (MUSS):** Jeder API-Endpunkt und jeder Dateidownload prüft Authentifizierung **und** objektbezogene Autorisierung serverseitig; die Oberfläche allein ist keine Zugriffskontrolle.

**AUTH-002 (MUSS):** Ein Mitarbeiter darf einen Klienten bearbeiten, wenn eine aktive **direkte Zuordnung** oder eine aktive **gemeinsame berechtigte Gruppe** vorliegt. Fachbereiche können zusätzliche Einschränkungen setzen. Berechtigungen sind standardmäßig gesperrt (default deny).

**AUTH-003 (MUSS):** Ein Klient kann mehreren Gruppen und mehreren Mitarbeitern, ein Mitarbeiter mehreren Gruppen und Klienten zugeordnet werden (**n:m**). Einträge enthalten Beginn, optional Ende und Historie; frühere Mitgliedschaften gewähren keine gegenwärtigen Zugriffsrechte.

**AUTH-004 (MUSS):** AD-/LDAP-Benutzer können sich gegen das unternehmensinterne Verzeichnis anmelden. LDAP-Anbindung erfolgt über einen dedizierten, leseberechtigten Service-Account mit verschlüsselter Verbindung (LDAPS/StartTLS mit geprüfter Zertifikatskette) oder über einen vorhandenen, geeigneten OIDC-Vermittler.

**AUTH-005 (MUSS):** Mitarbeiter können **ohne AD-Konto** lokal angelegt werden. Passwörter lokaler Konten sind mit einem aktuellen Passwort-Hashverfahren (z. B. Argon2id) zu schützen. Keine unsicheren Standardkennwörter.

**AUTH-006 (MUSS):** Nur Benutzer mit explizit autorisierter **AD-Administrationsgruppe** dürfen LDAP-Konfiguration, Gruppenmapping, Synchronisierung und Verzeichnis-Zugangsdaten verwalten. Ein allgemeiner Fachadministrator darf dies nicht automatisch. Die Anwendung **ändert keine AD-Objekte**.

**AUTH-007 (MUSS):** AD-Gruppen werden auf Anwendungsrollen bzw. Bereiche gemappt. Bei gesperrten/verlassenen AD-Konten wird der Zugang unterbunden; ein LDAP-Ausfall erteilt keine neuen Berechtigungen. Für bestehende Sitzungen gelten begrenzte Laufzeiten und regelmäßige Rollenaktualisierung.

**AUTH-008 (MUSS):** Sessions mit sicheren, HttpOnly-, Secure- und SameSite-Cookies (oder gleichwertigem Sicherheitskonzept), Logout, Zeitablauf, CSRF-Schutz und Rate-Limiting. Sensible administrative Aktionen werden gesondert protokolliert; MFA für privilegierte Zugänge ist vor Produktivbetrieb sicherzustellen, ggf. über vorgeschalteten Identitätsanbieter.

**AUTH-009 (MUSS):** Organisatorische und technische Admin-Rechte dürfen getrennt vergeben werden; Berechtigungsänderungen werden nachvollziehbar versioniert (wer, wann, was).

**AUTH-010 (MUSS):** Berechtigungen gelten identisch für Listen, Suche, Detailansicht, Export, Anhänge, Vorschaubilder, Signaturen und spätere KI-/Sprachfunktionen. Enumeration durch manipulierte IDs darf keine anderen Klientendaten sichtbar machen.

## 5. Funktionale Anforderungen – Stammdaten und Struktur

**KL-001 (MUSS):** Klientenstammdaten umfassen mindestens: interne UUID, **Kundennummer als Text**, Vorname, Nachname, Geburtsdatum, Geburtsort, Eintrittsdatum, Aktivstatus, Fachbereich, Zeitstempel und Änderungsverlauf. Kundennummern sind innerhalb der Einrichtung eindeutig und nach Erstanlage nicht ohne privilegierten Korrekturprozess änderbar.

**KL-002 (MUSS):** Klienten besitzen ein optionales Profilfoto. Das Bild wird serverseitig auf zulässige Typen, Größe und Inhalte geprüft, in begrenzter Auflösung als geschützte Datei gespeichert und niemals über eine öffentliche statische URL ausgeliefert.

**KL-003 (MUSS):** Klienten besitzen eine eigene Übersicht mit Stammdaten, Gruppen, zugeordneten Mitarbeitern, Dokumentationsverlauf, Anhängen und Aufgaben (sofern freigeschaltet); alle Reiter sind rollenbasiert abgesichert.

**KL-004 (MUSS):** Klienten können archiviert, aber bei vorhandenen Fachdatensätzen nicht unbemerkt physisch gelöscht werden. Lösch-/Aufbewahrungsvorgaben werden durch die Lebenshilfe verbindlich festgelegt.

**KL-005 (SOLL):** Optional erweiterbare, fachlich freizugebende Felder: Besonderheiten, Notfallkontakte, Entwicklungsziele und Berichtsnotizen. Medikamentenangaben sind **nicht** Bestandteil des MVP und erhalten später ein gesondertes Sicherheits-/Berechtigungskonzept.

**GR-001 (MUSS):** Fachbereiche, Gruppen und Zuordnungen können verwaltet werden; Mitarbeitende sehen grundsätzlich alle aktiven Klienten ihrer berechtigten Gruppen sowie direkt zugeordnete Klienten.

**GR-002 (MUSS):** Inaktive Gruppen und Zuordnungen bleiben historisch nachvollziehbar; neue Einträge dürfen nicht mehr in inaktive Gruppen gebucht werden.

**MA-001 (MUSS):** Mitarbeiterprofile mit Name, Kennung, Status, Authentifizierungsart (AD/lokal), Gruppen, Fachbereichen und Rollen. Ein AD-gebundenes Konto wird über stabile Verzeichniskennung zugeordnet, nicht über eventuell wechselnden Anzeigenamen.

### 5.1 CSV-Stammdatenimport

**CSV-001 (MUSS):** CSV-Dateien mit mindestens den Spalten `Kundennummer,Vorname,Nachname,Geburtsdatum,Geburtsort,Eintrittsdatum` werden unterstützt. Varianten in Trennzeichen (Semikolon/Komma), UTF-8-BOM und definierbarem Datumformat werden nach transparenter Vorschau verarbeitet.

**CSV-002 (MUSS):** Die **Kundennummer ist der unveränderliche Fremdschlüssel** des führenden Systems. Import erfolgt als Text, inklusive führender Nullen, z. B. `0815` bleibt `0815`.

**CSV-003 (MUSS):** Ist die Kundennummer unbekannt, wird nach Validierung neu angelegt. Ist sie vorhanden, werden **nur inhaltlich geänderte, importverwaltete Felder** aktualisiert. Alle anderen Felder, Profile, Zuordnungen, Anhänge, Dokumentationen und Signaturen bleiben unangetastet.

**CSV-004 (MUSS):** Beispiel: Bestehender Datensatz `0815;Monika;Meyer;...` wird mit `0815;Monika;Wurst;...` erneut importiert. Ergebnis: **gleicher Klient**, nur Nachname geändert, alle Fachdatensätze unverändert verbunden.

**CSV-005 (MUSS):** Vor dem Import: Mapping-/Validierungsvorschau, Anzahl „neu“, „geändert“, „unverändert“, „fehlerhaft“, Dubletten und Warnungen. Die Ausführung erfolgt erst nach ausdrücklicher Bestätigung durch einen Berechtigten.

**CSV-006 (MUSS):** Dubletten derselben Kundennummer innerhalb einer Datei, ungültige Datumswerte und fehlende Pflichtfelder werden pro Zeile dokumentiert. Fehlerhafte Zeilen werden nicht stillschweigend übernommen. Zulässige Zeilen dürfen nur mit klar erkennbarer Teilimport-Strategie importiert werden.

**CSV-007 (MUSS):** Leere CSV-Felder überschreiben **standardmäßig keine** bestehenden Werte; ein explizit konfigurierter „Feld leeren“-Modus erfordert Vorschau und zusätzliche Bestätigung. Nicht vorhandene Klienten werden nach Import **nicht** automatisch gelöscht oder archiviert.

**CSV-008 (MUSS):** Ein identischer Wiederholungsimport ist idempotent: keine unnötigen DB-Updates, keine doppelten Klienten, keine fachlich falschen Audit-Einträge. Importjob dokumentiert Ersteller, Datei-Checksumme, Zeitpunkt, Zähler, Entscheidungen und Fehlerliste; Rohdateien werden nach definierter Frist sicher entfernt.

**CSV-009 (MUSS):** Import und Export sind auf berechtigte Rollen beschränkt. CSV-/Excel-Formelinjektionen werden beim Export neutralisiert; Massenimport ist hinsichtlich Größe und Datensatzanzahl konfigurierbar.

## 6. Funktionale Anforderungen – Betreuungsdokumentation

**DOK-001 (MUSS):** Für jeden berechtigten Klienten kann eine Betreuungsdokumentation angelegt werden. Pflichtangaben: Klient(en), Datum/Zeitraum, Kategorie, sachlicher Dokumentationstext, Verfasser, Erfassungszeit und Status. Start-/Endzeit sind erfassbar; notwendige Pflichtfelder werden vor Abschluss geprüft.

**DOK-002 (MUSS):** Dokumentationstypen sind getrennt und fachlich eindeutig: `Betreuungsdokumentation`, `Gruppendokumentation`, `Maßnahmennachweis` sowie `Schnelldokumentation` als Entwurfsform. Der Typ bestimmt Pflichtfelder, Teilnehmer und Unterschriftslogik.

**DOK-003 (MUSS):** Eine Schnelldokumentation kann mit minimalem Text und Klientenzuordnung als Entwurf gespeichert und später ohne Datenverlust in eine vollständige Betreuungsdokumentation überführt werden.

**DOK-004 (MUSS):** Eine Gruppendokumentation erfasst eine Maßnahme oder Beobachtung für mehrere explizit ausgewählte Klienten. Die Auswahl ist auf die Zugriffsrechte der erfassenden Person beschränkt. Jeder Teilnehmer ist eindeutig verknüpft; die Gruppendokumentation erscheint in der Ansicht jedes berechtigten Teilnehmers.

**DOK-005 (MUSS):** Maßnahmennachweise dokumentieren z. B. Unterweisungen/Belehrungen in einer Werkstattgruppe. Erfassbar sind Titel, Beschreibung, Veranstaltungsdatum, Verantwortliche, Gruppe, Teilnehmerliste, verwendete Schulungsunterlagen und pro Teilnehmer Teilnahme-/Quittierungsstatus. Die Teilnehmer werden bewusst ausgewählt, nicht ungeprüft aus einer Gruppe übernommen.

**DOK-006 (MUSS):** Entwürfe können von Berechtigten gespeichert, weiterbearbeitet oder verworfen werden. Finalisierte Dokumentationen sind **nicht still überschreibbar**; Korrekturen erzeugen eine neue Version bzw. einen Nachtrag mit Begründung und vollständiger Historie. Bei signierten Einträgen ist eine Nachtragslogik zu verwenden; die ursprüngliche Signatur bleibt mit dem ursprünglichen Inhalt verknüpft.

**DOK-007 (MUSS):** Statusmodell mindestens `Entwurf → Finalisiert → (ggf.) Korrigiert/Nachtrag`; für Nachweise zusätzlich `Quittierung ausstehend / teilweise / vollständig`. Der Wechsel ist transaktional und rollenabhängig.

**DOK-008 (MUSS):** Erfassungszeit (Serverzeit) und fachliches Leistungsdatum sind gesondert gespeichert. Rückdatierungen sind sichtbar, editierbar nur gemäß Rolle und als solche protokolliert.

**DOK-009 (MUSS):** Dokumentationseinträge können kategorisiert und nach Klient, Gruppe, Zeitraum, Art, Verfasser und Status gefiltert werden. Volltextsuche unterliegt derselben objektbezogenen Zugriffskontrolle.

**DOK-010 (MUSS):** Gleichzeitige Bearbeitung wird geschützt, z. B. durch optimistisches Locking mit Versionsnummer und Konflikthinweis, statt Änderungen still zu überschreiben.

**DOK-011 (MUSS):** Anhänge und digital gezeichnete Unterschriften können sowohl einer Einzel- als auch Gruppendokumentation bzw. einem Maßnahmennachweis zugeordnet werden.

**DOK-012 (SOLL):** Strukturierte Einträge für Arztbesuche, aufgewendete Betreuungszeit, durchgeführte Tätigkeiten, Kilometer/Fahrtzeit und Leistungskategorien. Medizinische Informationen sind nur nach gesonderter fachlich-datenschutzrechtlicher Freigabe zu aktivieren.

## 7. Digitale Unterschriften und Quittierungen

**SIG-001 (MUSS):** Mitarbeiter und Klienten können ihre Unterschrift auf Smartphone/Tablet per Finger oder Stift erfassen. Auf Desktopgeräten ist alternativ eine Maus-/Touch-Eingabe möglich.

**SIG-002 (MUSS):** Für jede Unterschrift werden Signierende Person/Rolle, betroffener Dokumentationsstand, Datum/Uhrzeit, Erfassungskontext und kryptografischer Inhalts-Hash gespeichert. Bei Minderjährigen/Vertretung ist perspektivisch eine gesonderte Vertreterrolle vorzusehen, nicht stillschweigend im Namen des Klienten signieren.

**SIG-003 (MUSS):** Unterschriften werden **pro betroffenen Klienten** bzw. Mitarbeiter gespeichert. Eine Gruppenunterschrift darf nicht automatisch für alle Teilnehmer gelten. Nicht unterschriebene Teilnehmer bleiben als offen erkennbar.

**SIG-004 (MUSS):** Nach Signatur darf der bestätigte Inhalt nicht unbemerkt verändert werden. Berichte und PDF-Ausgaben zeigen Signaturstatus und gegebenenfalls nachträgliche Änderungen deutlich an. Gezeichnete Unterschriften werden als geschützte Daten behandelt.

**SIG-005 (MUSS):** Das System bezeichnet diese Funktion als „elektronisch erfasste Unterschrift/Quittierung“; eine qualifizierte elektronische Signatur wird nicht zugesagt. Die fachliche und rechtliche Eignung der Quittierung ist vor Einsatz zu prüfen.

## 8. Dokumente, Fotos, Suchfunktion, Ausgaben

**DAT-001 (MUSS):** Geschützter Upload von mindestens PDF, DOCX, XLSX, JPG und PNG für Klientenakten und einzelne Dokumentationen; weitere Formate nur nach Whitelist-Freigabe. Dateigrenzen als Konfiguration, initial maximal 25 MiB pro Datei.

**DAT-002 (MUSS):** Der Upload prüft tatsächlich erkannten Dateityp, MIME, Größe, Dateinamen und Malware; verdächtige Dateien werden blockiert/quarantänisiert. Dateispeicherung außerhalb des öffentlich ausgelieferten Webverzeichnisses; Download nur über geprüfte API.

**DAT-003 (MUSS):** Jedes Dokument besitzt Dateiname, Dateityp, Größe, Prüfsumme, Ersteller, Uploadzeit, Fachzuordnung, Freigabestatus und Änderungsverlauf. Hochgeladene Dateien dürfen nicht ausführbar sein; Vorschaubilder enthalten keine unberechtigten Metadaten.

**DAT-004 (MUSS):** Fachlich passende Berichte als PDF: Einzelbericht, Verlauf je Klient, Gruppenmaßnahme mit Teilnehmern/Quittierungen. Berichte verwenden hochladbares Organisationslogo und konsistente Kopf-/Fußzeilen; jeder Export trägt Zeitpunkt, erzeugenden Benutzer und Dokument-/Versionskennung.

**DAT-005 (MUSS):** Export, Druck und Massendownload erfordern gesonderte Berechtigungsprüfung, werden auditiert und geben nur zulässige Inhalte aus. Öffentliche Downloadlinks sind verboten.

**DAT-006 (SOLL):** Export aus berechtigten Suchergebnissen als datensparsame CSV/PDF-Liste, optional Vorlagen und Vorlagenverwaltung für häufige Maßnahmen.

## 9. Weitere fachliche Funktionen (Stufe 2/3)

**AUF-001 (SOLL):** Persönliche und gruppenbezogene Aufgaben mit Titel, Fälligkeit, Zuständigkeit, Priorität, Status, optionaler Klientenzuordnung; keine unbefugte Einsicht über Aufgabenlisten.

**LEI-001 (SOLL):** Katalog abrechenbarer/nicht abrechenbarer Tätigkeiten; erfasste Dauer, Mitarbeitende, Bezug zum Klienten, Fahrtkilometer und Quittierung. Die Anwendung markiert Leistungen, erzeugt jedoch im MVP **keine Abrechnungsdaten oder Buchungen**.

**TER-001 (SOLL):** Termine und Arztbesuchsnotizen als strukturiertes Dokumentationselement. Ohne gesonderte Freigabe keine Diagnose-, Medikations- oder Pflegeakte.

**ZIE-001 (SOLL):** Betreuungsziele, Verlauf, Maßnahmen, Evaluationstermine und nachvollziehbare Berichte als gesondertes Modul.

**SPR-001 (KANN):** Spracheingabe vorzugsweise über **lokalen/on-premises Dienst**, erst nach Datenschutzprüfung. Keine ungeprüfte Weitergabe von Sprache/Audiosignalen an Cloud-Dienste; bei Browser-/Betriebssystem-Diktat muss die tatsächliche Verarbeitung transparent gekennzeichnet sein.

**KI-001 (KANN):** On-Premises-Zusammenfassungen aus bereits autorisierten Dokumentationen; kein Zugriff über die bestehenden Rechte hinaus, klare Kennzeichnung maschineller Inhalte, keine automatische fachliche Entscheidung, human-in-the-loop und Protokollierung. Standardmäßig deaktiviert.

**INT-001 (KANN):** Spätere versionierte, dokumentierte REST-/Dateischnittstelle zu ERP- oder MICOS-Systemen mit festgelegtem Datenschutz- und Rechtekonzept; keine implizite API-Kompatibilität mit MICOS behaupten.

**OFF-001 (KANN):** Offline-Modus erst nach eigenständigem Sicherheitskonzept für lokale Verschlüsselung, Geräteverlust, Synchronisationskonflikte und Löschung. **MVP arbeitet online; keine Speicherung sensibler Fachakten im ungeschützten Browser-Cache.**

## 10. Oberfläche und Bedienkonzept

**UI-001 (MUSS):** Responsive Webanwendung für aktuelle Desktop-, Tablet- und Smartphone-Browser; Bedienung im Alltag ohne spezielle App-Installation. Touchflächen, Formulare und Dokumentationseditor sind mobil geeignet.

**UI-002 (MUSS):** Lebenshilfe-Corporate-Design mit Grundfarbe **#0069B4**, zurückhaltenden Farbverläufen und ausreichend kontrastreicher Schrift. Organisation kann ein Logo hochladen, austauschen und entfernen; die Anzeige erfolgt in Weboberfläche und PDF-Ausgaben.

**UI-003 (MUSS):** Startseite mit „Meine Klienten“, „Neue Dokumentation“, „Offene Entwürfe“ und kontextbezogener Suche. Oberfläche zeigt nur tatsächlich berechtigte Daten und Aktionen.

**UI-004 (MUSS):** Verständliche deutsche Bezeichnungen, gut sichtbare Speichern-/Abschließen-Aktionen, klare Validierungsfehler, automatische Warnung bei ungespeicherten Änderungen sowie barrierearme Nutzung (Tastaturbedienung, Labels, Fokus, Kontrast; WCAG 2.2 AA als Zielmaßstab soweit anwendbar).

**UI-005 (SOLL):** Konfigurierbare Schnelleingaben/Textbausteine ohne Übernahme personenbezogener Inhalte zwischen Klienten; Tastaturkürzel bei Desktop-Nutzung.

## 11. Datenmodell (fachlicher Mindestkern)

Die konkrete Datenbankmodellierung erfolgt in der technischen Spezifikation. Mindestentitäten mit eigenen Primärschlüsseln und Audit-Metadaten:

| Entität | Kernfelder / Beziehungen |
|---|---|
| User | UUID, Login, Authentifizierungsquelle, AD Object-ID, Status, Rollen |
| Employee | UUID, Stammdaten, User-Referenz optional, Fachbereich, Status |
| Client | UUID, `customer_number` UNIQUE VARCHAR, Personendaten, Aktivstatus, Foto-Referenz |
| OrgUnit / Group | UUID, Name, Fachbereich, Aktivstatus |
| ClientGroup / EmployeeGroup | n:m-Zuordnung, `valid_from`, `valid_until`, Audit |
| ClientEmployee | direkte n:m-Zuordnung, Gültigkeit, Audit |
| Documentation | UUID, Typ, Inhalt, fachlicher Zeitraum, Status, Autor, Version |
| DocumentationParticipant | UUID, Dokumentation, Klient, Teilnahme, Quittierungsstatus |
| DocumentationVersion | Bezug, Inhaltssnapshot, Vorversion, Zeitpunkt, Änderungsgrund |
| Signature | UUID, Signierender, Dokumentationsversion/Teilnehmer, Prüfsumme, geschützter Dateiverweis |
| FileAttachment | UUID, Klient/Dokumentationsbezug, Metadaten, geschützter Speicherpfad |
| CsvImportJob / CsvImportRow | Prüfsumme, Mapping, Vorschau, Ergebnis, Fehler |
| AuditEvent | Akteur, Aktion, Entität, Objektkennung, Zeitpunkt, sicherheitsrelevante Metadaten |
| Task / Activity | Stufe 2: Aufgabe, Leistung, Arztbesuch, Kilometer, Zeit |

**DB-001 (MUSS):** PostgreSQL mit Migrationen und referenzieller Integrität. Keine Logik, die Kundennummern in Integer umwandelt. Audit- und Versionshistorie dürfen durch normale Benutzer nicht gelöscht/verändert werden.

**DB-002 (MUSS):** Zeitangaben intern als UTC mit Zeitzonenbezug speichern; Anzeige in Europe/Berlin. Eindeutige Indexe, Soft-Delete/Archivierung nach Regeln und dokumentierte Datenmigrationen.

## 12. Nichtfunktionale Anforderungen und Betriebsarchitektur

### 12.1 Zielarchitektur

**TECH-001 (MUSS):** Webanwendung mit sauber getrenntem Frontend, Backend-API und Datenbank. Empfohlene, von Claude Code anfangs technisch zu begründende Referenzarchitektur: **React + TypeScript**, **Python FastAPI**, **PostgreSQL**, asynchroner Hintergrundprozess für Import/Export/Scans, Dateiablage als persistentes Volume. Änderungen an diesem Stack nur über dokumentierte Architekturentscheidung (ADR).

**TECH-002 (MUSS):** Lokales Deployment über `docker compose` auf einer Linux-VM (beispielsweise unter Proxmox). Getrennte Container mindestens für Web, API, DB sowie erforderliche Worker/Scanner. Konfigurierbare Volumes, Healthchecks, Restart-Policies, ausschließlich interne Netze für DB und Dienste. DB-Port nicht öffentlich freigeben.

**TECH-003 (MUSS):** HTTPS über geeigneten lokalen Reverse Proxy, gesicherte Secrets außerhalb des Git-Repositories, klar getrennte Profile für Entwicklung/Test/Produktion. Keine hartkodierten Zugangsdaten, keine Testnutzer oder Demo-Daten in Produktion.

**TECH-004 (MUSS):** Datenbank-Backups **und** Dateianhänge/Signaturen/Schlüssel/konfigurationsrelevante Daten in konsistentem Backup; dokumentierte Restore-Prozedur und regelmäßiger echter Wiederherstellungstest. Ein VM-Snapshot allein gilt nicht als vollständiges Sicherungskonzept.

**TECH-005 (MUSS):** Versionierte Datenbankmigrationen, Update-/Rollback-Anleitung, Umgebungsvariablen als Beispiel ohne echte Werte, nachvollziehbare Release-Tags. Eine produktive Migration erfordert vorher ein konsistentes Backup.

**TECH-006 (MUSS):** Keine Pflichtverbindung zu externen Diensten für den Standardbetrieb. Abhängigkeiten werden dokumentiert; Outbound-Verbindungen für Telemetrie oder KI sind standardmäßig deaktiviert.

**TECH-007 (MUSS):** OpenAPI-Dokumentation für eigene API, modulare Domänenschichten, testbare Schnittstellen und keine Geschäftslogik ausschließlich im Frontend.

### 12.2 Schutzbedarf und IT-Sicherheit

**SEC-001 (MUSS):** Personenbezogene und potenziell besonders schutzbedürftige Daten werden nach **Privacy by Design/Default** verarbeitet. Rollenmodell, Zweckbindung, Datenminimierung, Protokollierung und Aufbewahrung sind vor Go-live mit dem Datenschutzbeauftragten abzustimmen.

**SEC-002 (MUSS):** Schutz gegen OWASP-typische Risiken: IDOR/Broken Access Control, SQL-Injection, XSS, CSRF, SSRF (bei Datei-/URL-Verarbeitung), unsichere Uploads, Massenzugriffe, Session-Diebstahl. Eingaben serverseitig validieren, Ausgaben sicher kodieren und SQL ausschließlich parametrisiert ausführen.

**SEC-003 (MUSS):** Keine fachlichen Inhaltsdaten, Klartext-Passwörter, Signaturbilder oder Klientenstammdaten in Anwendungslogs, Traces, Monitoring-Labels oder CI-Ausgaben. Audit-Logs enthalten erforderliche Metadaten, nicht unnötig den Dokumentationsinhalt.

**SEC-004 (MUSS):** Verschlüsselung bei Übertragung; Schutz der Daten im Ruhezustand durch geeignete Volume-/Hostverschlüsselung und Zugriffstrennung. Sicherer Umgang mit kryptografischen Schlüsseln und Backups.

**SEC-005 (MUSS):** Definierte Lösch-, Sperr-, Berichtigungs- und Auskunftsprozesse; gesetzliche Aufbewahrung bzw. Löschfristen sind **betriebs- und fachseitig festzulegen**, nicht zu erraten. Keine automatische Voll-Löschung historischer Leistungsnachweise durch CSV-Import.

**SEC-006 (MUSS):** Vor Produktivfreigabe: Risikoanalyse, Prüfung einer erforderlichen Datenschutz-Folgenabschätzung (DSFA), Verzeichnis der Verarbeitungstätigkeiten, technisch-organisatorische Maßnahmen (TOM), Rechteprüfung und unabhängiger Sicherheitstest. „Self-hosted“ bedeutet **nicht automatisch** DSGVO-Konformität.

### 12.3 Qualitäts- und Leistungsziele (vorläufige Abnahmevorschläge)

**NFR-001 (MUSS):** Bei typischer Pilotlast von 50 gleichzeitig angemeldeten Nutzern und 10.000 Klienten laden zentrale Ansichten (ohne große Dateien) unter Testbedingungen in 95 % der Fälle innerhalb von **3 Sekunden**. Lasttest mit realistischen, **synthetischen** Daten; Zielwerte vor Go-live verifizieren.

**NFR-002 (MUSS):** Fehler beim Speichern werden verständlich angezeigt und führen weder zu stiller Datenverfälschung noch zu halbfertigen finalisierten Datensätzen.

**NFR-003 (MUSS):** Automatisierte Tests: Unit-Tests für Import und Fachlogik, Integrationstests für Rechte/DB/API, UI-End-to-End-Tests der Kernabläufe und negative Security-Tests. Tests laufen reproduzierbar via Docker bzw. CI.

**NFR-004 (MUSS):** Administrationsdokumentation, Betriebshandbuch, Datenmodell, API-Dokumentation und kurze deutschsprachige Benutzeranleitung sind Teil der Lieferung.

**NFR-005 (SOLL):** RPO-Ziel **24 Stunden** und RTO-Ziel **4 Stunden** als Planungsannahmen; erst nach Prüfung der Betriebsmöglichkeiten und Kritikalität verbindlich festsetzen.

## 13. Verbindliche Abnahmetests (Auszug)

**AT-01 – Gruppenrechte:** Betreuer A ist nur Gruppe G1 zugeordnet, Klient K1 gehört G1, K2 ausschließlich G2 an. A kann K1 sehen und dokumentieren; K2 erscheint weder in Suche noch API, Export oder Download. Zugriff auf K2-ID ergibt 403 bzw. datensparsames 404.

**AT-02 – Direkte Zuordnung:** A ist K3 direkt zugeordnet, aber nicht dessen Gruppe. A kann K3 entsprechend seiner Rolle bearbeiten, ohne andere Gruppenklienten zu sehen.

**AT-03 – LDAP-Berechtigung:** Ein Mitarbeiter ohne AD-Konfigurationsgruppe kann selbst als Fachadministrator keine LDAP-Konfiguration oder Gruppenmapping verändern.

**AT-04 – Lokalkonto:** Ein Mitarbeiter ohne AD-Konto kann lokal angelegt und entsprechend zugeordnet werden; ein deaktiviertes Konto kann sich nicht mehr anmelden.

**AT-05 – CSV-Neuanlage:** CSV-Zeile mit Kundennummer `00815` erzeugt einen Klienten mit exakt diesem textuellen Schlüssel.

**AT-06 – CSV-Namensänderung:** Derselbe Schlüssel mit geändertem Nachnamen aktualisiert ausschließlich den Nachnamen. Dokumentationen, Fotos, Uploads, Mitarbeiter- und Gruppenzuordnungen bleiben erhalten.

**AT-07 – CSV-Idempotenz:** Zweiter Import einer identischen Datei meldet „unverändert“ und erzeugt keine Duplikate oder unnötigen Änderungsereignisse.

**AT-08 – CSV-Fehler:** Zwei Zeilen mit identischer Kundennummer oder ungültigem Datum werden vor Import angezeigt und gemäß definierter Fehlerstrategie zurückgewiesen.

**AT-09 – Schnelldokumentation:** Text wird als Entwurf gespeichert und später mit allen Pflichtdaten zur finalisierten Betreuungsdokumentation umgewandelt.

**AT-10 – Gruppenmaßnahme:** „Belehrung Tischlerei“ mit fünf ausgewählten Teilnehmern und einem PDF-Anhang wird angelegt; Teilnahme- und Quittierungsstand sind für jeden Teilnehmer getrennt sichtbar.

**AT-11 – Unterschriften:** Ein Mitarbeiter und ein Klient signieren mit Touch oder Stift. Nachträgliche Textänderung ist nur als versionierter Nachtrag möglich; ursprünglicher signierter Stand bleibt unverändert.

**AT-12 – Mehrfachrechte:** Klient in G1 und G2 kann von jeweils berechtigten Mitarbeitern gesehen werden, nicht aber von unbeteiligten Gruppen.

**AT-13 – Uploadschutz:** Nicht erlaubte Datei, überschrittene Größe und Malware-Testdatei werden nicht als abrufbarer Anhang freigegeben. Ein fremder Benutzer kann den geschützten Anhang auch mit direkter URL nicht laden.

**AT-14 – PDF-Ausgabe:** Ein berechtigter Benutzer erstellt einen Bericht mit Organisationslogo, Dokumenten-/Versionsnummer, Autor, Erstellungsdatum und sichtbaren Unterschriftsstatus.

**AT-15 – Schreibkonflikt:** Zwei parallele Bearbeitungen desselben Entwurfs enden nicht mit stillem Überschreiben; der zweite Abschluss zeigt einen klaren Konflikt.

**AT-16 – Logging:** Testdokumentation mit erfundenem Text erscheint nicht in technischen Logs, obwohl ein Audit-Eintrag „Dokumentation erstellt“ mit Zeit/Akteur existiert.

**AT-17 – Backup/Restore:** Neues Testsystem wird aus gesicherten Datenbank- und Dateibeständen wiederhergestellt; die referenzierten Signaturen und Anlagen sind vollständig nutzbar und zugriffsgeschützt.

**AT-18 – Mobil:** Mindestens Smartphone-, Tablet- und Desktopansicht unterstützen Anmeldung, Dokumentation, Teilnehmerauswahl, Signatur und PDF-Download ohne horizontales Scrollen in Kernformularen.

**AT-19 – Deployment:** Nach dokumentierter Konfiguration starten `docker compose up -d` und Datenbankmigration erfolgreich; alle Healthchecks sind grün, Daten bleiben nach Container-Neustart erhalten.

**AT-20 – Sicherheit:** Automatisierte API-Tests mit fremden Objekt-IDs, manipulierten Gruppen-IDs und unberechtigten Exportaktionen zeigen keine Datenoffenlegung.

## 14. Arbeitspakete für Claude Code

**P0 – Architektur- und Sicherheitsfundament:** Repository-Struktur, README, Architekturentscheidungen (ADR), Umgebungsprofile, Docker Compose, CI, Datenbank, Migrationen, API-Grundgerüst, Authentifizierungsstrategie und initiale Tests. Noch keine Echtdaten.

**P1 – Identität und Berechtigungen:** Lokale Anmeldung, AD-/LDAP-Anbindung mit sicherem Gruppenmapping, Rollen, Rechteprüfungen, Mitarbeiter-/Gruppenverwaltung; umfassende negative Tests.

**P2 – Klientenstammdaten und Import:** CRUD, Gruppen-/Mitarbeiterzuordnung, Profilfoto, CSV-Validierung, Dry Run, Delta-Updates, Audit-Log und Tests.

**P3 – Dokumentationskern:** Einzel-/Schnell-/Gruppendokumentation, Maßnahmennachweise, Teilnehmerauswahl, Status-/Versionsmodell, Suche und Berechtigungsprüfung.

**P4 – Signatur, Dateien, Berichte:** Signaturcanvas, Signaturbindung, Upload/Scanner, Anhänge, Logo-Konfiguration, PDF-Export.

**P5 – Qualität und Pilot:** Mobile Optimierung, Barrierefreiheit, E2E-Tests, Last-/Security-Tests, Installations-/Restore-Anleitung und fachliche Abnahme.

**P6 – Spätere Module:** Aufgaben, Tätigkeiten/Fahrten, Ziele, strukturierte Arztbesuche; erst nach separater Anforderungsfreigabe KI/Spracherkennung, Offline-Modus und Fremdsystemintegration.

**Verpflichtende Umsetzungsregeln:** Kein Big-Bang-Commit; kleine reviewbare Inkremente; zu jedem Schritt Tests und Migrationen; stabile API-/DB-Verträge; alle kritischen Sicherheitsprüfungen im Backend; synthetische Beispieldaten; Betrieb ohne Drittanbieterzwang; keine Darstellung einer unimplementierten Funktion als fertig. Jede Anforderung erhält im Issue-/Testsystem ihre Kennung.

### 14.1 Definition of Done pro Arbeitspaket

Ein Paket ist nur abgeschlossen, wenn (1) Akzeptanzkriterien erfüllt, (2) positive und negative Tests bestanden, (3) alle relevanten Rollenprüfungen serverseitig umgesetzt, (4) Schemaänderungen migrierbar, (5) Bedienung mobil geprüft, (6) Logs datensparsam und (7) README, Betrieb und offene Risiken aktualisiert sind.

## 15. Projektstruktur (Sollvorschlag)

```text
betreuungsdokumentation/
├── CLAUDE.md                      # Projektregeln für Claude Code
├── docs/
│   ├── pflichtenheft.md           # dieses Dokument
│   ├── architecture.md            # Architektur, Datenflüsse, Berechtigungen
│   ├── security.md                # Threat Model, Berechtigungsmatrix
│   ├── decisions/                 # Architecture Decision Records
│   ├── api.md
│   └── operations.md              # Docker, Backup, Restore, Updates
├── apps/
│   ├── frontend/                  # React, TypeScript
│   └── backend/                   # FastAPI, Domänenmodule
├── infra/
│   ├── compose.yaml
│   ├── compose.dev.yaml
│   └── example.env                # nur Platzhalter!
├── tests/
│   ├── integration/
│   ├── security/
│   └── e2e/
└── README.md
```

Die genaue Struktur darf im Rahmen eines dokumentierten Architekturentscheids angepasst werden. Keine echten `.env`-, Backup- oder Datenbankdateien im Repository.

## 16. Noch verbindlich zu klärende Fachentscheidungen vor Produktivfreigabe

- **Datenschutz:** Rechtsgrundlagen, Rollen für besondere Schutzbedarfe, Aufbewahrungsfristen, Lösch-/Auskunftsverfahren, Erforderlichkeit einer DSFA, Einwilligungs-/Informationsprozesse für Fotos und Unterschriften.
- **Pilot:** Erste Organisationseinheit, geschätzte Benutzer-/Klientenzahl, verantwortliche Fachabnahme, Pilotdauer und Supportprozess.
- **Signaturen:** Welche Maßnahmen müssen von Klienten und/oder Mitarbeitenden quittiert werden? Wie werden Vertretung, Verweigerung und fehlende Unterschriften dokumentiert?
- **LDAP:** Name der berechtigten AD-Gruppe für LDAP-Konfiguration, Verzeichnis-/Gruppenstruktur, Netzwerkpfade, Identitätsmapping und Dienstkonto.
- **Betrieb:** Domain, Zertifikatsverwaltung, Reverse Proxy, Netzsegmentierung, Backup-Speicherort, Wiederherstellungsziele und Patchverantwortung.
- **Fachlicher Datenbestand:** Verbindliche CSV-Datumformate, Dateigrößen, Exportformate, Klassifikation von Arztbesuchen/Leistungen und Freigabegrenzen zwischen Werkstatt/ABW/Außenarbeitsplätzen.

Offene Entscheidungen sind als dokumentierte Konfigurations-/Fachfragen zu führen und **dürfen nicht stillschweigend durch Claude Code erfunden werden**. Technische Entwicklung mit sicheren Voreinstellungen ist möglich; Produktivfreigabe erst nach Klärung.

## 17. Quellen und Hinweise

1. VRG, „MICOSnext.Betreuungskraft“, https://vrg.de/micosnextbetreuung, Stand Abruf 09.11.2026 – funktionale Orientierung.
2. Europäische Union, Verordnung (EU) 2016/679 (DSGVO), insbesondere Art. 5, 9, 25, 32 und 35, https://eur-lex.europa.eu/legal-content/DE/ALL/?uri=CELEX:32016R0679 – rechtlicher Prüfungsrahmen.
3. Bundesamt für Sicherheit in der Informationstechnik (BSI), IT-Grundschutz CON.10 und APP.3.1 – Orientierung zur sicheren Entwicklung und zum Betrieb von Webanwendungen.

**Freigabestatus:** Entwurf. Fachliche, datenschutzrechtliche und technische Freigabe durch die Lebenshilfe vor Produktion erforderlich.

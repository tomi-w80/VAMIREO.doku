# VAMIREO.doku – Benutzerhandbuch

Stand: Version 1.0.0 · 15.12.2026

Dieses Handbuch beschreibt die Arbeit mit VAMIREO.doku so, wie sie in der genannten Version
tatsächlich vorhanden ist. Es wird mit jeder neuen Version ergänzt. Alle Bildschirmfotos zeigen
erfundene Demodaten. Welche Menüpunkte Sie sehen, hängt von Ihren Rollen und Rechten ab – fehlt ein
beschriebener Punkt, haben Sie ihn nicht freigeschaltet. Die Einrichtung und Verwaltung durch die
Systemadministration beschreibt das **Administrationshandbuch**.

> In VAMIREO.doku arbeiten wir mit sensiblen Daten. Geben Sie Ihre Zugangsdaten nie weiter, sperren Sie
> Ihr Gerät, wenn Sie es verlassen, und schreiben Sie nur auf, was für die Betreuung nötig ist.

# Teil A – Grundlagen

## 1. Was ist VAMIREO.doku?

VAMIREO.doku ist die Software der Einrichtung für die Betreuungs- und Maßnahmendokumentation. Sie läuft
als eigene Anwendung unter eigener Adresse. Oben im Menü wechseln Sie über zwei Reiter:

- **doku** – Betreuungs- und Maßnahmendokumentation, Klientenakten, Mitteilungen und – je nach
  Rechten – die fachliche Verwaltung (Klienten, Gruppen, Kontakte, Kataloge).
- **sys** – Verwaltung durch die Systemadministration (Benutzer, Rechte, Organisation, Anbindungen,
  Einstellungen, Audit-Protokoll) und für alle die Info mit Software-Info, Changelog und Handbuch.

Die Warenwirtschaft VAMIREO.erp ist eine eigene Anwendung mit eigener Adresse und eigenem Handbuch.

### Was bedeutet VAMIREO?

Der Name steht für die Werte, nach denen wir arbeiten:

- **V – Verantwortung:** für Menschen und ihre individuellen Bedürfnisse
- **A – Assistenz:** Unterstützung für ein selbstbestimmtes Leben
- **M – Miteinander:** Zusammenarbeit von Klienten, Fachkräften und Angehörigen
- **I – Inklusion:** gleichberechtigte Teilhabe am gesellschaftlichen Leben
- **R – Ressourcen:** Stärken und Fähigkeiten erkennen und fördern
- **E – Entwicklung:** individuelle Förderung und persönliche Fortschritte
- **O – Orientierung:** Struktur, Transparenz und Sicherheit im Alltag

![Die Bedeutung von VAMIREO (auch unter sys → Info → Software-Info)](bilder/vamireo-bedeutung.jpg)

## 2. Anmelden und Abmelden

1. Öffnen Sie die Adresse von VAMIREO.doku im Browser (Sie erhalten sie per E-Mail oder von der Administration).
2. Geben Sie Benutzername und Passwort ein und wählen Sie **Anmelden**.

Auf PC und Tablet steht links die Bedeutung von VAMIREO (Kapitel 1), rechts die Anmeldung. Auf dem
Smartphone erscheint nur die Anmeldung.

![Die Anmeldeseite: links die Bedeutung von VAMIREO, rechts die Anmeldung mit den Links zu Handbuch, Impressum und Datenschutz](bilder/anmeldung.jpg)

**Mit dem Windows-Konto:** Ist Ihr Konto mit dem Active Directory verbunden, melden Sie sich mit Ihrem
Windows-Anmeldenamen (z. B. `mmeyer`) und Ihrem Windows-Passwort an. Ein eigenes VAMIREO-Passwort gibt
es dann nicht; das Passwort ändern Sie wie gewohnt in Windows.

**Windows-Anmeldung ohne Passwort:** Auf dem Terminalserver und auf Rechnern der Einrichtung kann
VAMIREO.doku Sie mit Ihrer Windows-Anmeldung anmelden, ohne dass Sie etwas eingeben. Hat die
Administration das eingerichtet, erscheint auf der Anmeldeseite oben die Schaltfläche **Mit
Windows-Anmeldung anmelden**. Meist geschieht die Anmeldung schon beim Öffnen der Seite von selbst.
Klappt sie nicht, zum Beispiel auf dem Smartphone oder einem privaten Rechner, melden Sie sich wie
gewohnt mit Benutzername und Passwort an. Nach dem **Abmelden** meldet die Seite Sie nicht sofort
wieder an; mit der Schaltfläche geht es bei Bedarf wieder.

![Die Anmeldeseite mit der Schaltfläche „Mit Windows-Anmeldung anmelden“ über der Anmeldung mit Benutzername und Passwort (Demodaten)](bilder/anmeldung-windows.jpg)

**Mit einem VAMIREO-Konto:** Haben Sie ein Startpasswort per E-Mail erhalten, verlangt VAMIREO bei der
ersten Anmeldung ein neues Passwort. Erst danach können Sie arbeiten. Löschen Sie die E-Mail mit dem
Startpasswort anschließend.

**Regeln für Passwörter:** mindestens 12 Zeichen, nicht Ihr Benutzername, keines der häufig benutzten
Passwörter (z. B. „passwort12345“) und nicht nur ein oder zwei Zeichen wiederholt. Ein Satz aus
mehreren Wörtern lässt sich gut merken.

**Zwei-Faktor-Anmeldung:** Wer sie eingerichtet hat (Kapitel 4), gibt nach dem Passwort noch einen
sechsstelligen Code aus der Authenticator-App auf dem Smartphone ein. Ist das Smartphone nicht zur
Hand, gilt stattdessen einer der Wiederherstellungscodes – jeder nur einmal. Für Konten mit
Administrationsrechten ist die Zwei-Faktor-Anmeldung vorgeschrieben (Administrationshandbuch, Kapitel A1).

![Der zweite Schritt der Anmeldung: Code aus der App oder Wiederherstellungscode (Demodaten)](bilder/anmeldung-bestaetigen.jpg)

**Noch keine Berechtigungen:** Erscheint nach der Anmeldung dieser Hinweis, sind für Ihr Konto noch
keine Rollen vergeben. Wenden Sie sich an die Administration und melden Sie sich danach erneut an.

**Abmelden:** unten im Menü **Abmelden**. Nach 30 Minuten ohne Aktivität meldet VAMIREO Sie aus
Sicherheitsgründen automatisch ab.

Unter der Anmeldung und unten im Menü finden Sie **Handbuch**, **Impressum** und **Datenschutz**.
Das Handbuch lässt sich auch ohne Anmeldung öffnen.

## 3. Die Oberfläche

- **Kopfzeile:** links das Logo, in der Mitte der Name der Einrichtung, rechts die
  **Glocke** (Benachrichtigungen), das **Zahnrad** und Ihr **Name** (Mein Profil).
- **Menü links:** oben die Reiter **doku** und **sys**, darunter die Menüpunkte des Bereichs. Das
  Menü ist immer grün – daran erkennen Sie VAMIREO.doku. Gruppen wie „Kataloge“ oder „System“
  klappen Sie mit einem Klick auf; die Gruppe der geöffneten Seite ist immer aufgeklappt. Mit **Menü einklappen** zeigt das Menü
  nur noch Symbole – praktisch auf kleineren Bildschirmen. Am Computer bleiben Kopfzeile und Menü beim
  Scrollen stehen; ist das Menü länger als das Fenster, lässt es sich für sich allein scrollen.
- **Andere VAMIREO-Anwendungen:** Unten im Menü stehen unter „VAMIREO-Anwendungen“ Links zu z. B.
  VAMIREO.erp, sofern die Administration sie eingetragen hat. Sie öffnen sich in einem neuen Tab;
  dort melden Sie sich mit dem Konto der jeweiligen Anwendung an.
- **Info:** Unter sys → **Info** finden alle Software-Info, Changelog und dieses Handbuch.
- **Auf dem Smartphone** öffnen Sie das Menü über **Menü** oben rechts.
- **Benachrichtigungen (Glocke):** Hinweise wie offene Entwürfe; „Keine Hinweise – alles erledigt“,
  wenn nichts ansteht.

## 4. Mein Profil

Über Ihren Namen oben rechts öffnen Sie **Mein Profil**:

- **Farbschema** (hell/dunkel) für dieses Gerät.
- **Profilbild** (freiwillig, JPG, PNG oder WebP) – derzeit sehen nur Sie es.
- **E-Mail-Adresse** (freiwillig). Leitung, Organisations- und Systemadministration erhalten dorthin
  einen Hinweis, wenn VAMIREO.doku auf eine neue Version aktualisiert wurde.
- **Passwort ändern** – nur bei lokalen Konten; Windows-Konten ändern das Passwort in Windows.
- **Zwei-Faktor-Anmeldung** – nur bei lokalen Konten, freiwillig (siehe unten).
- **Meine Gruppen** – über welche Gruppen Sie Zugriff auf Klienten haben.
- **Info und Handbuch** – Software-Info, Changelog und das Handbuch als PDF.

**Zwei-Faktor-Anmeldung einrichten:** Sie brauchen eine Authenticator-App auf dem Smartphone
(z. B. FreeOTP, Aegis oder die App Ihres Passwort-Managers).

1. **Einrichten** und dann **Einrichtung starten** wählen.
2. In der App ein neues Konto hinzufügen und den QR-Code scannen. Geht das nicht, tippen Sie den
   Schlüssel darunter ab.
3. Den sechsstelligen Code aus der App eingeben und **Code bestätigen** wählen.
4. VAMIREO zeigt **zehn Wiederherstellungscodes** – nur dieses eine Mal. Speichern oder drucken Sie
   sie und bewahren Sie sie sicher auf, dann **Weiter**.

![Zwei-Faktor-Anmeldung einrichten: QR-Code und Schlüssel (Demodaten)](bilder/zwei-faktor-einrichten.jpg)

![Die Wiederherstellungscodes werden nur einmal angezeigt (Demodaten)](bilder/wiederherstellungscodes.jpg)

Mit **Neue Wiederherstellungscodes** ersetzen Sie die bisherigen, z. B. wenn nur noch wenige übrig
sind. **Ausschalten** (mit Passwort und Code) ist nur möglich, wo die Zwei-Faktor-Anmeldung nicht
vorgeschrieben ist. Smartphone verloren und keine Codes mehr? Dann setzt die Systemadministration
die Zwei-Faktor-Anmeldung zurück.

Name, Benutzername und Rollen ändert die Administration.

## 5. Als App nutzen und ohne Verbindung arbeiten

VAMIREO.doku lässt sich auf Smartphone, Tablet und PC wie eine App installieren. Die App heißt
„VAMIREO.doku“ und nutzt dieselbe Anmeldung wie die Webseite, auch mit Zwei-Faktor-Anmeldung.

| Gerät | So installieren Sie die App |
|---|---|
| Android (Chrome) | VAMIREO.doku öffnen, Menü ⋮ → „App installieren“ bzw. „Zum Startbildschirm hinzufügen“. |
| iPhone, iPad (Safari) | VAMIREO.doku öffnen, Teilen-Symbol → „Zum Home-Bildschirm“ → „Hinzufügen“. |
| Windows, macOS (Chrome, Edge) | VAMIREO.doku öffnen, in der Adresszeile auf das Symbol „App installieren“ klicken. |

Ohne Verbindung zum Server zeigt VAMIREO.doku die **Schnelldokumentation**: Kurznotizen werden verschlüsselt
auf dem Gerät gespeichert und automatisch übertragen, sobald wieder Verbindung besteht und Sie
angemeldet sind. Alles andere funktioniert nur mit Verbindung. Haben Sie VAMIREO.doku auf dem Gerät noch
nie mit Verbindung geöffnet, erscheint stattdessen die Seite **„Keine Verbindung“** mit dem Link
„Erneut versuchen“.

**Neue Version:** Wurde VAMIREO.doku aktualisiert, erscheint unten der Hinweis **„Neue Version
verfügbar.“** Speichern Sie, was Sie gerade bearbeiten, und wählen Sie dann **„Neu laden“**. Bis dahin
arbeiten Sie mit der bisherigen Version weiter; alte und neue Programmteile werden nie gemischt.

Die App gehört zur Adresse von VAMIREO.doku. Wechselt die Adresse, installieren Sie die App unter der
neuen Adresse neu. Übertragen Sie vorher alle noch nicht gesendeten Schnelldokumentationen – dazu
genügt es, die App mit Verbindung zu öffnen und angemeldet zu sein.

**Umstellung von VAMIREO:** Haben Sie bisher im Bereich doku von VAMIREO dokumentiert, war das ein
Pilotbetrieb. VAMIREO.doku startet voraussichtlich **neu, ohne die Daten aus dem Pilot**: Klienten,
Gruppen und Ihr Konto legt die Administration neu an, Dokumentationen aus VAMIREO – auch noch nicht
gesendete Schnelldokumentationen auf dem Gerät – ziehen nicht mit um. Wie Sie sich anmelden (Windows-
Anmeldung, AD-Kennung oder neues Konto mit Startpasswort), teilt Ihnen die Administration mit dem
Termin mit. Ab dem Termin sehen Sie in VAMIREO den Bereich doku nicht mehr; VAMIREO.erp und
VAMIREO.project nutzen Sie dort wie bisher.

Werden die Daten doch übernommen, kündigt die Administration das an. Dann melden Sie sich unter der
neuen Adresse mit Ihrem **bisherigen** Benutzernamen und Passwort an und senden vorher alle noch
offenen Schnelldokumentationen in VAMIREO (siehe oben).

# Teil B – VAMIREO.doku

## 6. Übersicht

Die Startseite zeigt:

- **Neue Dokumentation** – die vier Arten als Kacheln (siehe Kapitel 9).
- **Dokumentationen durchsuchen** – Volltextsuche.
- **Termine** – Wiedervorlagen und abgelaufene Dokumente aus den Klientenakten.
- **Offene Entwürfe** – Ihre noch nicht abgeschlossenen Dokumentationen.
- **Letzte Ereignisse** – zuletzt abgeschlossene Dokumentationen.
- **Meine Favoriten** – Klienten, die Sie mit dem Stern markiert haben.

![Die Übersicht in VAMIREO.doku (Demodaten)](bilder/doku-uebersicht.jpg)

## 7. Meine Klienten

Sie sehen nur Klienten, die Ihnen über eine Gruppe oder direkt zugeordnet sind.

- Oben fassen Kacheln zusammen, was ansteht: **Fällig** (Dokumente der Klientenakte), **Offene
  Hinweise** (nicht abgeschlossene Entwürfe), **Geburtstage** (14 Tage voraus, 7 zurück) und
  **Favoriten**. Ein Klick filtert die Liste; **Zuletzt geöffnet** zeigt die Klienten, die Sie auf
  diesem Gerät zuletzt aufgerufen haben.
- **Suchen** nach Name oder Kundennummer, **filtern** nach Gruppe.
- Umschalten zwischen **Kachel-** und **Listenansicht**.
- Mit dem **Stern** nehmen Sie einen Klienten in Ihre Favoriten auf.
- Aus der Liste heraus können Sie direkt **Dokumentation erstellen**.

Ein Klick auf den Namen öffnet die **Klientenakte**.

![Meine Klienten in der Kachelansicht (Demodaten)](bilder/meine-klienten.jpg)

## 8. Die Klientenakte

Die Akte hat vier Bereiche:

![Die Klientenakte, Bereich Überblick, mit einem wichtigen Hinweis (Demodaten)](bilder/klientenakte.jpg)

### Überblick

- **Stammdaten** wie Kundennummer, Geburtsdatum, Anschrift, Eintrittsdatum, Fachbereich, Gruppen und
  Bezugsbetreuung.
- **Wichtige Hinweise** – kurz und sachlich, **keine Diagnosen oder Medikamente**; optional mit
  Gültigkeit. Hinweise lassen sich ändern und archivieren.
- **Kontakte & Beteiligte** – z. B. gesetzliche Betreuung, Angehörige, Ärztin; mit Rolle für diesen
  Klienten, Beginn und Ende sowie Kennzeichen **Notfallkontakt**. Neue Kontaktpersonen legt die
  Verwaltung unter sys → Kontakte an.
- **Telefonnummern** mit Zwecken (wofür die Nummer verwendet werden darf) und dem Kennzeichen, ob per
  WhatsApp informiert werden darf.

### Dokumentation

Der **Dokumentationsverlauf** des Klienten. Über **Verlaufsbericht (PDF)** erstellen Sie einen Bericht,
optional für einen Zeitraum (von/bis).

### Dokumente

Dateien zur Akte, z. B. Bescheide oder Verträge: **+ Dokument hochladen** mit Dokumentart, Titel,
Datum, optional **Gültig bis** und **Wiedervorlage am** (erscheint dann unter „Termine“). Erlaubt sind
PDF, Word, Excel, JPG und PNG bis 25 MB; jede Datei wird auf Viren geprüft. Dokumente werden nicht
gelöscht, sondern **archiviert** und lassen sich wiederherstellen.

### Einwilligungen

Je Zweck die zuletzt abgegebene Erklärung: **Erklärung erfassen** (erteilt oder verweigert, Datum,
optional befristet, erklärt durch, unterschriebenes Formular aus „Dokumente“) und **Widerruf
erfassen**. Maßgeblich ist immer die letzte Erklärung.

## 9. Dokumentation erstellen

Wählen Sie **Neue Dokumentation** und die Art:

- **Betreuungsdokumentation** – Verlauf für einen Klienten mit den Feldern *Betreuungsziel /
  Förderziel*, *Durchgeführte Maßnahme*, *Ergebnis / Reaktion* und *Weiterer Handlungsbedarf*.
  Bei gemeinsamer Betreuung tragen Sie **Beteiligte Mitarbeiter** ein, außerdem optional **Beteiligte
  Personen** (z. B. Angehörige).
- **Gruppendokumentation** – mehrere Klienten gemeinsam. Die Gruppe dient nur als Filter; Teilnehmer
  wählen Sie selbst aus, sie werden nie automatisch übernommen.
- **Maßnahmennachweis** – z. B. eine Belehrung mit Teilnehmerliste und Verantwortlichen; die Teilnahme
  kann anschließend quittiert werden.
- **Schnelldokumentation** – ein kurzer Entwurf, den Sie später vervollständigen.

![Eine neue Betreuungsdokumentation mit Diktier-Schaltflächen (Demodaten)](bilder/dokumentation-neu.jpg)

Weitere Angaben: **Datum** (Leistungs- bzw. Veranstaltungsdatum; liegt es in der Vergangenheit, wird die
Dokumentation als nachträglich erfasst gekennzeichnet), Beginn und Ende (optional) und **Kategorie**.

**Diktieren:** Neben den Textfeldern können Sie mit dem Mikrofon sprechen. Die Aufnahme wird nur auf
dem Server von VAMIREO.doku in Text umgewandelt und nicht gespeichert. Beim ersten Mal fragt der Browser nach
dem Mikrofon.

**Speichern:**

- **Entwurf speichern** – Sie können später weiterschreiben (siehe „Offene Entwürfe“).
- **Speichern und abschließen** – danach sind Änderungen nur noch als protokollierte **Korrektur**
  oder als **Nachtrag** möglich.

## 10. Nach dem Abschließen

In der Ansicht einer Dokumentation:

- **Korrigieren (neue Version)** – die abgeschlossene Fassung bleibt unverändert erhalten; die
  Korrektur wird als neue Version mit **Begründung** (Pflicht) gespeichert. Frühere Fassungen lassen
  sich ein- und ausblenden.
- **Nachtrag hinzufügen** – ergänzt etwas, ohne den ursprünglichen Text zu ändern.
- **Unterschriften / Quittierung** – Klienten unterschreiben auf dem Gerät (**Unterschrift
  erfassen**), Mitarbeitende mit **Selbst als Mitarbeiter/in unterschreiben**. Eine Unterschrift gilt
  für die unterschriebene Fassung; danach sind nur noch Nachträge möglich. Beim Maßnahmennachweis zeigt
  die Liste je Teilnehmer, ob quittiert, ausstehend oder verweigert.
- **Dateien anhängen** (PDF, Word, Excel, JPG, PNG bis 25 MB). Nach dem Abschluss angehängte Dateien
  werden gekennzeichnet und können nicht mehr entfernt werden.
- **PDF herunterladen** – die Dokumentation als PDF.
- Ein **Entwurf** lässt sich auch **verwerfen**.

![Eine abgeschlossene Betreuungsdokumentation (Demodaten)](bilder/dokumentation-ansicht.jpg)

## 11. Dokumentationen finden

Unter **Dokumentationen** suchen und filtern Sie nach Text, Klient, Status (eigene Entwürfe,
abgeschlossen, nur korrigierte), Leistungsdatum und „Nur von mir verfasste“.

## 12. Mitteilungen

Nur mit entsprechendem Recht. Mitteilungen gehen per WhatsApp an die Rufnummern, die beim Klienten für
den Zweck der gewählten **Vorlage** freigegeben sind – bei „Notfallinfo“ zusätzlich an die
Notfallkontakte. Wählen Sie den **Empfängerkreis** (Gruppe oder einzelner Klient) und die Vorlage,
prüfen Sie **Empfänger anzeigen** und die **Vorschau des Textes**, dann **Mitteilung senden**. Unter
**Meine gesendeten Mitteilungen** sehen Sie den Status. Ist WhatsApp auf dem Server nicht eingerichtet,
werden Empfänger angezeigt, aber nichts gesendet.

# Teil C – Fachliche Verwaltung (doku)

Diese Seiten stehen im Bereich **doku** und gehören zur Organisationsadministration (bzw. zu den
Rechten, die ihr unter „Rollen und Rechte“ gegeben sind).

## 13. Klienten und Gruppen

Im Menü unter doku → **Klienten & Gruppen**:

- **Klienten** – Stammdaten anlegen und pflegen, archivieren.
- **CSV-Import** – Klienten aus einer CSV-Datei mit Vorschau; erst nach Bestätigung wird gespeichert.
  Kundennummern bleiben Text (führende Nullen bleiben erhalten).
- **Gruppen & Zuordnungen** – Gruppen anlegen und zuordnen: Mitarbeiter/Gruppe, Klient/Gruppe und
  Mitarbeiter/Klient direkt. **+ Zuordnungen anlegen** ordnet viele auf einmal zu; mit **Nur Klienten
  ohne Gruppe** finden Sie nach einem Import schnell die noch nicht zugeordneten.

## 14. Kontakte und Kataloge

- doku → **Kontakte:** **Kontaktpersonen** und **Kontaktrollen** (z. B. Ärztin, gesetzliche Betreuung).
- doku → **Kataloge:** Dokumentarten, Einwilligungszwecke, Rufnummernzwecke, Nachrichtenvorlagen,
  Doku-Kategorien, Fachbereiche. Einträge werden deaktiviert statt gelöscht.

![Die Kataloge im Bereich doku, hier die Fachbereiche (Demodaten)](bilder/kataloge.jpg)

# Teil D – Hilfe

## 15. Handbuch, Info und Changelog

Unter **Info** im Menü (oder Mein Profil → **Info und Handbuch**) finden alle Angemeldeten:

- **Software-Info:** Version von Oberfläche und Server, Helpdesk, Lizenz.
- **Changelog:** was sich mit jeder Version geändert hat, neueste Version oben.
- **Benutzerhandbuch:** dieses Handbuch. Es passt immer zur installierten Version. Ohne Anmeldung
  erreichen Sie es über den Link **Handbuch** unter der Anmeldung oder die Adresse `/handbuch`.
- **Administrationshandbuch:** nur für Konten mit Sys-Rechten.

So arbeiten Sie mit dem Handbuch:

- **Suchen:** Geben Sie oben ein oder mehrere Wörter ein. Die Trefferliste nennt den Abschnitt und
  einen Ausschnitt; die Fundstellen sind markiert. Ein Klick springt zum Abschnitt. Mehrere Wörter
  müssen alle vorkommen.
- **Inhalt:** Das Inhaltsverzeichnis springt zu jedem Kapitel. Jedes Kapitel hat eine feste
  Adresse; **Link kopieren** neben der Überschrift legt sie in die Zwischenablage.
- **Hilfe zu einer Seite:** Das **?** oben rechts auf vielen Seiten öffnet den passenden Abschnitt.
- **Drucken:** **Drucken / als PDF speichern** druckt das ganze Handbuch oder – unter **Umfang** – nur
  ein Kapitel. Im Druck stehen Inhaltsverzeichnis, Version, Datum und Seitenzahlen; Menü und Suche
  entfallen. Als PDF speichern Sie über den Druckdialog des Browsers.

![Das Benutzerhandbuch mit Suche und Inhaltsverzeichnis (Demodaten)](bilder/handbuch.jpg)

# Anhang

## Rollen im Überblick

| Rolle | Bereich | Wofür |
| --- | --- | --- |
| Betreuungskraft | doku | Dokumentieren für die zugeordneten Klienten |
| Leitung | doku | wie Betreuungskraft, zusätzlich z. B. Archivieren und Kataloge pflegen |
| Prüfung/Revision | doku | Lesen und Prüfen |
| Organisationsadministration | doku | Klienten, Gruppen, Kontakte, Kataloge, Fachbereiche |
| Systemadministration | sys | Benutzer, Rollen und Rechte, Organisation, Anbindungen, Einstellungen, Audit-Protokoll |
| Verzeichnis-Administration (AD) | sys | Einstellungen und Test der AD-Anbindung |

Systemadministration und Verzeichnis-Administration sind Administrationsrollen: nur für lokale
Konten, mit Zwei-Faktor-Anmeldung und nicht zusammen mit fachlichen Rollen. Die genauen Rechte der
fachlichen Rollen legt die Systemadministration unter „Rollen und Rechte“ fest.

## Hilfe

Bei Fragen wenden Sie sich zuerst an Ihre Leitung oder Administration. Technische Unterstützung:
VAMIREO@warnecke.cloud. Die installierte Version finden Sie unter Info → Software-Info.

Erscheint die Meldung „Der Server ist gerade ausgelastet. Bitte in einem Moment erneut
versuchen.“, wurde Ihre Anfrage nicht ausgeführt. Warten Sie einen Moment und wiederholen Sie den
Vorgang. Kommt die Meldung öfter, informieren Sie die Administration.

## Änderungen an diesem Handbuch

- **Version 1.0.0** – Echtbetrieb. Anhang „Hilfe“: Meldung „Der Server ist gerade ausgelastet“.

- **Version 0.5.5** – Keine inhaltliche Änderung; nur Betrieb (Fachdaten vor dem Echtbetrieb entfernen).
- **Version 0.5.4** – Keine inhaltliche Änderung; nur Einrichtung und Betrieb der Windows-Anmeldung.
- **Version 0.5.3** – Keine inhaltliche Änderung; nur Betrieb (Update-Skript).
- **Version 0.5.2** – Keine inhaltliche Änderung am Handbuch; in der Anwendung verweisen die Hinweise bei fehlenden Fachbereichen und Nachrichtenvorlagen jetzt richtig auf VAMIREO.doku → Kataloge (Kapitel 14).
- **Version 0.5.1** – Kapitel 5: Hinweis zur Umstellung von VAMIREO angepasst – voraussichtlich Neustart ohne die Daten aus dem Pilot (Nr. 75).
- **Version 0.5.0** – Kapitel 2 „Anmelden und Abmelden“ um die Windows-Anmeldung ohne Passwort auf
  dem Terminalserver und auf Rechnern der Einrichtung ergänzt (neues Bildschirmfoto:
  anmeldung-windows).
- **Version 0.4.0** – Das Handbuch steht jetzt in der Anwendung statt als PDF, durchsuchbar, mit
  Inhaltsverzeichnis und Druckansicht. Es ist in zwei Handbücher geteilt: dieses Benutzerhandbuch
  (bisher Teil A bis C) und das Administrationshandbuch (bisher Teil D „Verwaltung (sys)“). Neues
  Kapitel 15 „Handbuch, Info und Changelog“. Kapitel 5: Installation je Gerät, Seite „Keine
  Verbindung“ und Hinweis „Neue Version verfügbar“; die App heißt jetzt „VAMIREO.doku“. Neues
  Bildschirmfoto: handbuch.

- **Version 0.3.0** – Zwei-Faktor-Anmeldung und Passwortregeln (Kapitel 2 und 4). Kapitel 3 um die
  feste Menüfarbe, die Links zu anderen VAMIREO-Anwendungen und Info ergänzt. Neuer Teil C
  „Fachliche Verwaltung (doku)“ (Kapitel 13 und 14) und Teil D „Verwaltung (sys)“ in der Gliederung
  von VAMIREO.sys: Benutzer und Rechte mit Rollentrennung und Zwei-Faktor-Zurücksetzen (15),
  Organisation (16), Verzeichnisdienst (17), E-Mail-Versand (18), neu Einstellungen (19),
  Audit-Protokoll (20) und Info (21). Rollen im Überblick angepasst. Neue Bildschirmfotos:
  anmeldung-bestaetigen, zwei-faktor-einrichten, wiederherstellungscodes, kataloge, einstellungen,
  audit-protokoll; alle anderen neu aufgenommen.

- **Version 0.2.0** – Kapitel 5 um die Umstellung von VAMIREO ergänzt: welche Daten übernommen werden,
  Anmeldung mit dem bisherigen Passwort, offene Schnelldokumentationen vorher senden. Die Oberfläche
  ist unverändert; Bildschirmfotos unverändert.
- **Version 0.1.0** – Erste Fassung für VAMIREO.doku als eigenständige Anwendung, übernommen aus dem
  Handbuch von VAMIREO 0.37.5. Teile zu VAMIREO.erp und VAMIREO.project entfernt; Teil C
  „Verwaltung (sys)“ mit neuem Kapitel 19 „E-Mail-Versand“; Kapitel 1, 3, 4 und 5 an die eigene
  Adresse angepasst (Neuinstallation der App bei Adresswechsel). Bildschirmfotos neu aufgenommen.

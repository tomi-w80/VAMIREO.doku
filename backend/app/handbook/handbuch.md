# VAMIREO.doku – Handbuch

Stand: Version 0.3.0 · 12.12.2026

Dieses Handbuch beschreibt VAMIREO.doku so, wie es in der genannten Version tatsächlich vorhanden ist.
Es wird mit jeder neuen Version ergänzt. Alle Bildschirmfotos zeigen erfundene Demodaten. Welche
Menüpunkte Sie sehen, hängt von Ihren Rollen und Rechten ab – fehlt ein beschriebener Punkt, haben Sie
ihn nicht freigeschaltet.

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

**Mit einem VAMIREO-Konto:** Haben Sie ein Startpasswort per E-Mail erhalten, verlangt VAMIREO bei der
ersten Anmeldung ein neues Passwort. Erst danach können Sie arbeiten. Löschen Sie die E-Mail mit dem
Startpasswort anschließend.

**Regeln für Passwörter:** mindestens 12 Zeichen, nicht Ihr Benutzername, keines der häufig benutzten
Passwörter (z. B. „passwort12345“) und nicht nur ein oder zwei Zeichen wiederholt. Ein Satz aus
mehreren Wörtern lässt sich gut merken.

**Zwei-Faktor-Anmeldung:** Wer sie eingerichtet hat (Kapitel 4), gibt nach dem Passwort noch einen
sechsstelligen Code aus der Authenticator-App auf dem Smartphone ein. Ist das Smartphone nicht zur
Hand, gilt stattdessen einer der Wiederherstellungscodes – jeder nur einmal. Für Konten mit
Administrationsrechten ist die Zwei-Faktor-Anmeldung vorgeschrieben (Kapitel 15).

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

VAMIREO.doku lässt sich auf Smartphone, Tablet und PC wie eine App installieren (im Browser „Zum
Startbildschirm hinzufügen“ bzw. „App installieren“).

Ohne Verbindung zum Server zeigt VAMIREO.doku die **Schnelldokumentation**: Kurznotizen werden verschlüsselt
auf dem Gerät gespeichert und automatisch übertragen, sobald wieder Verbindung besteht und Sie
angemeldet sind. Alles andere funktioniert nur mit Verbindung.

Die App gehört zur Adresse von VAMIREO.doku. Wechselt die Adresse, installieren Sie die App unter der
neuen Adresse neu. Übertragen Sie vorher alle noch nicht gesendeten Schnelldokumentationen – dazu
genügt es, die App mit Verbindung zu öffnen und angemeldet zu sein.

**Umstellung von VAMIREO:** Haben Sie bisher im Bereich doku von VAMIREO dokumentiert, übernimmt die
Administration Ihre Daten einmalig in VAMIREO.doku: Klienten, Gruppen, Dokumentationen mit Anhängen und
Unterschriften, Dokumente der Klientenakte, Kontakte und Ihr Benutzerkonto. Sie melden sich danach unter
der neuen Adresse mit Ihrem **bisherigen** Benutzernamen und Passwort an; bestehende Anmeldungen gelten
nicht weiter. Senden Sie vor dem angekündigten Termin alle noch offenen Schnelldokumentationen in VAMIREO
(siehe oben) – auf dem Gerät gespeicherte Notizen ziehen nicht mit um.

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

# Teil D – Verwaltung (sys)

Der Bereich **sys** ist in allen VAMIREO-Anwendungen gleich gegliedert: Benutzer und Rechte,
Organisation, Anbindungen, System und Info. Bis auf **Info** ist er der Systemadministration
vorbehalten. Konten mit Administrationsrechten sind immer **lokale Konten** (nicht über das Active
Directory) mit **Zwei-Faktor-Anmeldung**, und sie haben keine fachlichen Rollen: Wer administriert und
auch fachlich arbeitet, hat zwei Konten.

## 15. Benutzer und Rechte

### Benutzer

- **Lokales Konto anlegen** mit E-Mail-Adresse; die Zugangsdaten können per E-Mail verschickt werden.
- **Bearbeiten:** Stammdaten, Rollen, Passwort neu setzen (optional per E-Mail), **Begrüßung noch
  einmal senden** (Adresse, Anmeldename, Rollen, Gruppen – ohne Passwort), Konto sperren.
- **Rollen:** getrennt nach fachlichen Rollen und **Administration**. Administrationsrollen lassen sich
  nur lokalen Konten geben und nicht zusammen mit fachlichen Rollen; VAMIREO.doku lehnt das ab. Die
  eigenen Rollen können Sie nicht erweitern. Konten, die beides haben (z. B. aus der Zeit vor Version
  0.3.0), sind in der Liste mit einem Hinweis markiert – trennen Sie sie in zwei Konten. Eine
  Administrationsrolle an einem Windows-Konto ist unwirksam und sollte entzogen werden.
- **Zwei-Faktor-Anmeldung:** In der Liste steht unter „Anmeldung“, wer sie eingerichtet hat. Beim
  Bearbeiten setzt **Zwei-Faktor zurücksetzen** sie zurück, z. B. bei verlorenem Smartphone; laufende
  Anmeldungen werden beendet. Das eigene Konto setzt eine andere Person zurück.
- **Zuordnungen kopieren:** mehrere Konten markieren und wie ein bestehendes Konto einrichten (Rollen
  und Doku-Gruppen) – mit Vorschau. Administrationsrollen und direkte Klientenzuordnungen werden
  nicht kopiert.
- **Konto löschen:** nur für Konten, die nie produktiv genutzt wurden; sonst nennt VAMIREO.doku die Gründe
  und das Konto wird gesperrt statt gelöscht.
- **Auf AD umstellen** bzw. **AD-Zuordnung lösen** bei Konten, die mit dem Active Directory verbunden
  werden. Konten mit Administrationsrollen bleiben lokal.
- Der **Hinweis auf neue Versionen per E-Mail** geht an Leitung, Organisations- und
  Systemadministration mit hinterlegter Adresse. Ein- und ausschalten lässt er sich unter
  sys → Einstellungen (Kapitel 19).

![Die Benutzerliste (Demodaten)](bilder/benutzer.jpg)

**Erstes Konto der Systemadministration:** legt der Betrieb auf dem Server an (Betriebshandbuch).
Bei der ersten Anmeldung vergeben Sie ein eigenes Passwort und richten die Zwei-Faktor-Anmeldung ein.

### Rollen und Rechte

Je Rolle legen Sie mit Häkchen fest, was erlaubt ist. Änderungen wirken sofort und werden im
Audit-Protokoll festgehalten. Diese Seite pflegt die Systemadministration.

## 16. Organisation

Name und Logo der Einrichtung (erscheinen auf allen PDF-Berichten) sowie **Impressum** und
**Datenschutzerklärung**. Beide Texte sind ohne Anmeldung unter `/impressum` und `/datenschutz`
erreichbar. Die Seite pflegt die Systemadministration; für den Inhalt von Impressum und
Datenschutzerklärung bleibt die Einrichtung verantwortlich.

## 17. Verzeichnisdienst (LDAP)

sys → Anbindungen → **Verzeichnisdienst (LDAP)**:

- **Mitglieder der VAMIREO-Gruppe übernehmen** – mit Rollen oder „wie Benutzer X“; standardmäßig
  erhalten sie eine Begrüßung per E-Mail. Administrationsrollen sind dabei nicht wählbar.
- **Nicht mehr in der VAMIREO-Gruppe** – wer aus der Gruppe entfernt wurde, kann sich sofort nicht
  mehr anmelden und wird nach 30 Tagen auch in VAMIREO.doku gesperrt. **Jetzt abgleichen** startet den
  Abgleich von Hand.
- Einstellungen und **Verbindung testen** sieht nur die Verzeichnisadministration.

## 18. E-Mail-Versand

Nur für die Systemadministration (sys → Anbindungen → **E-Mail-Versand**).

VAMIREO.doku verschickt E-Mails über den Mailserver der Einrichtung: Zugangsdaten für neue Konten,
neue Passwörter, Begrüßungen und den Hinweis auf neue Versionen. Ist der Versand ausgeschaltet,
entstehen keine E-Mails.

**Mailserver:** Tragen Sie Name, Verschlüsselung, Port, Benutzername und Passwort des Postfachs sowie
die Absenderadresse ein, kreuzen Sie **E-Mail-Versand eingeschaltet** an und speichern Sie. Das
Passwort wird verschlüsselt gespeichert und nicht wieder angezeigt; lassen Sie das Feld leer, bleibt
das bisherige erhalten. Solange hier nichts gespeichert ist, gelten die Werte aus der Installation;
der Hinweis über dem Formular sagt, welche gerade gelten. Zertifikatsname, eigene
Zertifizierungsstelle und Zeitlimit stehen unter **Weitere Einstellungen** (Betriebshandbuch).

**Testmail:** Geben Sie eine Adresse ein (leer = Ihre eigene) und wählen Sie **Testmail senden**.
Schlägt der Versand fehl, nennt VAMIREO.doku die Ursache, z. B. Anmeldung, Zertifikat oder
Absenderadresse.

**Vorlagen:** Wählen Sie eine Vorlage, ändern Sie Betreff und Text und speichern Sie. Platzhalter in
doppelten geschweiften Klammern, z. B. `{{name}}`, ersetzt VAMIREO.doku beim Versand; die Liste unter
dem Text nennt alle Platzhalter der Vorlage. Mit „Pflicht“ markierte Platzhalter müssen enthalten
sein – in den Zugangsdaten etwa Benutzername und Passwort. **Vorschau** zeigt die E-Mail mit
Beispielwerten, ohne etwas zu senden. **Standardtext verwenden** stellt den mitgelieferten Text
wieder her.

**Versandprotokoll:** Hinweise auf eine neue Version stellt VAMIREO.doku in eine **Warteschlange**;
der Dienst „worker“ verschickt sie und versucht es bei vorübergehenden Störungen (z. B. Mailserver
nicht erreichbar) bis zu fünfmal mit wachsendem Abstand erneut. Das Protokoll zeigt, wann der
Worker-Dienst zuletzt gelaufen ist, und listet die Aufträge mit Empfänger, Art, Zustand, Versuchen
und Zeitpunkten – ohne Inhalte. Filtern Sie nach **Zustand**, **Art** und Zeitraum (**Von**, **Bis**).

![Der E-Mail-Versand mit Aufträgen in verschiedenen Zuständen (Demodaten)](bilder/mailversand.jpg)

- **wartet** und **wird gesendet:** Der Auftrag ist noch in Arbeit.
- **gesendet**, **unterdrückt** (z. B. Konto inzwischen gesperrt oder ohne passende Rolle) und
  **übersprungen** (keine E-Mail-Adresse hinterlegt) sind erledigt.
- **fehlgeschlagen:** Der Mailserver hat abgelehnt oder alle Versuche sind gescheitert. Der Grund steht
  in verständlicher Form dabei.
- **zur Prüfung:** Der Versand wurde begonnen, aber nicht abgeschlossen (z. B. Neustart während des
  Sendens). Ob die E-Mail angekommen ist, ist unklar.
- **verworfen:** Sie haben den Auftrag verworfen.

Bei „fehlgeschlagen“ und „zur Prüfung“ entscheiden Sie: **Erneut senden** oder **Verwerfen**. Vor dem
erneuten Senden prüft VAMIREO.doku noch einmal, ob die Nachricht noch passt.

Willkommens-E-Mails mit Startpasswort laufen nicht über die Warteschlange: Das Passwort wird nie
gespeichert, die E-Mail geht sofort hinaus. Sie stehen deshalb nicht im Versandprotokoll, sondern im
Protokoll.

## 19. Einstellungen

sys → System → **Einstellungen**, Abschnitt **VAMIREO-Anwendungen:** Links zu den anderen
VAMIREO-Anwendungen der Einrichtung, z. B. VAMIREO.erp. Jede Zeile hat einen Namen und eine Adresse;
mit den Pfeilen legen Sie die Reihenfolge fest, **Anwendung hinzufügen** ergänzt eine weitere.

- Ein Link erscheint unten im Menü erst, wenn eine Adresse eingetragen ist.
- Erlaubt sind nur Adressen mit `https://`. Anmeldedaten werden nicht übergeben – in der anderen
  Anwendung meldet man sich mit deren Konto an.
- Nach dem **Speichern** erscheinen die Links nach dem nächsten Neuladen der Seite. Jede Änderung
  steht mit dem vorherigen und dem neuen Stand im Audit-Protokoll.

![Die Einstellungen mit den Links zu anderen VAMIREO-Anwendungen (Demodaten)](bilder/einstellungen.jpg)

Abschnitt **Hinweis auf neue Versionen:** Ist das Häkchen gesetzt, erhalten nach einem Update alle
aktiven Konten mit der Rolle Leitung, Organisations- oder Systemadministration und hinterlegter
E-Mail-Adresse einmalig eine E-Mail mit Version und Neuerungen. Darunter steht, wie viele Empfänger
eine Adresse haben, wie viele nicht und welche Version zuletzt gemeldet wurde. Ohne eingeschalteten
E-Mail-Versand (Kapitel 18) geht nichts hinaus.

## 20. Audit-Protokoll

sys → System → **Audit-Protokoll:** Wer hat wann was getan – Anmeldungen (auch fehlgeschlagene),
Zwei-Faktor-Bestätigungen, Änderungen an Benutzern, Rollen, Rechten und Einstellungen sowie fachliche
Aktionen wie das Abschließen einer Dokumentation. Neueste Einträge stehen oben.

- **Aktion** filtert nach einer Aktion oder einem ganzen Bereich (z. B. alle aus „Anmeldung“),
  **von** und **bis** nach dem Zeitraum.
- Ein Klick auf den **Namen** zeigt nur die Einträge dieser Person; **Filter aufheben** zeigt wieder alle.
- Das Protokoll enthält nur Kennungen und Metadaten – keine Dokumentationstexte, Namen von Klienten
  oder Passwörter. Lange Angaben wie „vorher/nachher“ klappen Sie mit einem Klick auf.
- Einträge lassen sich nicht ändern oder löschen.

![Das Audit-Protokoll mit Filtern (Demodaten)](bilder/audit-protokoll.jpg)

## 21. Info

sys → **Info** sehen alle Angemeldeten, auch ohne Administrationsrechte. Dasselbe erreichen Sie über
Mein Profil → **Info und Handbuch**.

- **Software-Info:** Version von Oberfläche und Server, Helpdesk, Lizenz.
- **Changelog:** was sich mit jeder Version geändert hat.
- **Handbuch:** dieses Handbuch als PDF in einem neuen Tab.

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
VAMIREO@warnecke.cloud. Die installierte Version finden Sie unter sys → Info → Software-Info.

## Änderungen an diesem Handbuch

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

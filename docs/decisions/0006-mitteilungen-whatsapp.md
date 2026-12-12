# ADR 0006 – Mitteilungen per WhatsApp über die offizielle Business-Plattform

> Übernommen aus VAMIREO 0.37.5; Nummer beibehalten.

- **Status:** Angenommen (Entscheidung der Projektleitung, 13.11.2026; für die Kommunikation mit
  Klienten per WhatsApp besteht in der Einrichtung eine Regelung)
- **Datum:** 2026-11-13
- **Bezug:** TECH-003, TECH-006, SEC-001, SEC-003, SEC-006, AUTH-001, AUTH-002, AUTH-010;
  offene Fragen Nr. 31 und 32

## Kontext
Klienten, Angehörige und gesetzliche Betreuer sollen kurzfristig informiert werden können
(z. B. „Fahrdienst fällt wegen Glatteis aus“) – einzeln oder für eine ganze Gruppe. Viele
Klienten sind praktisch nur über WhatsApp erreichbar.

Das widerspricht zunächst zwei Grundsätzen: keine Pflichtverbindung zu externen Diensten
(TECH-006) und keine Klientendaten bei externen Anbietern. WhatsApp ist ein Dienst von Meta.

## Entscheidung
1. **Abschaltbares Zusatzmodul.** Standard ist `LH_WHATSAPP=disabled`: VAMIREO baut dann
   keine Verbindung zu Meta auf und funktioniert vollständig. TECH-006 bleibt für den
   Standardbetrieb erfüllt.
2. **Nur der offizielle Weg:** WhatsApp Business Platform (Cloud API von Meta). Inoffizielle
   Gateways (ferngesteuertes WhatsApp Web) werden nicht verwendet – sie verstoßen gegen die
   Nutzungsbedingungen und sind für eine Einrichtung nicht tragfähig.
3. **Rufnummern mit Zwecken** (Katalog „Rufnummernzwecke“: Kontakt, Notfallinfo,
   Terminmitteilung, Marketing; erweiterbar). Eine Nummer erhält nur Mitteilungen der Zwecke,
   die an ihr vermerkt sind, und nur mit dem Kennzeichen „darf per WhatsApp informiert werden“.
   Rufnummern werden als Text im Format E.164 gespeichert.
4. **Empfänger:** Rufnummern des Klienten für den Zweck; beim Zweck **Notfallinfo** zusätzlich
   alle Kontaktpersonen, die beim Klienten als **Notfallkontakt** gekennzeichnet sind, deren
   Beziehung aktuell gilt und die selbst die WhatsApp-Freigabe haben.
5. **Wer sendet:** Recht `messages.send` (Startwert: Betreuungskraft, Leitung,
   Organisationsadministration) – ausschließlich für Klienten, auf die der Absender Zugriff hat;
   bei Gruppen nur die zugänglichen Klienten der Gruppe.
6. **Nur freigegebene Vorlagen.** Meta verlangt für Nachrichten, die von der Einrichtung
   ausgehen, vorab freigegebene Vorlagen. VAMIREO hinterlegt je Vorlage den Namen bei Meta, den
   Text und den Zweck (Recht `messages.templates.manage`). Der Absender füllt nur Platzhalter.
7. **Inhalte ohne Klientenbezug.** Die Texte sind allgemeine Informationen. Die Oberfläche weist
   darauf hin; Namen oder Gesundheitsangaben gehören nicht in Mitteilungen.
8. **Zustellstatus** über signierte Rückmeldungen von Meta (`/api/webhooks/whatsapp`,
   HMAC-SHA256 mit dem App-Geheimnis). Ohne gültige Signatur wird nichts angenommen.
   **Eingehende Antworten werden nicht gespeichert** – die Entscheidung dazu steht aus (Nr. 32).
9. **Protokoll:** Jeder Versand wird als Vorgang mit Absender, Zeit, Vorlage, Text und
   Empfängerliste gespeichert (Nachweis, wer wen informiert hat). Logs und Prüfprotokoll
   enthalten weder Rufnummern noch Texte.
10. **Zugangsdaten** (`LH_WHATSAPP_TOKEN`, `LH_WHATSAPP_APP_SECRET`) stehen nur in `.env`.

## Was dabei an Meta geht
Je Nachricht: die Rufnummer des Empfängers, der Name der Vorlage und die Werte der Platzhalter.
Meta kann daraus ableiten, dass diese Rufnummer Mitteilungen der Einrichtung erhält. Namen von
Klienten, Akteninhalte oder Dokumentationen werden nicht übertragen.

## Konsequenzen
- Voraussetzungen bei Meta: Unternehmenskonto, WhatsApp-Business-Konto, eigene Rufnummer,
  dauerhaftes Zugriffstoken, freigegebene Vorlagen. Nachrichten kosten je nach Kategorie Geld.
- Der Server braucht ausgehend `graph.facebook.com` (HTTPS) und muss für die Zustellmeldungen
  unter `/api/webhooks/whatsapp` aus dem Internet erreichbar sein.
- Die Verarbeitung gehört ins Verzeichnis der Verarbeitungstätigkeiten und in die TOM;
  Auftragsverarbeitung und Drittlandtransfer sind mit dem Datenschutzbeauftragten zu regeln
  (SEC-006). Die Kennzeichen „Zweck“ und „WhatsApp“ an der Rufnummer dokumentieren die
  Zustimmung der betroffenen Person; ob für einzelne Zwecke (insbesondere Marketing) eine
  förmliche Einwilligung im Einwilligungsmodul nötig ist, ist offen (Nr. 32).
- Der Versandweg ist austauschbar gebaut (`app/messaging`): SMS oder andere Dienste lassen sich
  später als weitere Wege ergänzen.
- Gegen die echte Schnittstelle von Meta wurde in der Entwicklung nicht getestet (keine
  Zugangsdaten); Tests laufen gegen einen nachgebauten Server mit dem dokumentierten Format.

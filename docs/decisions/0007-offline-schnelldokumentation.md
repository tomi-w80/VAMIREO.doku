# ADR 0007 – Schnelldokumentation ohne Verbindung (Offline)

> Übernommen aus VAMIREO 0.37.5; Nummer beibehalten.

- **Status:** Angenommen (Anforderung der Projektleitung, 15.11.2026)
- **Datum:** 2026-11-15
- **Bezug:** Pflichtenheft §13 P6 (Offline-Modus nur nach separater Anforderungsfreigabe),
  SEC-001, SEC-003, AUTH-001, AUTH-002, DOK-008; offene Frage Nr. 35

## Kontext
Im Arbeitsalltag ist der Mobilfunkempfang oft schlecht. Mindestens die Schnelldokumentation
muss dann funktionieren, sonst gehen Beobachtungen verloren. Ein Offline-Modus bedeutet aber,
dass Klientendaten auf dem Gerät liegen – das Pflichtenheft verlangt dafür eine eigene Freigabe.

## Entscheidung
1. **Nur die Schnelldokumentation** arbeitet ohne Verbindung. Alle anderen Bereiche brauchen
   den Server – dort wird weiterhin nichts auf dem Gerät gespeichert.
2. **Was auf dem Gerät liegt** (Browser-Datenbank IndexedDB, je Gerät und Browser):
   - Name des zuletzt angemeldeten Benutzers, Name der Organisation,
   - die Liste der **eigenen** Klienten mit Name und Kundennummer (für die Auswahl),
   - noch nicht übertragene Kurznotizen („Ausgang“).
   Keine Akteninhalte, Dokumentationen, Fotos, Rufnummern oder Zugangsdaten.
3. **Verschlüsselt:** AES-GCM mit einem nicht auslesbaren Schlüssel (Web Crypto,
   „non-extractable“), der in derselben Browser-Datenbank liegt. Das schützt gegen das
   Auslesen der gespeicherten Dateien, **ersetzt aber nicht die Gerätesperre**.
4. **Befristet:** Profil und Klientenliste gelten höchstens **12 Stunden** nach dem letzten
   Kontakt zum Server und werden danach gelöscht. Beim **Abmelden** werden sie sofort gelöscht.
   Nicht übertragene Notizen bleiben erhalten, bis sie übertragen oder bewusst gelöscht sind.
5. **Start ohne Verbindung:** Ist der Server beim Öffnen nicht erreichbar und liegt ein
   gültiges Profil vor, erscheint eine eingeschränkte Ansicht nur mit der Schnelldokumentation.
   Eine Anmeldung ist ohne Server nicht prüfbar; deshalb die Frist aus Punkt 4.
6. **Übertragung:** automatisch, sobald Verbindung besteht und der Benutzer angemeldet ist
   (beim Start, bei Rückkehr der Verbindung, danach jede Minute), sowie per Knopf. Notizen
   werden als normale Entwürfe angelegt und durchlaufen dieselben Prüfungen (Zugriff auf den
   Klienten, Berechtigungen) wie online.
7. **Keine Dubletten:** Jede Notiz trägt eine vom Gerät vergebene Kennung (`client_ref`).
   Der Server legt je Benutzer und Kennung nur eine Dokumentation an – auch wenn die
   Übertragung wiederholt wird (Migration 0015).
8. **Nichts geht still verloren:** Bei fehlender Verbindung, abgelaufener Sitzung oder
   Serverfehler bleiben Notizen im Ausgang. Lehnt der Server eine Notiz ab (z. B. kein Zugriff
   mehr auf den Klienten), bleibt sie mit Begründung sichtbar.
9. **Datum:** Als Leistungsdatum gilt der Tag, an dem die Notiz geschrieben wurde. Wird später
   übertragen, erscheint das wie bisher als Rückdatierung (DOK-008). Das Prüfprotokoll
   kennzeichnet offline erfasste Notizen (`offline: true`), ohne Inhalt.
10. **Trennung je Benutzer:** Notizen sind an den Benutzer gebunden; andere Personen am
    selben Gerät sehen sie nicht.

## Konsequenzen
- Die Oberfläche startet nach dem ersten Besuch auch ohne Netz (Service Worker speichert
  ausschließlich Programmdateien, nie Antworten der API).
- Spracherfassung steht ohne Verbindung nicht zur Verfügung (sie läuft auf dem Server).
- Geräte, auf denen offline gearbeitet wird, brauchen eine **Gerätesperre**; verlorene Geräte
  sind zu melden. Das gehört in die TOM (SEC-006).
- Läuft die Sitzung während der Offline-Zeit ab (30 Minuten ohne Kontakt), ist nach Rückkehr
  der Verbindung eine neue Anmeldung nötig; die Notizen werden danach übertragen.
- Eine Ausweitung auf weitere Bereiche (Lesen von Akten, vollständige Dokumentationen) würde
  deutlich mehr Daten auf dem Gerät bedeuten und braucht eine eigene Entscheidung.

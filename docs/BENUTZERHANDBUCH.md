# Benutzerhandbuch

Stand: VAMIREO.doku 0.1.0 (in Arbeit).

Das Handbuch für Anwender liegt **in der Anwendung** und passt immer zur installierten Version.
Diese Seite sagt nur, wo es steht und was es enthält; den Inhalt bitte nicht hier doppelt pflegen.

## Wo das Handbuch liegt

| | |
|---|---|
| Quelle | `backend/app/handbook/handbuch.md` (Markdown) |
| Bilder | `backend/app/handbook/bilder/` – Bildschirmfotos nur mit Demodaten, Bildunterschrift mit „(Demodaten)“ |
| Abruf | als PDF unter `/api/handbook.pdf`, **ohne Anmeldung** (Nr. 49) |
| In der Oberfläche | Link **Handbuch** unter der Anmeldung und unten im Menü |
| Erzeugung | `backend/app/handbook/render.py` (PDF mit ReportLab, je Tag zwischengespeichert) |

Ein Test (`backend/tests/test_handbuch.py`) prüft, dass der Stand im Handbuch („Stand: Version …“)
zur Version in `VERSION` passt.

## Aufbau

| Teil | Kapitel | Inhalt |
|---|---|---|
| **Teil A – Grundlagen** | 1–5 | Was ist VAMIREO.doku?, Anmelden und Abmelden, die Oberfläche, Mein Profil, als App nutzen und ohne Verbindung arbeiten |
| **Teil B – VAMIREO.doku** | 6–12 | Übersicht, Meine Klienten, die Klientenakte, Dokumentation erstellen, nach dem Abschließen, Dokumentationen finden, Mitteilungen |
| **Teil C – Verwaltung (sys)** | 13–19 | Klienten und Gruppen, Kontakte und Kataloge, Organisation, Rollen & Rechte, Benutzer, Active Directory, E-Mail-Versand |
| **Anhang** | – | Rollen im Überblick, Hilfe, Änderungen an diesem Handbuch |

## Pflege

Bei jeder für Anwender sichtbaren Änderung wird das Handbuch im selben Pull Request ergänzt
(CLAUDE.md):
- Kapitel anpassen, nur beschreiben, was tatsächlich vorhanden ist;
- „Stand: Version …“ setzen und unter „Änderungen an diesem Handbuch“ eintragen;
- neue oder geänderte Masken als Bildschirmfoto mit Demodaten aufnehmen
  (`tools/handbuch_demodaten.py`, `tools/handbuch-bilder.cjs`) und jedes Bild vor dem Einchecken
  ansehen.

## Geplant

Nach HL-406 (Version 0.4.0) entfällt das PDF-Handbuch. Statt dessen zeigt die Anwendung zwei
Handbücher als Markdown an – durchsuchbar, mit Inhaltsverzeichnis und Druckansicht:
- dieses Benutzerhandbuch (heute Teil A und B),
- die Administration ([`ADMINISTRATION.md`](ADMINISTRATION.md), heute u. a. Teil C).

Bis dahin gilt das PDF-Handbuch unter `/api/handbook.pdf`.

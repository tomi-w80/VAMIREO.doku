# Betriebsskripte

Für den Server von VAMIREO.doku (HL-507, TA-B05). Alle Skripte laufen aus dem Wurzelverzeichnis der
Arbeitskopie heraus und zeigen mit `-h` ihre Hilfe. Schritte und Hintergründe:
`docs/INSTALLATION.md` (Abschnitte 3–5, 8, 9 und 16), Verschlüsselung: ADR 0016.

| Skript | Zweck |
|---|---|
| `install --url https://DOMAIN [--nur-konfiguration]` | `.env` und Passphrase anlegen (Geheimnisse zufällig), bauen, starten |
| `create-admin vorname.nachname --name "…"` | erstes Administratorkonto bei der Inbetriebnahme mit leerer Datenbank (nicht nach einer Übernahme); zeigt ein Startpasswort einmal an |
| `reset-2fa benutzername` | Notfallweg: Zwei-Faktor-Anmeldung eines Kontos zurücksetzen |
| `update [vX.Y.Z] [--ohne-sicherung]` | sichern, Tag auschecken, neu bauen, starten |
| `backup [ordner]` | verschlüsselte Sicherung von Datenbank und Dateiablage nach `backups/` |
| `restore DATEI [--ja]` | Sicherung prüfen und Datenbank und Dateiablage ersetzen |
| `uninstall [--alles] [--ja]` | Dienste entfernen; mit `--alles` auch Datenbank und Dateien |
| `export-from-vamireo --quelle DIR --ziel DATEI` | auf dem Server von VAMIREO 0.37.5: Übergabedatei erstellen |
| `import-from-vamireo DATEI [--behalten]` | im Ziel: Übergabedatei einspielen, Protokoll nach `protokolle/` |
| `check-vamireo-sperre --quelle DIR` | auf dem Server von VAMIREO, nur lesend: prüft, dass kein Konto mehr eine doku-Rolle hat (HL-702) |
| `fachdaten-entfernen` | auf dem Server von VAMIREO.doku, vor dem Echtbetrieb: entfernt Klientendaten und Demokonten nach Vorschau, Bestätigung und Sicherung; Einstellungen und Konten bleiben (Nr. 77) |

Gemeinsame Funktionen stehen in `lib.sh`. Die Tabellenliste der Übernahme steht in
`uebernahme-tabellen.txt`; ein Test vergleicht sie mit der Anwendung.

Für Tests lassen sich über Umgebungsvariablen eine andere `.env` (`DOKU_ENV_FILE`), zusätzliche
Compose-Dateien (`DOKU_COMPOSE_FILES`), eine Auswahl der Dienste (`DOKU_SERVICES`), eine andere
Passphrase-Datei (`DOKU_BACKUP_PASSPHRASE_FILE`) und ein anderer Sicherungsordner
(`DOKU_BACKUP_DIR`) setzen; `DOKU_BUILD=0` startet ohne Bauen. Den Probelauf der CI beschreibt
`e2e/uebernahme/probelauf.sh`.

# ADR 0005 – Spracherfassung mit Whisper auf dem eigenen Server

> Übernommen aus VAMIREO 0.37.5; Nummer beibehalten.

- **Status:** Angenommen (Freigabe Projektleitung nach Rücksprache mit dem Datenschutzbeauftragten, 11.11.2026)
- **Datum:** 2026-11-11
- **Bezug:** Pflichtenheft §13 P6 (Spracherkennung nur nach separater Anforderungsfreigabe),
  TECH-001, TECH-002, TECH-006, SEC-001, SEC-003, AUTH-001; offene Frage Nr. 27

## Kontext
Mitarbeitende sollen Dokumentationstexte diktieren können. Diktiert werden Inhalte über
Klienten. Die Spracherkennung der Browser (Web Speech API in Chrome/Edge) sendet die Aufnahme an
Google bzw. Microsoft – das widerspricht „keine Klientendaten in externen KI-Diensten“ und
TECH-006 und scheidet deshalb aus.

## Entscheidung
1. **Eigener Container `stt`** (`stt/`) mit **faster-whisper** (MIT-Lizenz, Whisper-Modell
   von OpenAI, MIT) auf der CPU. Das Modell wird **beim Bauen des Images** einmalig von
   huggingface.co geladen und ist Teil des Images.
2. **Kein Internetzugang zur Laufzeit:** Der Container hängt nur am internen Netz `intern` (in VAMIREO: `backend`),
   läuft ohne Schreibrechte (`read_only`), ohne Linux-Capabilities und als Nicht-root.
   Telemetrie der Hilfsbibliothek onnxruntime ist abgeschaltet (`ORT_DISABLE_TELEMETRY=1`).
3. **Nichts wird gespeichert:** Der Browser nimmt mit `MediaRecorder` auf und sendet die Aufnahme
   an `POST /api/speech/transcribe`. Die API reicht sie im Arbeitsspeicher an `stt` weiter und
   gibt nur den Text zurück. Weder Aufnahme noch Text werden auf dem Server abgelegt; der Text
   steht danach im Textfeld und wird wie getippter Text erst mit dem Speichern der Dokumentation
   übernommen. Die Mitarbeitenden prüfen und korrigieren den Text vor dem Speichern.
4. **Keine Inhalte in Logs:** API und `stt` protokollieren nur Dauer, Größe und Rechenzeit.
   Im Prüfprotokoll steht `speech.transcribed` mit Benutzer, Dauer und Größe.
5. **Recht `speech.use`** in „Rollen & Rechte“ (Startwert: alle drei Rollen); zusätzlich
   serverweiter Schalter `LH_SPEECH=whisper|disabled`.
6. **Grenzen:** je Aufnahme höchstens 120 s im Browser (Server: 180 s, 10 MiB); eine Erkennung
   zur Zeit, weitere warten bis zu 60 s. Formate nach Inhalt geprüft (WebM, OGG, MP4, WAV).
7. **Modell:** Standard `small` (ca. 0,5 GB Image-Anteil, ca. 1 GB RAM, etwa 3× schneller als
   Echtzeit auf 4 Kernen); `medium` per `STT_MODEL` wählbar (ca. 2 GB RAM, halb so schnell).
8. Im Browser ist das Mikrofon nur für VAMIREO selbst erlaubt
   (`Permissions-Policy: microphone=(self)`).

## Konsequenzen
- Mehr Ressourcen auf dem Server: empfohlen 4 vCPU und 8 GB RAM für die VM.
- Beim **Bauen** braucht der Server Zugriff auf `huggingface.co` und dessen Download-Server
  (`*.hf.co`); im Betrieb nicht.
- Erkennungsfehler sind möglich (Namen, Fachbegriffe). Die Verantwortung für den Text bleibt bei
  der dokumentierenden Person; die Oberfläche fügt nur in das Feld ein und speichert nicht selbst.
- Stimme ist ein personenbezogenes Datum der Mitarbeitenden und kann Angaben über Klienten
  enthalten. Die Verarbeitung ist flüchtig und bleibt im eigenen Netz; sie ist ins Verzeichnis der
  Verarbeitungstätigkeiten und die TOM aufzunehmen (SEC-006).
- Diktiert wird über HTTPS; ohne HTTPS gibt der Browser das Mikrofon nicht frei.

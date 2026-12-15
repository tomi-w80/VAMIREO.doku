# Werkzeuge

## Handbuchbilder

Neue oder geänderte Masken kommen im selben Pull Request als Bildschirmfoto ins Handbuch
(`docs/bilder/`, Bildunterschrift mit „(Demodaten)“). Nur synthetische Daten;
jedes Bild vor dem Einchecken ansehen.

- `handbuch_demodaten.py` – ergänzt die Demodaten von `python -m app.cli seed-demo` (z. B. um
  Aufträge der E-Mail-Warteschlange). Nur für eine leere Test- oder Demo-Datenbank.
- `handbuch-bilder.cjs` – nimmt die Bildschirmfotos mit Playwright (Chromium) auf.

Ablauf mit dem Teststapel (Datenbank wird danach verworfen):

```bash
cp .env.example .env   # LH_SECRET_KEY und POSTGRES_PASSWORD durch Zufallswerte ersetzen
docker compose -f compose.yaml -f compose.test.yaml --env-file .env up -d --build --wait db api proxy
docker compose -f compose.yaml -f compose.test.yaml --env-file .env exec api python -m app.cli seed-demo
docker compose -f compose.yaml -f compose.test.yaml --env-file .env cp tools/handbuch_demodaten.py api:/tmp/handbuch_demodaten.py
docker compose -f compose.yaml -f compose.test.yaml --env-file .env exec api python /tmp/handbuch_demodaten.py
node tools/handbuch-bilder.cjs http://127.0.0.1:8090
docker compose -f compose.yaml -f compose.test.yaml --env-file .env down -v
```

Nur einzelne Bilder neu aufnehmen: `DEMO_ONLY=benutzer,mailversand node tools/handbuch-bilder.cjs`.
Neue Bilder im Skript ergänzen und im Handbuch einbinden; `test_handbuch.py` prüft, dass jedes
eingebundene Bild vorhanden ist und kein Bild ungenutzt im Ordner liegt.

## Lasttest (NFR-001)

- `../backend/app/lastdaten.py` (Befehl `python -m app.cli lastdaten`) – legt synthetische
  Lastdaten an: 10.000 Klienten in 200 Gruppen, 50 Konten `last.001` … mit einem gemeinsamen
  Passwort (2 Organisationsadministration, 8 Leitung, 40 Betreuungskräfte) und 10 abgeschlossene
  Dokumentationen je Klient. Im Betrieb gesperrt; nur für eine Test-Datenbank.
- `lasttest.py` – meldet die Konten an und misst die zentralen Ansichten. Nur Standardbibliothek,
  läuft also auch direkt auf einem Server mit Python 3. Rückgabe 0 = bestanden, 1 = nicht bestanden.

**Nur gegen eine Testinstanz, nie gegen den Echtbetrieb:** Der Test legt Dokumentationen an, und
die Lastkonten haben ein bekanntes Passwort.

Ablauf mit dem Teststapel (Datenbank wird danach verworfen):

```bash
cp .env.example .env   # LH_SECRET_KEY und POSTGRES_PASSWORD durch Zufallswerte ersetzen
docker compose -f compose.yaml -f compose.test.yaml --env-file .env up -d --build --wait db api proxy
docker compose -f compose.yaml -f compose.test.yaml --env-file .env exec api python -m app.cli lastdaten
LASTTEST_PASSWORT='<Passwort aus der Ausgabe>' python3 tools/lasttest.py --url http://127.0.0.1:8090 --bericht lasttest.md
docker compose -f compose.yaml -f compose.test.yaml --env-file .env down -v
```

Das Anlegen dauert einige Minuten. Vorgaben des Tests: 50 Nutzer, 30 s Anlauf, 300 s Messung,
2–8 s Denkpause, Ziel p95 ≤ 3 s je Ansicht. Überlast prüfen: `--denkzeit 0.5 1`. Die Tabelle
in `lasttest.md` gehört in den Testreport.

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

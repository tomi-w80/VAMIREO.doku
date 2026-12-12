"""Hilfen für den Probelauf der Übernahme (HL-301 … HL-308) – nur mit Demodaten (seed-demo).

Läuft im api-Container einer laufenden Instanz und spricht die normale API an:

    docker compose … exec -T api python - anhang < e2e/uebernahme/probelauf.py
    docker compose … exec -T api python - pruefen < e2e/uebernahme/probelauf.py

anhang   lädt einen synthetischen PDF-Anhang zur ersten sichtbaren Dokumentation hoch
         (Quelle vor der Ausfuhr, damit auch Dateien übernommen werden).
pruefen  prüft das Ziel nach der Übernahme (HL-307): Anmeldung mit den übernommenen
         Passwörtern, Klienten, Dokumentation, Anhang (Inhalt gleich), PDF-Bericht,
         keine ERP-Rolle, falsches Passwort abgelehnt.

Nur Standardbibliothek, damit es in VAMIREO 0.37.5 und VAMIREO.doku gleich läuft.
Gibt keine Namen oder Inhalte aus, nur Zahlen und Ergebnis.
"""

import json
import sys
import urllib.error
import urllib.request
import uuid

BASE = "http://127.0.0.1:8000/api"
PASSWORD = "Demo-Passwort-2026"  # noqa: S105 – Passwort der synthetischen Demodaten
PDF = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF\n"
)


class Session:
    def __init__(self) -> None:
        self.cookies: dict[str, str] = {}

    def call(self, method: str, path: str, body: bytes | None = None, ctype: str = "") -> bytes:
        req = urllib.request.Request(BASE + path, data=body, method=method)  # noqa: S310
        if ctype:
            req.add_header("Content-Type", ctype)
        if self.cookies:
            req.add_header("Cookie", "; ".join(f"{k}={v}" for k, v in self.cookies.items()))
            req.add_header("X-CSRF-Token", self.cookies.get("lh_csrf", ""))
        with urllib.request.urlopen(req) as resp:  # noqa: S310
            for header in resp.headers.get_all("Set-Cookie") or []:
                name, _, rest = header.partition("=")
                self.cookies[name] = rest.split(";", 1)[0]
            return resp.read()

    def json(self, method: str, path: str, data: object = None):  # noqa: ANN201
        body = None if data is None else json.dumps(data).encode()
        raw = self.call(method, path, body, "application/json" if body else "")
        return json.loads(raw or b"null")


def login(username: str, password: str = PASSWORD) -> tuple[Session, dict]:
    session = Session()
    me = session.json("POST", "/auth/login", {"username": username, "password": password})
    return session, me


def items(value: object) -> list:
    return value["items"] if isinstance(value, dict) else value  # type: ignore[index]


def anhang() -> None:
    session, _ = login("anna.beispiel")
    docs = items(session.json("GET", "/documentations"))
    if not docs:
        sys.exit("Keine sichtbare Dokumentation – zuerst seed-demo ausführen.")
    boundary = uuid.uuid4().hex
    body = (
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
            'filename="Probe.pdf"\r\nContent-Type: application/pdf\r\n\r\n'
        ).encode()
        + PDF
        + f"\r\n--{boundary}--\r\n".encode()
    )
    session.call(
        "POST",
        f"/documentations/{docs[0]['id']}/attachments",
        body,
        f"multipart/form-data; boundary={boundary}",
    )
    print("Anhang hochgeladen.")


def pruefen() -> None:
    failures: list[str] = []

    def check(ok: bool, text: str) -> None:
        print(("ok      " if ok else "FEHLER  ") + text)
        if not ok:
            failures.append(text)

    anna, _ = login("anna.beispiel")
    check(True, "Anmeldung mit übernommenem Passwort (anna.beispiel)")
    clients = items(anna.json("GET", "/clients"))
    check(len(clients) >= 1, f"Klientenliste sichtbar ({len(clients)} Einträge)")
    docs = items(anna.json("GET", "/documentations"))
    check(len(docs) >= 1, f"Dokumentationen sichtbar ({len(docs)})")
    if docs:
        doc = anna.json("GET", f"/documentations/{docs[0]['id']}")
        found = doc.get("attachments", [])
        check(len(found) >= 1, f"Anhänge an der Dokumentation ({len(found)})")
        if found:
            data = anna.call("GET", f"/documentations/{doc['id']}/attachments/{found[0]['id']}")
            check(data == PDF, "Anhang inhaltlich unverändert")
        pdf = anna.call("GET", f"/documentations/{doc['id']}/pdf")
        check(pdf.startswith(b"%PDF"), "PDF-Bericht erzeugt")

    _, carla = login("carla.leitung")
    roles = carla.get("roles", [])
    check(not any(r.startswith(("erp", "project")) for r in roles), "keine ERP-/Projekt-Rollen")
    perms = carla.get("permissions", [])
    check(all(not p.startswith(("erp.", "project.")) for p in perms), "keine ERP-/Projekt-Rechte")

    try:
        login("anna.beispiel", "falsches-Passwort-123")
        check(False, "falsches Passwort wird abgelehnt")
    except urllib.error.HTTPError as exc:
        check(exc.code in (400, 401, 403), "falsches Passwort wird abgelehnt")

    if failures:
        sys.exit(f"{len(failures)} Prüfung(en) fehlgeschlagen.")
    print("Prüfung nach der Übernahme: alles in Ordnung.")


if __name__ == "__main__":
    {"anhang": anhang, "pruefen": pruefen}[sys.argv[1] if len(sys.argv) > 1 else "pruefen"]()

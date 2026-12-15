#!/usr/bin/env python3
"""Lasttest für VAMIREO.doku (NFR-001).

NFR-001: Bei 50 gleichzeitig angemeldeten Nutzern und 10.000 Klienten laden die zentralen
Ansichten in 95 % der Fälle innerhalb von 3 Sekunden.

Jeder virtuelle Nutzer meldet sich mit einem Lastkonto an (``python -m app.cli lastdaten``) und
ruft dann in zufälliger Folge mit Denkpausen die zentralen Ansichten auf – mit denselben
Anfragen, die die Oberfläche dafür stellt, und wie der Browser bis zu sechs gleichzeitig. Gemessen
wird die Ladezeit je Ansicht (bis die letzte Antwort da ist) und je Anfrage. Zusätzlich legt ein
Teil der Aufrufe eine Dokumentation an und schließt sie ab.

Nur gegen eine **Testinstanz mit Lastdaten**, nie gegen den Echtbetrieb: Der Test legt
Dokumentationen an. Nur Standardbibliothek, damit er auch direkt auf dem Server läuft.

    python3 tools/lasttest.py --url http://127.0.0.1:8090 --passwort '…' \\
        [--nutzer 50] [--dauer 300] [--bericht lasttest.md]

Rückgabe 0 = bestanden, 1 = nicht bestanden (Ziel verfehlt oder Fehler), 2 = Aufruf falsch.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import math
import os
import random
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime

#: Ansichten mit Gewicht (Anteil der Aufrufe). „Dokumentation speichern“ ist keine Ansicht im
#: Sinne von NFR-001, wird aber mitgemessen.
VIEWS: dict[str, int] = {
    "Startseite": 20,
    "Meine Klienten": 15,
    "Klientensuche": 15,
    "Klientenakte": 20,
    "Dokumentationen": 10,
    "Dokumentation anzeigen": 10,
    "Neue Dokumentation": 10,
}
WRITE_VIEW = "Dokumentation speichern"
BROWSER_PARALLEL = 6
SEARCH_TERMS = ("Mey", "Schu", "Kra", "Wol", "Fisch", "Web", "Beck", "Hoff", "09000", "Pet")


# ------------------------------------------------------------------------------- Auswertung


def percentile(values: list[float], p: float) -> float:
    """Perzentil nach dem Nearest-Rank-Verfahren (p in Prozent, 0 < p ≤ 100)."""
    if not values:
        raise ValueError("Keine Messwerte")
    if not 0 < p <= 100:
        raise ValueError("p muss zwischen 0 und 100 liegen")
    ordered = sorted(values)
    rank = math.ceil(p / 100 * len(ordered))
    return ordered[max(rank, 1) - 1]


@dataclass
class Messung:
    name: str
    dauer: float
    ok: bool


@dataclass
class Zeile:
    name: str
    anzahl: int
    fehler: int
    p50: float
    p95: float
    maximum: float


@dataclass
class Auswertung:
    ansichten: list[Zeile]
    anfragen: list[Zeile]
    schreiben: Zeile | None
    anmeldung: Zeile | None
    fehler_gesamt: int
    anfragen_gesamt: int
    ziel_p95: float
    gruende: list[str] = field(default_factory=list)

    @property
    def bestanden(self) -> bool:
        return not self.gruende


def _zeile(name: str, messungen: list[Messung]) -> Zeile:
    werte = [m.dauer for m in messungen]
    return Zeile(
        name=name,
        anzahl=len(messungen),
        fehler=sum(not m.ok for m in messungen),
        p50=statistics.median(werte),
        p95=percentile(werte, 95),
        maximum=max(werte),
    )


def auswerten(
    ansichten: list[Messung],
    anfragen: list[Messung],
    ziel_p95: float = 3.0,
    max_fehlerquote: float = 0.0,
) -> Auswertung:
    """NFR-001 prüfen: je zentraler Ansicht p95 ≤ Ziel, dazu keine (bzw. höchstens die erlaubte
    Quote an) fehlgeschlagene(n) Anfragen."""
    gruppen: dict[str, list[Messung]] = {}
    for m in ansichten:
        gruppen.setdefault(m.name, []).append(m)
    zeilen = {name: _zeile(name, ms) for name, ms in gruppen.items()}
    je_anfrage: dict[str, list[Messung]] = {}
    for m in anfragen:
        je_anfrage.setdefault(m.name, []).append(m)

    gruende: list[str] = []
    zentrale = [zeilen[n] for n in VIEWS if n in zeilen]
    for name in VIEWS:
        if name not in zeilen:
            gruende.append(f"Ansicht „{name}“ wurde nicht gemessen.")
    for z in zentrale:
        if z.p95 > ziel_p95:
            gruende.append(f"„{z.name}“: p95 {z.p95:.2f} s über dem Ziel von {ziel_p95:.1f} s.")
    fehler = sum(not m.ok for m in anfragen)
    if anfragen and fehler / len(anfragen) > max_fehlerquote:
        gruende.append(f"{fehler} von {len(anfragen)} Anfragen fehlgeschlagen.")
    if not anfragen:
        gruende.append("Keine Anfragen gemessen.")
    return Auswertung(
        ansichten=zentrale,
        anfragen=sorted(
            (_zeile(n, ms) for n, ms in je_anfrage.items() if n != "Anmeldung"),
            key=lambda z: -z.p95,
        ),
        schreiben=zeilen.get(WRITE_VIEW),
        anmeldung=_zeile("Anmeldung", je_anfrage["Anmeldung"])
        if "Anmeldung" in je_anfrage
        else None,
        fehler_gesamt=fehler,
        anfragen_gesamt=len(anfragen),
        ziel_p95=ziel_p95,
        gruende=gruende,
    )


def bericht(a: Auswertung, kopf: dict[str, str]) -> str:
    """Ergebnis als Markdown (für TESTREPORT.md)."""

    def tabelle(zeilen: list[Zeile]) -> list[str]:
        out = [
            "| | Anzahl | Fehler | Median (s) | p95 (s) | Maximum (s) |",
            "|---|---|---|---|---|---|",
        ]
        out += [
            f"| {z.name} | {z.anzahl} | {z.fehler} | {z.p50:.3f} | {z.p95:.3f} | {z.maximum:.3f} |"
            for z in zeilen
        ]
        return out

    lines = [
        f"## Lasttest NFR-001 – {'bestanden' if a.bestanden else 'NICHT bestanden'}",
        "",
        *(f"- {k}: {v}" for k, v in kopf.items()),
        f"- Ziel: je zentraler Ansicht p95 ≤ {a.ziel_p95:.1f} s, keine fehlgeschlagenen Anfragen",
        f"- Anfragen gesamt: {a.anfragen_gesamt}, davon fehlgeschlagen: {a.fehler_gesamt}",
        "",
        "### Zentrale Ansichten",
        "",
        *tabelle(a.ansichten),
        "",
    ]
    extra = [z for z in (a.schreiben, a.anmeldung) if z]
    if extra:
        lines += ["### Schreiben und Anmeldung (nicht Teil des Ziels)", "", *tabelle(extra), ""]
    lines += ["### Anfragen (langsamste zuerst)", "", *tabelle(a.anfragen), ""]
    if a.gruende:
        lines += ["### Gründe", "", *(f"- {g}" for g in a.gruende), ""]
    return "\n".join(lines)


# ------------------------------------------------------------------------------- Ablauf


class Fehler(Exception):
    pass


class Sitzung:
    """Eine angemeldete Person: Cookie und CSRF-Token selbst verwaltet (das Sitzungscookie ist im
    Betrieb ``Secure``; der Test soll auch über http gegen den Teststapel laufen)."""

    def __init__(self, base: str, timeout: float) -> None:
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.cookies: dict[str, str] = {}
        self.csrf = ""
        self.lock = threading.Lock()

    def request(self, method: str, path: str, body: object | None = None) -> tuple[int, object]:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)  # noqa: S310
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if method not in ("GET", "HEAD") and self.csrf:
            req.add_header("X-CSRF-Token", self.csrf)
        with self.lock:
            if self.cookies:
                req.add_header("Cookie", "; ".join(f"{k}={v}" for k, v in self.cookies.items()))
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # noqa: S310
                status, raw, headers = resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as exc:
            status, raw, headers = exc.code, exc.read(), exc.headers
        with self.lock:
            for cookie in headers.get_all("Set-Cookie") or []:
                name, _, rest = cookie.partition("=")
                self.cookies[name.strip()] = rest.split(";", 1)[0]
        try:
            payload = json.loads(raw) if raw else None
        except ValueError:
            payload = None
        return status, payload


@dataclass
class Lauf:
    url: str
    passwort: str
    nutzer: int
    dauer: float
    anlauf: float
    denkzeit: tuple[float, float]
    timeout: float
    seed: int
    ende: float = 0.0
    #: Gemessen wird erst, wenn alle angemeldet sind (Anmeldungen zählen immer)
    mess_ab: float = 0.0
    ansichten: list[Messung] = field(default_factory=list)
    anfragen: list[Messung] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def messen(self, s: Sitzung, name: str, method: str, path: str, body: object = None):
        zaehlt = name == "Anmeldung" or time.monotonic() >= self.mess_ab
        start = time.perf_counter()
        try:
            status, payload = s.request(method, path, body)
            ok = 200 <= status < 300
        except OSError:
            status, payload, ok = 0, None, False
        if zaehlt:
            with self.lock:
                self.anfragen.append(Messung(name, time.perf_counter() - start, ok))
        if not ok:
            raise Fehler(f"{method} {name}: {status}")
        return payload

    def ansicht(self, s: Sitzung, name: str, calls: list[tuple[str, str]], pool) -> list:
        """Anfragen einer Ansicht wie der Browser parallel; Ladezeit bis zur letzten Antwort."""
        zaehlt = time.monotonic() >= self.mess_ab
        start = time.perf_counter()
        futures = [pool.submit(self.messen, s, label, "GET", path) for label, path in calls]
        results, ok = [], True
        for f in futures:
            try:
                results.append(f.result())
            except Fehler:
                results.append(None)
                ok = False
        if zaehlt:
            with self.lock:
                self.ansichten.append(Messung(name, time.perf_counter() - start, ok))
        return results

    def nutzer_ablauf(self, nummer: int) -> None:
        rnd = random.Random(self.seed + nummer)  # noqa: S311 – keine Kryptografie
        time.sleep(self.anlauf * nummer / max(self.nutzer, 1))
        s = Sitzung(self.url, self.timeout)
        me = self.messen(
            s,
            "Anmeldung",
            "POST",
            "/api/auth/login",
            {"username": f"last.{nummer + 1:03d}", "password": self.passwort},
        )
        s.csrf = me["csrf_token"]
        pool = ThreadPoolExecutor(BROWSER_PARALLEL)
        try:
            clients = self.messen(s, "GET /api/clients?limit=500", "GET", "/api/clients?limit=500")
            categories = self.messen(s, "GET /api/doc-categories", "GET", "/api/doc-categories")
            docs: list[str] = []
            names, weights = list(VIEWS), list(VIEWS.values())
            while time.monotonic() < self.ende:
                view = rnd.choices(names, weights)[0]
                with contextlib.suppress(Fehler):  # bereits gezählt
                    self.schritt(s, view, rnd, clients, categories, docs, pool)
                time.sleep(rnd.uniform(*self.denkzeit))
        finally:
            pool.shutdown(wait=True)

    def schritt(self, s, view, rnd, clients, categories, docs, pool) -> None:
        client = rnd.choice(clients) if clients else None
        if view == "Startseite":
            self.ansicht(
                s,
                view,
                [
                    ("GET /api/auth/me", "/api/auth/me"),
                    ("GET /api/me/notifications", "/api/me/notifications"),
                    ("GET /api/settings/apps", "/api/settings/apps"),
                    (
                        "GET /api/documentations?status=draft&author=me",
                        "/api/documentations?status=draft&author=me&limit=20",
                    ),
                    (
                        "GET /api/documentations?status=finalized&limit=5",
                        "/api/documentations?status=finalized&limit=5",
                    ),
                    ("GET /api/clients/overview", "/api/clients/overview"),
                    ("GET /api/me/reminders", "/api/me/reminders"),
                ],
                pool,
            )
        elif view == "Meine Klienten":
            self.ansicht(s, view, [("GET /api/clients/overview", "/api/clients/overview")], pool)
        elif view == "Klientensuche":
            term = rnd.choice(SEARCH_TERMS)
            self.ansicht(s, view, [("GET /api/clients?q=…", f"/api/clients?q={term}")], pool)
        elif view == "Klientenakte" and client:
            cid = client["id"]
            result = self.ansicht(
                s,
                view,
                [
                    ("GET /api/clients/{id}", f"/api/clients/{cid}"),
                    (
                        "GET /api/documentations?client_id=…",
                        f"/api/documentations?client_id={cid}&limit=100",
                    ),
                    ("GET /api/clients/{id}/notes", f"/api/clients/{cid}/notes"),
                    ("GET /api/clients/{id}/documents", f"/api/clients/{cid}/documents"),
                    ("GET /api/clients/{id}/contacts", f"/api/clients/{cid}/contacts"),
                    ("GET /api/clients/{id}/phones", f"/api/clients/{cid}/phones"),
                ],
                pool,
            )
            docs.extend(d["id"] for d in (result[1] or [])[:5])
            del docs[:-50]
        elif view == "Dokumentationen":
            self.ansicht(
                s,
                view,
                [
                    ("GET /api/clients?limit=500", "/api/clients?limit=500"),
                    ("GET /api/documentations", "/api/documentations?limit=50"),
                ],
                pool,
            )
        elif view == "Dokumentation anzeigen" and docs:
            doc_id = rnd.choice(docs)
            self.ansicht(
                s, view, [("GET /api/documentations/{id}", f"/api/documentations/{doc_id}")], pool
            )
        elif view == "Neue Dokumentation" and client and categories:
            self.ansicht(
                s,
                view,
                [
                    ("GET /api/clients?limit=500", "/api/clients?limit=500"),
                    ("GET /api/me/groups", "/api/me/groups"),
                    ("GET /api/doc-categories", "/api/doc-categories"),
                    ("GET /api/me/colleagues", "/api/me/colleagues"),
                ],
                pool,
            )
            time.sleep(rnd.uniform(*self.denkzeit))  # Text eingeben
            self.speichern(s, client["id"], rnd.choice(categories)["id"])

    def speichern(self, s: Sitzung, client_id: str, category_id: str) -> None:
        zaehlt = time.monotonic() >= self.mess_ab
        start, ok = time.perf_counter(), True
        try:
            doc = self.messen(
                s,
                "POST /api/documentations",
                "POST",
                "/api/documentations",
                {
                    "doc_type": "care",
                    "service_date": date.today().isoformat(),
                    "category_id": category_id,
                    "content": "Synthetischer Lasttest: Arbeitsauftrag erledigt.",
                    "participants": [{"client_id": client_id}],
                },
            )
            self.messen(
                s,
                "POST /api/documentations/{id}/finalize",
                "POST",
                f"/api/documentations/{doc['id']}/finalize",
                {"lock_version": doc["lock_version"]},
            )
        except Fehler:
            ok = False
        if zaehlt:
            with self.lock:
                self.ansichten.append(Messung(WRITE_VIEW, time.perf_counter() - start, ok))

    def starten(self) -> None:
        self.mess_ab = time.monotonic() + self.anlauf
        self.ende = self.mess_ab + self.dauer
        threads = [
            threading.Thread(target=self._sicher, args=(n,), daemon=True)
            for n in range(self.nutzer)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

    def _sicher(self, nummer: int) -> None:
        try:
            self.nutzer_ablauf(nummer)
        except Fehler as exc:
            print(f"Nutzer {nummer + 1}: abgebrochen ({exc})", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lasttest NFR-001 für VAMIREO.doku")
    parser.add_argument("--url", default="http://127.0.0.1:8090", help="Adresse der Testinstanz")
    parser.add_argument(
        "--passwort",
        default=os.environ.get("LASTTEST_PASSWORT", ""),
        help="Passwort der Lastkonten (oder Umgebungsvariable LASTTEST_PASSWORT)",
    )
    parser.add_argument("--nutzer", type=int, default=50, help="gleichzeitig angemeldete Nutzer")
    parser.add_argument("--dauer", type=float, default=300, help="Messdauer in Sekunden")
    parser.add_argument("--anlauf", type=float, default=30, help="Anmeldungen verteilt über s")
    parser.add_argument(
        "--denkzeit", type=float, nargs=2, default=(2.0, 8.0), metavar=("MIN", "MAX")
    )
    parser.add_argument("--ziel", type=float, default=3.0, help="Ziel für p95 je Ansicht in s")
    parser.add_argument("--timeout", type=float, default=30, help="Zeitgrenze je Anfrage in s")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--bericht", help="Ergebnis zusätzlich als Markdown in diese Datei")
    args = parser.parse_args(argv)
    if not args.passwort:
        print("Fehler: Passwort der Lastkonten fehlt (--passwort).", file=sys.stderr)
        return 2

    lauf = Lauf(
        url=args.url,
        passwort=args.passwort,
        nutzer=args.nutzer,
        dauer=args.dauer,
        anlauf=args.anlauf,
        denkzeit=tuple(args.denkzeit),
        timeout=args.timeout,
        seed=args.seed,
    )
    begonnen = datetime.now()
    print(
        f"Lasttest: {args.nutzer} Nutzer, {args.anlauf:.0f} s Anlauf, {args.dauer:.0f} s Messung "
        f"gegen {args.url} …",
        flush=True,
    )
    lauf.starten()
    auswertung = auswerten(lauf.ansichten, lauf.anfragen, args.ziel)
    text = bericht(
        auswertung,
        {
            "Beginn": begonnen.strftime("%d.%m.%Y %H:%M"),
            "Instanz": args.url,
            "Gleichzeitige Nutzer": str(args.nutzer),
            "Dauer": f"{args.anlauf:.0f} s Anlauf + {args.dauer:.0f} s, Denkzeit "
            f"{args.denkzeit[0]:g}–{args.denkzeit[1]:g} s",
        },
    )
    print(text)
    if args.bericht:
        with open(args.bericht, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    return 0 if auswertung.bestanden else 1


if __name__ == "__main__":
    raise SystemExit(main())

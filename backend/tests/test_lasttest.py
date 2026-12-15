"""Lasttest NFR-001: synthetische Lastdaten (app/lastdaten.py) und Auswertung (tools/lasttest.py).

Der Lasttest selbst läuft gegen eine Testinstanz (tools/README.md); hier werden die Bausteine
geprüft: Die Lastdaten entstehen nur außerhalb des Betriebs, halten die Rechte ein und sind wie
in der Anwendung abgeschlossen; die Auswertung erkennt, ob das Ziel erreicht ist.
"""

import importlib.util
import sys
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app import cli, lastdaten
from app.core.config import Settings
from app.models import Client, Documentation, DocumentationVersion, User
from tests import factories as f

_PATH = Path(__file__).resolve().parents[2] / "tools" / "lasttest.py"
_spec = importlib.util.spec_from_file_location("lasttest", _PATH)
lasttest = importlib.util.module_from_spec(_spec)
sys.modules["lasttest"] = lasttest
_spec.loader.exec_module(lasttest)

SMALL = lastdaten.Umfang(klienten=120, nutzer=10, dokumentationen=2, entwuerfe_je_nutzer=1)


# ------------------------------------------------------------------------------- Lastdaten


def test_lastdaten_umfang_und_rechte(db, make_client):
    result = lastdaten.erzeugen(db, SMALL, passwort="Last-Passwort-synthetisch")

    assert result.klienten == 120 and result.gruppen == 3
    assert result.nutzer == {"org_admin": 2, "lead": 2, "staff": 6}
    assert result.dokumentationen == 240 and result.entwuerfe == 10
    numbers = db.execute(select(Client.customer_number).order_by(Client.customer_number)).scalars()
    numbers = list(numbers)
    assert numbers[0] == "09000000"  # Text mit führender Null (CSV-002)
    # Abgeschlossen wie in der Anwendung: je Dokumentation eine Fassung (DOK-006)
    final = db.execute(
        select(func.count()).select_from(Documentation).where(Documentation.status == "final")
    ).scalar_one()
    versions = db.execute(select(func.count()).select_from(DocumentationVersion)).scalar_one()
    assert final == versions == 240

    # Anmeldung mit dem Lastpasswort; jede Person sieht nur Klienten ihrer Gruppen (AUTH-002)
    http = make_client()
    f.login(http, "last.005", "Last-Passwort-synthetisch")
    visible = http.get("/api/clients?limit=500").json()
    assert 0 < len(visible) <= 120
    overview = http.get("/api/clients/overview").json()
    assert len(overview["clients"]) == len(visible)
    drafts = http.get("/api/documentations?status=draft&author=me").json()
    assert len(drafts) == 1


def test_lastdaten_staff_sieht_nur_eigene_gruppen(db, make_client):
    umfang = lastdaten.Umfang(klienten=500, nutzer=10, dokumentationen=0, entwuerfe_je_nutzer=0)
    lastdaten.erzeugen(db, umfang, passwort="Last-Passwort-synthetisch")
    http = make_client()
    f.login(http, "last.010", "Last-Passwort-synthetisch")  # Betreuungskraft in 3 von 10 Gruppen
    assert len(http.get("/api/clients?limit=500").json()) == 3 * lastdaten.GROUP_SIZE


def test_lastdaten_nicht_zweimal(db):
    lastdaten.erzeugen(db, SMALL, passwort="Last-Passwort-synthetisch")
    with pytest.raises(lastdaten.LastdatenError):
        lastdaten.erzeugen(db, SMALL)


def test_lastdaten_ungueltiger_umfang(db):
    with pytest.raises(lastdaten.LastdatenError):
        lastdaten.erzeugen(db, lastdaten.Umfang(klienten=0))
    assert db.execute(select(func.count()).select_from(User)).scalar_one() == 0


def test_lastdaten_im_betrieb_gesperrt(monkeypatch, db):
    prod = Settings(
        environment="production",
        secret_key="Xk3v9QzP2mL7tR8wY4nB6cJ1hF5dG0sA",
        cookie_secure=True,
        malware_scan="clamav",
    )
    monkeypatch.setattr("app.core.config.get_settings", lambda: prod)
    assert cli.main(["lastdaten", "--klienten", "5", "--nutzer", "1"]) == 1
    assert db.execute(select(func.count()).select_from(Client)).scalar_one() == 0


def test_lastdaten_befehl(capsys, db):
    args = ["lastdaten", "--klienten", "60", "--nutzer", "3", "--dokumentationen", "1"]
    assert cli.main(args) == 0
    out = capsys.readouterr().out
    assert "60 Klienten" in out and "Passwort für alle Lastkonten:" in out
    assert cli.main(["lastdaten", "--klienten", "60", "--nutzer", "3"]) == 1


# ------------------------------------------------------------------------------- Auswertung


def test_perzentil_nearest_rank():
    values = [float(v) for v in range(1, 101)]
    assert lasttest.percentile(values, 95) == 95.0
    assert lasttest.percentile(values, 50) == 50.0
    assert lasttest.percentile([2.0], 95) == 2.0
    with pytest.raises(ValueError):
        lasttest.percentile([], 95)
    with pytest.raises(ValueError):
        lasttest.percentile(values, 0)


def _messungen(dauer: float, ok: bool = True) -> tuple[list, list]:
    views = [lasttest.Messung(name, dauer, ok) for name in lasttest.VIEWS for _ in range(20)]
    requests = [lasttest.Messung("GET /api/x", dauer, ok) for _ in range(20)]
    return views, requests


def test_auswertung_bestanden():
    views, requests = _messungen(0.4)
    result = lasttest.auswerten(views, requests, ziel_p95=3.0)
    assert result.bestanden, result.gruende
    text = lasttest.bericht(result, {"Instanz": "Test"})
    assert "– bestanden" in text and "| Startseite | 20 | 0 |" in text


def test_auswertung_zu_langsam():
    views, requests = _messungen(0.4)
    views += [lasttest.Messung("Klientenakte", 4.0, True) for _ in range(5)]
    result = lasttest.auswerten(views, requests, ziel_p95=3.0)
    assert not result.bestanden
    assert any("Klientenakte" in g for g in result.gruende)
    assert "NICHT bestanden" in lasttest.bericht(result, {})


def test_auswertung_fehler_und_fehlende_ansicht():
    views, requests = _messungen(0.4)
    requests.append(lasttest.Messung("GET /api/x", 0.1, False))
    views = [v for v in views if v.name != "Startseite"]
    result = lasttest.auswerten(views, requests)
    assert not result.bestanden
    assert any("fehlgeschlagen" in g for g in result.gruende)
    assert any("Startseite" in g for g in result.gruende)


def test_lasttest_ohne_passwort():
    assert lasttest.main(["--url", "http://127.0.0.1:9"]) == 2

"""Erweiterter Klientenstamm: Anrede, Anschrift, Vertragsbeginn, Personalnummer (Nr. 38).

CSV-001/002/003/007, KL-001, AUTH-001/002.
"""

from datetime import date

import pytest

from app.models import Client, ClientHistory, Role
from app.stammdaten.csv_parser import parse_csv
from tests import factories as f

BASE = "Kundennummer;Vorname;Nachname;Geburtsdatum;Geburtsort;Eintrittsdatum"
EXTRA = ";Anrede;Straße;Hausnummer;PLZ;Ort;Ortsteil;Vertragsbeginn;Personalnummer"
ROW = "0815;Monika;Meyer;14.03.1985;Musterstadt;01.01.2020"
ROW_EXTRA = ";Frau;Musterweg;12 a;06484;Musterstadt;Altstadt;01.02.2020;000471"
EXPECTED = {
    "salutation": "Frau",
    "street": "Musterweg",
    "house_number": "12 a",
    "postal_code": "06484",
    "city": "Musterstadt",
    "district": "Altstadt",
    "contract_start": "2020-02-01",
    "personnel_number": "000471",
}


@pytest.fixture
def org(client, db):
    f.user(db, "org", Role.ORG_ADMIN)
    f.login(client, "org")
    return client


def upload(http, text: str, **form):
    data = {k: str(v).lower() if isinstance(v, bool) else v for k, v in form.items()}
    return http.post(
        "/api/admin/imports",
        files={"file": ("stammdaten.csv", text.encode("utf-8"), "text/csv")},
        data=data,
    )


def execute(http, job_id, **body):
    return http.post(f"/api/admin/imports/{job_id}/execute", json=body)


# ------------------------------------------------------------------- CSV-Datei


def test_parser_reads_extended_columns_as_text():
    result = parse_csv((BASE + EXTRA + "\n" + ROW + ROW_EXTRA + "\n").encode())
    assert not result.file_errors and not result.file_warnings
    values = result.rows[0].values
    assert values["postal_code"] == "06484"  # führende Null bleibt (CSV-002)
    assert values["personnel_number"] == "000471"
    assert values["contract_start"] == date(2020, 2, 1)
    assert values["house_number"] == "12 a"
    assert result.rows[0].errors == []


def test_parser_accepts_header_variants():
    header = "KdNr;Vorname;Nachname;Geburtsdatum;Geburtsort;Eintritt;Strasse;Hausnr;Postleitzahl"
    header += ";Wohnort;Personal-Nr."
    result = parse_csv((header + "\n1;A;B;;;;Weg;3;01067;Dresden;7\n").encode())
    assert not result.file_errors and not result.file_warnings
    values = result.rows[0].values
    assert (values["street"], values["house_number"], values["postal_code"]) == (
        "Weg",
        "3",
        "01067",
    )
    assert (values["city"], values["personnel_number"]) == ("Dresden", "7")


def test_parser_without_extended_columns_leaves_fields_untouched():
    """Alte Dateien bleiben gültig; fehlende Spalten tauchen nicht als „leer“ auf."""
    result = parse_csv((BASE + "\n" + ROW + "\n").encode())
    assert not result.file_errors
    assert "street" not in result.rows[0].values
    assert "contract_start" not in result.rows[0].values


def test_parser_rejects_invalid_extended_values():
    def errors(extra: str) -> list[str]:
        return parse_csv((BASE + EXTRA + "\n" + ROW + extra + "\n").encode()).rows[0].errors

    assert any("PLZ" in e for e in errors(";Frau;Weg;1;12345678901;Ort;;;"))  # zu lang
    assert any("Vertragsbeginn" in e for e in errors(";Frau;Weg;1;06484;Ort;;2020-02-01;"))
    assert any("Straße" in e for e in errors(";Frau;=SUMME(A1);1;06484;Ort;;;"))
    assert any("Hausnummer" in e for e in errors(";Frau;Weg;" + "1" * 21 + ";06484;Ort;;;"))
    # Fehlermeldungen nennen keine Werte (SEC-003)
    assert all("SUMME" not in e for e in errors(";Frau;=SUMME(A1);1;06484;Ort;;;"))


def test_duplicate_extended_column_is_a_file_error():
    result = parse_csv((BASE + ";PLZ;Postleitzahl\n" + ROW + ";1;2\n").encode())
    assert any("doppelt" in e for e in result.file_errors)


# ---------------------------------------------------------------------- Import


def test_import_creates_client_with_extended_fields(org, db):
    job = upload(org, BASE + EXTRA + "\n" + ROW + ROW_EXTRA + "\n").json()
    assert job["rows"][0]["status"] == "new"
    assert execute(org, job["id"]).status_code == 200
    k = db.query(Client).filter_by(customer_number="0815").one()
    assert (k.salutation, k.street, k.house_number) == ("Frau", "Musterweg", "12 a")
    assert (k.postal_code, k.city, k.district) == ("06484", "Musterstadt", "Altstadt")
    assert (k.contract_start, k.personnel_number) == (date(2020, 2, 1), "000471")


def test_import_updates_only_changed_extended_fields_and_is_idempotent(org, db):
    first = upload(org, BASE + EXTRA + "\n" + ROW + ROW_EXTRA + "\n").json()
    execute(org, first["id"])
    moved = ROW + ";Frau;Neue Straße;5;06484;Musterstadt;Altstadt;01.02.2020;000471"
    job = upload(org, BASE + EXTRA + "\n" + moved + "\n").json()
    assert job["rows"][0]["changes"] == {
        "street": ["Musterweg", "Neue Straße"],
        "house_number": ["12 a", "5"],
    }
    assert execute(org, job["id"]).status_code == 200
    again = upload(org, BASE + EXTRA + "\n" + moved + "\n").json()
    assert again["rows"][0]["status"] == "unchanged"
    k = db.query(Client).filter_by(customer_number="0815").one()
    history = db.query(ClientHistory).filter_by(client_id=k.id).all()
    assert any(set(h.changes) == {"street", "house_number"} for h in history)


def test_old_file_never_clears_extended_fields_even_in_clear_mode(org, db):
    """CSV-007: Der Leeren-Modus wirkt nur auf Spalten, die in der Datei vorhanden sind."""
    first = upload(org, BASE + EXTRA + "\n" + ROW + ROW_EXTRA + "\n").json()
    execute(org, first["id"])
    job = upload(org, BASE + "\n" + ROW + "\n", clear_empty=True).json()
    assert job["rows"][0]["status"] == "unchanged"
    k = db.query(Client).filter_by(customer_number="0815").one()
    assert k.street == "Musterweg" and k.personnel_number == "000471"


def test_empty_cells_keep_values_unless_clear_mode_confirmed(org, db):
    first = upload(org, BASE + EXTRA + "\n" + ROW + ROW_EXTRA + "\n").json()
    execute(org, first["id"])
    empty = BASE + EXTRA + "\n" + ROW + ";;;;;;;;\n"
    assert upload(org, empty).json()["rows"][0]["status"] == "unchanged"

    job = upload(org, empty, clear_empty=True).json()
    assert set(job["rows"][0]["changes"]) == set(EXPECTED)
    assert execute(org, job["id"]).status_code == 409  # braucht ausdrückliche Bestätigung
    assert execute(org, job["id"], confirm_clear=True).status_code == 200
    db.expire_all()
    k = db.query(Client).filter_by(customer_number="0815").one()
    assert k.street is None and k.contract_start is None and k.personnel_number is None


# ------------------------------------------------------- Verwaltung und Akte


def test_admin_creates_edits_and_exports_extended_fields(org, db):
    body = {"customer_number": "0815", "first_name": "Monika", "last_name": "Meyer", **EXPECTED}
    created = org.post("/api/admin/clients", json=body)
    assert created.status_code == 201
    cid = created.json()["id"]
    detail = org.get(f"/api/admin/clients/{cid}").json()
    assert {k: detail[k] for k in EXPECTED} == EXPECTED

    patch = {"version": detail["version"], "city": " Neustadt ", "district": None}
    changed = org.patch(f"/api/admin/clients/{cid}", json=patch).json()
    assert changed["city"] == "Neustadt" and changed["district"] is None
    assert changed["street"] == "Musterweg"  # nicht übermittelt: unverändert
    history = org.get(f"/api/admin/clients/{cid}/history").json()
    assert any(set(h["changes"]) == {"city", "district"} for h in history)

    export = org.get("/api/admin/clients/export").text
    assert "Anrede;Straße;Hausnummer;PLZ;Ort;Ortsteil;Vertragsbeginn;Personalnummer" in export
    assert ";Frau;Musterweg;12 a;06484;Neustadt;;01.02.2020;000471;" in export


def test_admin_rejects_invalid_extended_values(org):
    base = {"customer_number": "0815", "first_name": "Monika", "last_name": "Meyer"}
    for bad in (
        {"postal_code": "12345678901"},
        {"street": "=HYPERLINK(1)"},
        {"contract_start": "kein-datum"},
        {"personnel_number": "x" * 51},
    ):
        assert org.post("/api/admin/clients", json={**base, **bad}).status_code == 422


def test_record_shows_extended_fields_only_with_client_access(client, make_client, db):
    """AUTH-002: Anschrift und Personalnummer sieht nur, wer dem Klienten zugeordnet ist."""
    k = f.client(db, "0815")
    for name, value in EXPECTED.items():
        setattr(k, name, date(2020, 2, 1) if name == "contract_start" else value)
    db.commit()
    group = f.group(db, "Tischlerei")
    f.client_in_group(db, k, group)
    anna = f.user(db, "anna", Role.STAFF)
    f.user_in_group(db, anna, group)
    f.user(db, "bernd", Role.STAFF)

    f.login(client, "anna")
    detail = client.get(f"/api/clients/{k.id}").json()
    assert {name: detail[name] for name in EXPECTED} == EXPECTED
    assert "street" not in client.get("/api/clients").json()[0]  # Liste bleibt sparsam

    other = make_client()
    f.login(other, "bernd")
    assert other.get(f"/api/clients/{k.id}").status_code == 404
    assert other.patch(f"/api/admin/clients/{k.id}", json={"version": 1}).status_code == 403
    assert make_client().get(f"/api/clients/{k.id}").status_code == 401

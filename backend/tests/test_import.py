"""CSV-Import über die API (CSV-003 … CSV-009; AT-05, AT-06, AT-07, AT-08)."""

from datetime import date, timedelta

import pytest
from sqlalchemy import func, select, update

from app.core.config import get_settings
from app.models import (
    AuditEvent,
    Client,
    ClientHistory,
    CsvImportJob,
    CsvImportRow,
    Role,
)
from tests import factories as f

HEADER = "Kundennummer;Vorname;Nachname;Geburtsdatum;Geburtsort;Eintrittsdatum\n"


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


def test_only_org_admin_may_import(client, db, make_client):
    f.user(db, "anna", Role.STAFF, Role.LEAD)
    f.user(db, "sys", Role.SYSTEM_ADMIN)
    for name in ("anna", "sys"):
        http = make_client()
        f.login(http, name)
        assert upload(http, HEADER + "1;A;B;;;\n").status_code == 403
        assert http.get("/api/admin/imports").status_code == 403


def test_at05_new_client_keeps_text_key(org, db):
    preview = upload(org, HEADER + "00815;Monika;Meyer;14.03.1985;Quedlinburg;01.08.2010\n")
    assert preview.status_code == 201, preview.text
    job = preview.json()
    assert job["preview_counts"]["new"] == 1
    assert job["column_mapping"]["Kundennummer"] == "customer_number"
    # Bis zur Bestätigung wird nichts geschrieben (CSV-005)
    assert db.execute(select(func.count()).select_from(Client)).scalar_one() == 0

    done = execute(org, job["id"])
    assert done.status_code == 200, done.text
    assert done.json()["result_counts"]["new"] == 1
    db.expire_all()
    created = db.execute(select(Client)).scalar_one()
    assert created.customer_number == "00815"
    assert created.birth_date == date(1985, 3, 14)


def test_at06_name_change_updates_only_last_name(org, db):
    """CSV-004: 0815 Meyer → Wurst. Gleicher Klient, alles andere bleibt verbunden."""
    k = f.client(db, "0815", last_name="Meyer")
    k.birth_place, k.department = "Quedlinburg", "Werkstatt"
    k.photo_file = "0" * 32 + ".jpg"  # nur Referenz – Import darf sie nicht anfassen
    db.commit()
    staff, g = f.user(db, "anna", Role.STAFF), f.group(db)
    f.user_in_group(db, staff, g)
    f.client_in_group(db, k, g)
    f.assign(db, staff, k)
    old_version = k.version

    job = upload(org, HEADER + "0815;Monika;Wurst;;;\n").json()
    assert job["preview_counts"] == {
        "new": 0,
        "changed": 1,
        "unchanged": 0,
        "error": 0,
        "duplicates": 0,
        "warnings": 0,
    }
    assert job["rows"][0]["changes"] == {"last_name": ["Meyer", "Wurst"]}

    assert execute(org, job["id"]).status_code == 200
    db.expire_all()
    same = db.get(Client, k.id)
    assert same.last_name == "Wurst"
    assert (same.first_name, same.birth_place, same.department) == (
        "Monika",
        "Quedlinburg",
        "Werkstatt",
    )
    assert same.photo_file == "0" * 32 + ".jpg"
    assert same.version == old_version + 1
    assert db.execute(select(func.count()).select_from(Client)).scalar_one() == 1

    history = db.execute(select(ClientHistory).where(ClientHistory.source == "import")).scalar_one()
    assert history.changes == {"last_name": ["Meyer", "Wurst"]}

    # Zuordnungen weiterhin wirksam
    from fastapi.testclient import TestClient

    from app.main import create_app

    anna = TestClient(create_app())
    f.login(anna, "anna")
    assert anna.get(f"/api/clients/{k.id}").json()["last_name"] == "Wurst"


def test_at07_identical_reimport_is_idempotent(org, db):
    text = HEADER + "0815;Monika;Meyer;14.03.1985;;\n0816;Peter;Schulz;;;\n"
    first = upload(org, text).json()
    execute(org, first["id"])
    history_before = db.execute(select(func.count()).select_from(ClientHistory)).scalar_one()
    updates_before = db.execute(
        select(func.count()).select_from(AuditEvent).where(AuditEvent.action == "client.updated")
    ).scalar_one()

    second = upload(org, text).json()
    assert second["preview_counts"]["unchanged"] == 2
    assert any("bereits am" in w for w in second["file_warnings"])
    result = execute(org, second["id"]).json()
    assert result["result_counts"] == {"new": 0, "changed": 0, "unchanged": 2, "skipped_errors": 0}

    assert db.execute(select(func.count()).select_from(Client)).scalar_one() == 2
    assert (
        db.execute(select(func.count()).select_from(ClientHistory)).scalar_one() == history_before
    )
    assert (
        db.execute(
            select(func.count())
            .select_from(AuditEvent)
            .where(AuditEvent.action == "client.updated")
        ).scalar_one()
        == updates_before
    )


def test_at08_errors_block_import_unless_partial_strategy_chosen(org, db):
    text = HEADER + "0815;A;B;;;\n0815;C;D;;;\n0817;E;F;31.02.1990;;\n0818;G;H;;;\n"
    job = upload(org, text).json()
    assert job["preview_counts"]["error"] == 3
    assert job["preview_counts"]["duplicates"] == 2
    lines = {r["line"]: r for r in job["rows"]}
    assert lines[2]["status"] == lines[3]["status"] == lines[4]["status"] == "error"
    assert lines[5]["status"] == "new"

    blocked = execute(org, job["id"])
    assert blocked.status_code == 409
    assert "fehlerhafte" in blocked.json()["detail"]
    assert db.execute(select(func.count()).select_from(Client)).scalar_one() == 0

    partial = execute(org, job["id"], strategy="valid_only").json()
    assert partial["result_counts"] == {"new": 1, "changed": 0, "unchanged": 0, "skipped_errors": 3}
    numbers = db.execute(select(Client.customer_number)).scalars().all()
    assert numbers == ["0818"]


def test_csv007_empty_fields_do_not_overwrite(org, db):
    k = f.client(db, "0815")
    k.birth_place = "Quedlinburg"
    db.commit()
    job = upload(org, HEADER + "0815;Monika;Meyer;;;\n").json()
    assert job["rows"][0]["status"] == "unchanged"


def test_csv007_clear_mode_requires_extra_confirmation(org, db):
    k = f.client(db, "0815")
    k.birth_place = "Quedlinburg"
    db.commit()
    job = upload(org, HEADER + "0815;Monika;Meyer;;;\n", clear_empty=True).json()
    assert job["clear_empty"] is True
    assert job["rows"][0]["changes"] == {"birth_place": ["Quedlinburg", None]}
    assert execute(org, job["id"]).status_code == 409
    assert execute(org, job["id"], confirm_clear=True).status_code == 200
    db.expire_all()
    assert db.get(Client, k.id).birth_place is None


def test_clear_mode_never_clears_names(org, db):
    f.client(db, "0815")
    job = upload(org, HEADER + "0815;;Meyer;;;\n", clear_empty=True).json()
    assert job["rows"][0]["status"] == "error"


def test_new_client_needs_names(org):
    job = upload(org, HEADER + "0815;;Meyer;;;\n").json()
    assert job["rows"][0]["status"] == "error"
    assert "Vorname" in job["rows"][0]["errors"][0]


def test_absent_clients_are_not_deleted_or_archived(org, db):
    f.client(db, "0001")
    job = upload(org, HEADER + "0002;A;B;;;\n").json()
    execute(org, job["id"])
    db.expire_all()
    remaining = db.execute(select(Client).where(Client.customer_number == "0001")).scalar_one()
    assert remaining.is_active


def test_leading_zero_confusion_warning(org, db):
    f.client(db, "0815")
    job = upload(org, HEADER + "815;Monika;Meyer;;;\n").json()
    row = job["rows"][0]
    assert row["status"] == "new"
    assert "0815" in row["warnings"][0]


def test_archived_client_is_updated_but_stays_archived(org, db):
    k = f.client(db, "0815", active=False)
    job = upload(org, HEADER + "0815;Monika;Wurst;;;\n").json()
    assert job["rows"][0]["warnings"]
    execute(org, job["id"])
    db.expire_all()
    assert db.get(Client, k.id).is_active is False


def test_staging_data_is_purged_after_execution(org, db):
    job = upload(org, HEADER + "0815;Monika;Meyer;;;\n").json()
    assert job["rows"][0]["data"]["last_name"] == "Meyer"
    detail = execute(org, job["id"]).json()
    assert detail["purged_at"]
    assert detail["rows"][0]["data"] is None and detail["rows"][0]["changes"] is None
    assert detail["rows"][0]["changed_fields"] == ["first_name", "last_name"]
    stored = db.execute(select(CsvImportRow.data)).scalars().all()
    assert stored == [None]


def test_expired_preview_cannot_be_executed(org, db):
    job = upload(org, HEADER + "0815;Monika;Meyer;;;\n").json()
    old = db.execute(select(CsvImportJob.created_at)).scalar_one() - timedelta(hours=25)
    db.execute(update(CsvImportJob).values(created_at=old))
    db.commit()
    response = execute(org, job["id"])
    assert response.status_code == 409
    db.expire_all()
    assert db.execute(select(CsvImportJob.status)).scalar_one() == "expired"
    assert db.execute(select(CsvImportRow.data)).scalars().all() == [None]


def test_discard_and_double_execute(org, db):
    job = upload(org, HEADER + "0815;Monika;Meyer;;;\n").json()
    assert org.post(f"/api/admin/imports/{job['id']}/discard").json()["status"] == "discarded"
    assert execute(org, job["id"]).status_code == 409
    job2 = upload(org, HEADER + "0815;Monika;Meyer;;;\n").json()
    assert execute(org, job2["id"]).status_code == 200
    assert execute(org, job2["id"]).status_code == 409


def test_file_level_errors(org, monkeypatch):
    missing = upload(org, "Kundennummer;Vorname\n1;A\n").json()
    assert missing["file_errors"] and missing["rows"] == []
    assert execute(org, missing["id"]).status_code == 409
    assert upload(org, "").status_code == 422
    assert upload(org, HEADER, date_format="MM/DD/YY").status_code == 422
    monkeypatch.setattr(get_settings(), "import_max_bytes", 1024)
    assert upload(org, HEADER + "1;A;B;;;\n" * 300).status_code == 413


def test_job_history_lists_counts_and_checksum(org):
    upload(org, HEADER + "0815;Monika;Meyer;;;\n")
    jobs = org.get("/api/admin/imports").json()
    assert len(jobs) == 1
    assert len(jobs[0]["file_sha256"]) == 64
    assert jobs[0]["created_by_name"] == "Test Person"
    assert jobs[0]["preview_counts"]["new"] == 1

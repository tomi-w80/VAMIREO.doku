"""Klientenverwaltung: Bearbeiten, Verlauf, Archiv, Export, Fotos (KL-001 … KL-004)."""

import io
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import select

from app.core.config import get_settings
from app.models import AuditEvent, Client, ClientHistory, Role
from tests import factories as f
from tests.conftest import IS_POSTGRES


@pytest.fixture
def org(client, db):
    f.user(db, "org", Role.ORG_ADMIN)
    f.login(client, "org")
    return client


def image_bytes(fmt: str = "PNG", size=(800, 600), exif: bytes | None = None) -> bytes:
    buffer = io.BytesIO()
    img = Image.new("RGB", size, (0, 105, 180))
    kwargs = {"exif": exif} if exif else {}
    img.save(buffer, format=fmt, **kwargs)
    return buffer.getvalue()


# --------------------------------------------------------------------------- Bearbeiten


def test_create_and_patch_with_history(org, db):
    created = org.post(
        "/api/admin/clients",
        json={
            "customer_number": "0815",
            "first_name": "Monika",
            "last_name": "Meyer",
        },
    ).json()
    cid = created["id"]
    assert created["version"] == 1

    patched = org.patch(
        f"/api/admin/clients/{cid}",
        json={
            "version": 1,
            "last_name": "Wurst",
            "department": "Werkstatt",
        },
    )
    assert patched.status_code == 200
    assert patched.json()["version"] == 2

    history = org.get(f"/api/admin/clients/{cid}/history").json()
    assert [h["source"] for h in history] == ["manual", "manual"]
    assert history[0]["changes"] == {
        "last_name": ["Meyer", "Wurst"],
        "department": [None, "Werkstatt"],
    }
    assert history[0]["changed_by_name"] == "Test Person"


def test_stale_version_is_rejected(org, db):
    """Kein stilles Überschreiben bei gleichzeitiger Bearbeitung (vgl. DOK-010)."""
    k = f.client(db, "0815")
    assert (
        org.patch(f"/api/admin/clients/{k.id}", json={"version": 1, "last_name": "A"}).status_code
        == 200
    )
    stale = org.patch(f"/api/admin/clients/{k.id}", json={"version": 1, "last_name": "B"})
    assert stale.status_code == 409
    db.expire_all()
    assert db.get(Client, k.id).last_name == "A"


def test_noop_patch_changes_nothing(org, db):
    k = f.client(db, "0815", last_name="Meyer")
    response = org.patch(f"/api/admin/clients/{k.id}", json={"version": 1, "last_name": " Meyer "})
    assert response.json()["version"] == 1
    assert db.execute(select(ClientHistory)).first() is None


def test_names_cannot_be_cleared_and_formulas_rejected(org, db):
    k = f.client(db, "0815")
    assert (
        org.patch(f"/api/admin/clients/{k.id}", json={"version": 1, "first_name": "  "}).status_code
        == 422
    )
    assert (
        org.patch(
            f"/api/admin/clients/{k.id}", json={"version": 1, "last_name": "=1+1"}
        ).status_code
        == 422
    )
    assert (
        org.post(
            "/api/admin/clients",
            json={
                "customer_number": "-1",
                "first_name": "A",
                "last_name": "B",
            },
        ).status_code
        == 422
    )


def test_customer_number_is_not_patchable(org, db):
    k = f.client(db, "0815")
    org.patch(f"/api/admin/clients/{k.id}", json={"version": 1, "customer_number": "9999"})
    db.expire_all()
    assert db.get(Client, k.id).customer_number == "0815"


def test_customer_number_correction_needs_reason(org, db):
    k = f.client(db, "815")
    f.client(db, "0816")
    url = f"/api/admin/clients/{k.id}/customer-number"
    assert org.post(url, json={"customer_number": "0815", "reason": "kurz"}).status_code == 422
    assert (
        org.post(
            url, json={"customer_number": "0816", "reason": "Tippfehler im Altsystem"}
        ).status_code
        == 409
    )
    ok = org.post(url, json={"customer_number": "0815", "reason": "Führende Null fehlte (Excel)"})
    assert ok.status_code == 200
    assert ok.json()["customer_number"] == "0815"
    entry = db.execute(
        select(ClientHistory).where(ClientHistory.source == "correction")
    ).scalar_one()
    assert entry.reason == "Führende Null fehlte (Excel)"
    assert entry.changes == {"customer_number": ["815", "0815"]}


# --------------------------------------------------------------------------- Archiv (KL-004)


def test_archive_hides_from_staff_and_restore(org, db, make_client):
    k = f.client(db, "0815")
    staff = f.user(db, "anna", Role.STAFF)
    f.assign(db, staff, k)
    anna = make_client()
    f.login(anna, "anna")
    assert anna.get(f"/api/clients/{k.id}").status_code == 200

    archived = org.post(f"/api/admin/clients/{k.id}/archive", json={"reason": "Ausgeschieden"})
    assert archived.json()["is_active"] is False
    assert anna.get(f"/api/clients/{k.id}").status_code == 404
    assert org.get("/api/admin/clients").json() == []
    assert len(org.get("/api/admin/clients", params={"include_archived": True}).json()) == 1

    org.post(f"/api/admin/clients/{k.id}/restore")
    assert anna.get(f"/api/clients/{k.id}").status_code == 200
    db.expire_all()
    assert db.get(Client, k.id) is not None  # nie physisch gelöscht


def test_staff_cannot_use_client_admin(client, db):
    k = f.client(db, "0815")
    f.user(db, "anna", Role.STAFF, Role.LEAD)
    f.login(client, "anna")
    for method, path in [
        ("get", f"/api/admin/clients/{k.id}"),
        ("get", f"/api/admin/clients/{k.id}/history"),
        ("get", "/api/admin/clients/export"),
        ("post", f"/api/admin/clients/{k.id}/archive"),
    ]:
        kwargs = {"json": {}} if method == "post" else {}
        assert getattr(client, method)(path, **kwargs).status_code == 403, path


# --------------------------------------------------------------------------- Export (CSV-009)


def test_export_neutralizes_formulas_and_keeps_zeros(org, db):
    k = f.client(db, "00815", last_name="Meyer")
    k.birth_place = "-Ort"  # beginnt mit Minus → würde als Formel gelesen
    db.commit()
    response = org.get("/api/admin/clients/export")
    assert response.status_code == 200
    assert response.headers["content-disposition"].startswith("attachment")
    text = response.content.decode("utf-8")
    assert text.startswith("﻿Kundennummer;")
    assert "00815;Monika;Meyer;;'-Ort;" in text
    assert db.execute(select(AuditEvent).where(AuditEvent.action == "client.exported")).scalar_one()


def test_export_can_be_reimported(org, db):
    org.post(
        "/api/admin/clients",
        json={
            "customer_number": "0815",
            "first_name": "Monika",
            "last_name": "Meyer",
            "birth_date": "1985-03-14",
        },
    )
    exported = org.get("/api/admin/clients/export").content
    job = org.post("/api/admin/imports", files={"file": ("x.csv", exported, "text/csv")}).json()
    assert job["preview_counts"]["unchanged"] == 1


# --------------------------------------------------------------------------- Fotos (KL-002)


@pytest.fixture(autouse=True)
def photo_purpose(db):
    from app.models import ConsentPurpose

    db.add(ConsentPurpose(key="photo", name="Profilfoto"))
    db.commit()


def grant_photo_consent(http, cid):
    purpose = next(p for p in http.get("/api/consent-purposes").json() if p["key"] == "photo")
    response = http.post(
        f"/api/clients/{cid}/consents",
        json={
            "purpose_id": purpose["id"],
            "decision": "granted",
            "declared_on": "2026-01-01",
            "given_by": "Klientin selbst",
        },
    )
    assert response.status_code == 201, response.text


def put_photo(http, cid, content: bytes, name="foto.png", mime="image/png", consent=True):
    if consent:
        grant_photo_consent(http, cid)
    return http.put(f"/api/admin/clients/{cid}/photo", files={"file": (name, content, mime)})


def test_photo_requires_consent(org, db):
    k = f.client(db, "0815")
    response = put_photo(org, k.id, image_bytes(), consent=False)
    assert response.status_code == 409 and "Einwilligung" in response.json()["detail"]


def test_photo_upload_reencodes_and_strips_metadata(org, db):
    k = f.client(db, "0815")
    exif = Image.Exif()
    exif[0x010E] = "Monika Meyer privat"  # ImageDescription
    response = put_photo(
        org, k.id, image_bytes("JPEG", (2000, 1500), exif.tobytes()), "foto.jpg", "image/jpeg"
    )
    assert response.status_code == 200, response.text
    assert response.json()["has_photo"] is True

    photo = org.get(f"/api/admin/clients/{k.id}/photo")
    assert photo.headers["content-type"] == "image/jpeg"
    assert "no-store" in photo.headers["cache-control"]
    stored = Image.open(io.BytesIO(photo.content))
    assert max(stored.size) == get_settings().photo_size_px
    assert not stored.getexif()
    assert b"Monika" not in photo.content

    db.expire_all()
    name = db.get(Client, k.id).photo_file
    assert "0815" not in name and str(k.id) not in name  # nicht ableitbarer Dateiname


def test_photo_rejects_non_images_and_large_files(org, db, monkeypatch):
    k = f.client(db, "0815")
    assert put_photo(org, k.id, b"<?php echo 1; ?>", "foto.jpg", "image/jpeg").status_code == 422
    assert put_photo(org, k.id, b"GIF89a" + b"\x00" * 50, "x.gif", "image/gif").status_code == 422
    monkeypatch.setattr(get_settings(), "photo_max_bytes", 2048)
    assert put_photo(org, k.id, image_bytes("PNG", (400, 400)) + b"\x00" * 4096).status_code == 413


def test_decompression_bomb_rejected(org, db, monkeypatch):
    k = f.client(db, "0815")
    monkeypatch.setattr(get_settings(), "photo_max_pixels", 10_000)
    assert put_photo(org, k.id, image_bytes("PNG", (500, 500))).status_code == 422


def test_photo_access_follows_client_permissions(org, db, make_client):
    """AUTH-010 / AT-13: Foto nur für Berechtigte, auch bei direkter URL."""
    k = f.client(db, "0815")
    put_photo(org, k.id, image_bytes())
    allowed = f.user(db, "anna", Role.STAFF)
    f.user(db, "bernd", Role.STAFF)  # ohne Zuordnung
    f.assign(db, allowed, k)

    anna, bernd = make_client(), make_client()
    f.login(anna, "anna")
    f.login(bernd, "bernd")
    assert anna.get(f"/api/clients/{k.id}/photo").status_code == 200
    assert bernd.get(f"/api/clients/{k.id}/photo").status_code == 404
    assert make_client().get(f"/api/clients/{k.id}/photo").status_code == 401


def test_photo_replace_and_delete_remove_files(org, db):
    k = f.client(db, "0815")
    put_photo(org, k.id, image_bytes())
    db.expire_all()
    first = db.get(Client, k.id).photo_file
    photo_dir = Path(get_settings().files_dir) / "photos"
    assert (photo_dir / first).exists()

    put_photo(org, k.id, image_bytes("PNG", (300, 300)))
    db.expire_all()
    second = db.get(Client, k.id).photo_file
    assert second != first and not (photo_dir / first).exists()

    assert org.delete(f"/api/admin/clients/{k.id}/photo").json()["has_photo"] is False
    assert not (photo_dir / second).exists()
    assert org.get(f"/api/admin/clients/{k.id}/photo").status_code == 404


def test_tampered_photo_reference_is_not_served(org, db):
    k = f.client(db, "0815")
    k.photo_file = "../../etc/passwd"
    db.commit()
    assert org.get(f"/api/admin/clients/{k.id}/photo").status_code == 404


# --------------------------------------------------------------------------- Übersicht (KL-003)


def test_staff_detail_shows_groups_and_assigned_staff(client, db):
    k = f.client(db, "0815")
    g_active, g_inactive = f.group(db, "Tischlerei"), f.group(db, "Alt", active=False)
    anna = f.user(db, "anna", Role.STAFF)
    f.client_in_group(db, k, g_active)
    f.client_in_group(db, k, g_inactive)
    f.assign(db, anna, k)
    f.login(client, "anna")
    detail = client.get(f"/api/clients/{k.id}").json()
    assert detail["groups"] == ["Tischlerei"]
    assert detail["assigned_staff"] == ["Test Person"]
    assert detail["has_photo"] is False


@pytest.mark.skipif(not IS_POSTGRES, reason="Trigger existiert nur in PostgreSQL")
def test_client_history_is_append_only(org, db):
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    org.post(
        "/api/admin/clients", json={"customer_number": "1", "first_name": "A", "last_name": "B"}
    )
    with pytest.raises(DBAPIError):
        db.execute(text("UPDATE client_history SET source = 'x'"))
    db.rollback()
    with pytest.raises(DBAPIError):
        db.execute(text("DELETE FROM client_history"))
    db.rollback()

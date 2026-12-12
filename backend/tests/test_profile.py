"""Eigenes Profil, Passwort, Profilbild und Benachrichtigungen (AUTH-001, AUTH-008, SEC-003)."""

import io
from datetime import timedelta

import pytest
from PIL import Image
from sqlalchemy import select

from app.documentation.service import berlin_today
from app.files import organization as ORG
from app.models import AuditEvent, AuthSession, ClientDocType, ClientDocument, Role
from app.stammdaten import photos
from tests import factories as f

TODAY = berlin_today()
NEW_PASSWORD = "Ganz-neues-Passwort-2026"  # noqa: S105


def image(fmt="PNG", exif: bytes | None = None) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (900, 600), (0, 105, 180)).save(
        buffer, format=fmt, **({"exif": exif} if exif else {})
    )
    return buffer.getvalue()


@pytest.fixture
def anna(db, client):
    user = f.user(db, "anna", Role.STAFF)
    group = f.group(db, "Tischlerei")
    f.user_in_group(db, user, group)
    f.user_in_group(db, user, f.group(db, "Garten"), expired=True)
    f.login(client, "anna")
    return user


# ------------------------------------------------------------------------------ Profil


def test_profile_shows_own_data_and_active_groups(client, db, anna):
    ORG.put(db, ORG.ORG_NAME, "Musterorganisation gGmbH", anna.id)
    db.commit()
    profile = client.get("/api/me/profile").json()
    assert profile["username"] == "anna" and profile["roles"] == ["Betreuungskraft"]
    assert [g["name"] for g in profile["groups"]] == ["Tischlerei"]  # abgelaufene fehlen
    assert profile["email"] is None and profile["has_avatar"] is False
    assert profile["organization_name"] == "Musterorganisation gGmbH"
    me = client.get("/api/auth/me").json()
    assert me["organization_name"] == "Musterorganisation gGmbH" and me["avatar_version"] is None


def test_profile_requires_login(client):
    assert client.get("/api/me/profile").status_code == 401
    assert client.get("/api/me/notifications").status_code == 401
    assert client.get("/api/me/avatar").status_code == 401
    assert client.get("/api/me/reminders").status_code == 401


def test_email_can_be_set_validated_and_removed(client, db, anna):
    saved = client.patch("/api/me/profile", json={"email": "Anna.Beispiel@Example.org"})
    assert saved.status_code == 200 and saved.json()["email"] == "anna.beispiel@example.org"
    assert client.patch("/api/me/profile", json={"email": "keine-adresse"}).status_code == 422
    assert client.patch("/api/me/profile", json={"email": ""}).json()["email"] is None
    # Prüfprotokoll nennt nur das Feld, nicht die Adresse (SEC-003)
    events = db.execute(
        select(AuditEvent).where(AuditEvent.action == "user.profile_updated")
    ).scalars()
    assert all(e.details == {"fields": ["email"]} for e in events)


# ---------------------------------------------------------------------------- Passwort


def test_password_change_keeps_this_session_and_ends_others(client, db, anna, make_client):
    other = make_client()
    f.login(other, "anna")
    assert other.get("/api/auth/me").status_code == 200

    body = {"current_password": f.PASSWORD, "new_password": NEW_PASSWORD}
    assert client.post("/api/me/password", json=body).status_code == 204
    assert client.get("/api/auth/me").status_code == 200  # diese Sitzung bleibt
    assert other.get("/api/auth/me").status_code == 401  # andere Geräte abgemeldet
    assert db.execute(select(AuthSession).where(AuthSession.user_id == anna.id)).scalars().all()

    fresh = make_client()
    assert (
        fresh.post("/api/auth/login", json={"username": "anna", "password": f.PASSWORD}).status_code
        == 401
    )
    f.login(fresh, "anna", NEW_PASSWORD)
    actions = {e.action for e in db.execute(select(AuditEvent)).scalars()}
    assert "user.password_changed" in actions


def test_password_change_rejects_wrong_weak_and_same(client, anna):
    url = "/api/me/password"
    wrong = client.post(url, json={"current_password": "falsch", "new_password": NEW_PASSWORD})
    assert wrong.status_code == 422 and "aktuelle Passwort" in wrong.json()["detail"]
    weak = client.post(url, json={"current_password": f.PASSWORD, "new_password": "kurz"})
    assert weak.status_code == 422
    same = client.post(url, json={"current_password": f.PASSWORD, "new_password": f.PASSWORD})
    assert same.status_code == 422
    # das alte Passwort gilt weiter
    assert (
        client.post(
            url, json={"current_password": f.PASSWORD, "new_password": NEW_PASSWORD}
        ).status_code
        == 204
    )


def test_password_change_is_rate_limited(client, anna):
    url = "/api/me/password"
    for _ in range(5):
        r = client.post(url, json={"current_password": "falsch", "new_password": NEW_PASSWORD})
        assert r.status_code == 422
    blocked = client.post(url, json={"current_password": f.PASSWORD, "new_password": NEW_PASSWORD})
    assert blocked.status_code == 429


def test_password_change_needs_csrf_token(client, anna):
    client.headers.pop("X-CSRF-Token", None)
    r = client.post(
        "/api/me/password", json={"current_password": f.PASSWORD, "new_password": NEW_PASSWORD}
    )
    assert r.status_code == 403


# --------------------------------------------------------------------------- Profilbild


def test_avatar_upload_reencoded_and_only_own(client, db, anna, make_client):
    exif = Image.Exif()
    exif[0x010F] = "Geheime-Kamera"
    up = client.put(
        "/api/me/avatar", files={"file": ("ich.jpg", image("JPEG", exif.tobytes()), "image/jpeg")}
    )
    assert up.status_code == 200 and up.json()["has_avatar"] is True
    got = client.get("/api/me/avatar")
    assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg"
    assert "no-store" in got.headers["cache-control"]
    assert b"Geheime-Kamera" not in got.content  # Metadaten entfernt
    with Image.open(io.BytesIO(got.content)) as img:
        assert max(img.size) <= 512
    assert client.get("/api/auth/me").json()["avatar_version"]

    # Ein anderer Benutzer sieht über diesen Endpunkt nur sein eigenes (hier: kein) Bild
    f.user(db, "bernd", Role.STAFF)
    bernd = make_client()
    f.login(bernd, "bernd")
    assert bernd.get("/api/me/avatar").status_code == 404

    # Ersetzen löscht die alte Datei, Löschen entfernt das Bild
    db.refresh(anna)
    old = anna.avatar_file
    client.put("/api/me/avatar", files={"file": ("neu.png", image("PNG"), "image/png")})
    assert photos.photo_path(old) is None
    assert client.delete("/api/me/avatar").json()["has_avatar"] is False
    assert client.get("/api/me/avatar").status_code == 404


def test_avatar_rejects_non_images(client, anna):
    bad = client.put(
        "/api/me/avatar", files={"file": ("x.png", b"<script>alert(1)</script>", "image/png")}
    )
    assert bad.status_code == 422
    assert client.get("/api/me/profile").json()["has_avatar"] is False


# ----------------------------------------------------------------- Benachrichtigungen


def draft(http, client_id):
    r = http.post(
        "/api/documentations",
        json={
            "doc_type": "quick",
            "service_date": TODAY.isoformat(),
            "content": "Kurznotiz",
            "participants": [{"client_id": str(client_id)}],
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_notifications_count_only_own_drafts(client, db, anna, make_client):
    assert client.get("/api/me/notifications").json() == {"total": 0, "notifications": []}
    group = f.group(db, "Montage")
    k = f.client(db, "0815")
    f.client_in_group(db, k, group)
    f.user_in_group(db, anna, group)
    bernd = f.user(db, "bernd", Role.STAFF)
    f.user_in_group(db, bernd, group)
    other = make_client()
    f.login(other, "bernd")

    draft(client, k.id)
    draft(client, k.id)
    draft(other, k.id)
    mine = client.get("/api/me/notifications").json()
    assert mine["total"] == 2
    note = mine["notifications"][0]
    assert (note["key"], note["count"], note["target"]) == ("drafts", 2, "drafts")
    assert other.get("/api/me/notifications").json()["total"] == 1


def test_notifications_due_documents_follow_client_access(client, db, anna, make_client):
    group = f.group(db, "Montage")
    mine, foreign = f.client(db, "0815", last_name="Meyer"), f.client(db, "0816")
    f.client_in_group(db, mine, group)
    f.user_in_group(db, anna, group)
    doc_type = ClientDocType(name="Bescheid")
    db.add(doc_type)
    db.flush()

    def document(c, **dates):
        db.add(
            ClientDocument(
                client_id=c.id,
                doc_type_id=doc_type.id,
                title="Bescheid",
                filename="b.pdf",
                storage_name="x" * 32,
                content_type="application/pdf",
                size_bytes=1,
                sha256="0" * 64,
                scan_status="clean",
                uploaded_by=anna.id,
                **dates,
            )
        )

    document(mine, review_on=TODAY + timedelta(days=3))  # fällig (innerhalb 14 Tagen)
    document(mine, valid_until=TODAY - timedelta(days=1))  # abgelaufen
    document(mine, review_on=TODAY + timedelta(days=60))  # noch nicht fällig
    document(foreign, review_on=TODAY)  # fremder Klient: darf nicht erscheinen
    db.commit()

    result = client.get("/api/me/notifications").json()
    note = next(n for n in result["notifications"] if n["key"] == "documents_due")
    assert note["count"] == 2 and note["severity"] == "warning"
    assert [(i["label"], i["client_id"]) for i in note["items"]] == [
        (f"Meyer, {mine.first_name} (2)", str(mine.id))
    ]
    # Benutzer ohne Zuordnung sieht nichts davon
    f.user(db, "fremd", Role.STAFF)
    stranger = make_client()
    f.login(stranger, "fremd")
    assert stranger.get("/api/me/notifications").json()["total"] == 0
    assert stranger.get("/api/me/reminders").json() == []

    # Termine fürs Dashboard: mit Datum, sortiert, nur zugängliche Klienten
    items = client.get("/api/me/reminders").json()
    assert [(i["kind"], i["days"], i["client_name"]) for i in items] == [
        ("expired", -1, f"{mine.first_name} Meyer"),
        ("review", 3, f"{mine.first_name} Meyer"),
    ]
    assert items[0]["title"] == "Bescheid" and items[0]["client_id"] == str(mine.id)

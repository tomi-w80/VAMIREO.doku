"""Impressum und Datenschutzerklärung (Nr. 45)."""

from sqlalchemy import select

from app.models import AuditEvent, Role
from tests import factories as f


def test_imprint_is_public_and_only_system_admin_edits(client, db, make_client):
    """Impressum ohne Anmeldung lesbar; pflegen nur die Systemadministration (Sys → Organisation,
    HL-404). Die Organisationsadministration hat dieses Recht seit 0.3.0 nicht mehr."""
    assert client.get("/api/public/imprint").json() == {"organization": None, "text": None}
    f.user(db, "org", Role.SYSTEM_ADMIN)
    f.user(db, "anna", Role.STAFF)
    f.user(db, "olga", Role.ORG_ADMIN)
    org, anna, olga = make_client(), make_client(), make_client()
    f.login(org, "org")
    f.login(anna, "anna")
    f.login(olga, "olga")
    text = "Lebenshilfe Musterkreis gGmbH\r\nMusterstraße 1\r\n\r\nE-Mail: info@example.org"
    assert anna.put("/api/admin/organization/imprint", json={"text": text}).status_code == 403
    assert olga.put("/api/admin/organization/imprint", json={"text": text}).status_code == 403
    anon = make_client()
    assert anon.put("/api/admin/organization/imprint", json={"text": text}).status_code == 401
    org.put("/api/admin/organization", json={"name": "Lebenshilfe Musterkreis gGmbH"})
    saved = org.put("/api/admin/organization/imprint", json={"text": text})
    assert saved.status_code == 200
    assert saved.json()["imprint"] == text.replace("\r\n", "\n")
    public = anon.get("/api/public/imprint")
    assert public.status_code == 200
    assert public.json() == {
        "organization": "Lebenshilfe Musterkreis gGmbH",
        "text": text.replace("\r\n", "\n"),
    }
    # Nur diese beiden Angaben – kein Logo, keine weiteren Einstellungen
    assert set(public.json()) == {"organization", "text"}
    too_long = org.put("/api/admin/organization/imprint", json={"text": "x" * 20001})
    assert too_long.status_code == 422
    assert org.put("/api/admin/organization/imprint", json={"text": "  "}).json()["imprint"] is None
    assert anon.get("/api/public/imprint").json()["text"] is None
    assert "organization.imprint_set" in set(db.execute(select(AuditEvent.action)).scalars())


def test_imprint_reachable_while_password_change_pending(client, db, make_client):
    """Auch ein Konto, das noch sein Passwort ändern muss, sieht das Impressum."""
    user = f.user(db, "neu", Role.STAFF)
    http = make_client()
    f.login(http, "neu")
    user.must_change_password = True
    db.commit()
    assert http.get("/api/clients").status_code == 403
    assert http.get("/api/public/imprint").status_code == 200


def test_privacy_is_public_like_imprint(client, db, make_client):
    f.user(db, "org", Role.SYSTEM_ADMIN)
    org = make_client()
    f.login(org, "org")
    assert client.get("/api/public/privacy").json()["text"] is None
    saved = org.put("/api/admin/organization/privacy", json={"text": "Verantwortlich: …"})
    assert saved.json()["privacy"] == "Verantwortlich: …"
    assert make_client().get("/api/public/privacy").json()["text"] == "Verantwortlich: …"
    f.user(db, "anna", Role.STAFF)
    anna = make_client()
    f.login(anna, "anna")
    assert anna.put("/api/admin/organization/privacy", json={"text": "x"}).status_code == 403
    assert "organization.privacy_set" in set(db.execute(select(AuditEvent.action)).scalars())

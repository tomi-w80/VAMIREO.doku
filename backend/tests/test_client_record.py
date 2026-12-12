"""Klientenakte: Dokumente, wichtige Hinweise, Einwilligungen (KL-003, KL-005, DAT-001 … 003)."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.documentation.service import berlin_today
from app.models import AuditEvent, ClientDocType, ConsentPurpose, Role
from tests import factories as f

TODAY = berlin_today()
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


@pytest.fixture
def akte(db, client, make_client):
    g = f.group(db, "Tischlerei")
    k1, k2 = f.client(db, "0815"), f.client(db, "0816")
    f.client_in_group(db, k1, g)
    users = {"anna": Role.STAFF, "carla": Role.LEAD, "org": Role.ORG_ADMIN, "bernd": Role.STAFF}
    http = {}
    for name, role in users.items():
        u = f.user(db, name, role)
        if name in ("anna", "carla"):
            f.user_in_group(db, u, g)
        http[name] = client if name == "anna" else make_client()
        f.login(http[name], name)
    bescheid = ClientDocType(name="Bescheid")
    alt = ClientDocType(name="Alt", is_active=False)
    photo = ConsentPurpose(key="photo", name="Profilfoto")
    third = ConsentPurpose(key=None, name="Weitergabe an Dritte")
    db.add_all([bescheid, alt, photo, third])
    db.commit()
    return {
        "k1": k1,
        "k2": k2,
        "http": http,
        "bescheid": bescheid,
        "alt": alt,
        "photo": photo,
        "third": third,
    }


def upload(http, cid, doc_type, **form):
    data = {"doc_type_id": str(doc_type.id), "title": "Bewilligungsbescheid 2026", **form}
    return http.post(
        f"/api/clients/{cid}/documents",
        data=data,
        files={"file": ("bescheid.pdf", PDF, "application/pdf")},
    )


# ----------------------------------------------------------------------- Dokumente


def test_staff_uploads_documents_with_dates(akte, db):
    anna, k1 = akte["http"]["anna"], akte["k1"]
    soon = (TODAY + timedelta(days=7)).isoformat()
    past = (TODAY - timedelta(days=1)).isoformat()
    response = upload(
        anna, k1.id, akte["bescheid"], valid_until=past, review_on=soon, document_date="2026-01-15"
    )
    assert response.status_code == 201, response.text
    doc = response.json()
    assert doc["doc_type"]["name"] == "Bescheid" and doc["expired"] and doc["review_due"]
    assert doc["filename"] == "bescheid.pdf" and doc["scan_status"] == "not_scanned"
    file = anna.get(f"/api/clients/{k1.id}/documents/{doc['id']}/file")
    assert file.status_code == 200 and file.content == PDF
    assert file.headers["content-disposition"].startswith("attachment")
    assert upload(anna, k1.id, akte["alt"]).status_code == 422  # deaktivierte Dokumentart
    patched = anna.patch(
        f"/api/clients/{k1.id}/documents/{doc['id']}",
        json={"title": "Bescheid Eingliederungshilfe", "valid_until": None},
    )
    assert patched.json()["title"] == "Bescheid Eingliederungshilfe"
    assert patched.json()["expired"] is False
    actions = {e.action for e in db.execute(select(AuditEvent)).scalars()}
    assert {"client_document.uploaded", "client_document.downloaded"} <= actions


def test_only_lead_archives_documents(akte):
    anna, carla, k1 = akte["http"]["anna"], akte["http"]["carla"], akte["k1"]
    doc = upload(anna, k1.id, akte["bescheid"]).json()
    url = f"/api/clients/{k1.id}/documents/{doc['id']}"
    assert anna.post(f"{url}/archive", json={"reason": "veraltet"}).status_code == 403
    archived = carla.post(f"{url}/archive", json={"reason": "durch neuen Bescheid ersetzt"})
    assert archived.json()["status"] == "archived"
    assert anna.get(f"/api/clients/{k1.id}/documents").json() == []
    assert (
        len(anna.get(f"/api/clients/{k1.id}/documents", params={"include_archived": True}).json())
        == 1
    )
    # Archiv ist kein Löschen: Datei weiter abrufbar
    assert anna.get(f"{url}/file").status_code == 200
    assert anna.patch(url, json={"title": "x"}).status_code == 409
    assert carla.post(f"{url}/restore").json()["status"] == "active"


def test_record_access_follows_client_access(akte):
    http, k1, k2 = akte["http"], akte["k1"], akte["k2"]
    doc = upload(http["anna"], k1.id, akte["bescheid"]).json()
    bernd = http["bernd"]
    for path in ("documents", "notes", "consents"):
        assert bernd.get(f"/api/clients/{k1.id}/{path}").status_code == 404
    assert bernd.get(f"/api/clients/{k1.id}/documents/{doc['id']}/file").status_code == 404
    assert upload(http["anna"], k2.id, akte["bescheid"]).status_code == 404
    # Organisationsadministration pflegt alle Akten
    assert upload(http["org"], k2.id, akte["bescheid"]).status_code == 201


def test_malicious_upload_rejected(akte):
    anna, k1 = akte["http"]["anna"], akte["k1"]
    bad = anna.post(
        f"/api/clients/{k1.id}/documents",
        data={"doc_type_id": str(akte["bescheid"].id), "title": "x"},
        files={"file": ("tool.exe", b"MZ" + b"\0" * 64, "application/octet-stream")},
    )
    assert bad.status_code == 422


# ----------------------------------------------------------------------- Hinweise


def test_notes_lifecycle(akte):
    anna, k1 = akte["http"]["anna"], akte["k1"]
    created = anna.post(
        f"/api/clients/{k1.id}/notes", json={"text": "Verträgt keine lauten Räume."}
    ).json()
    expired = anna.post(
        f"/api/clients/{k1.id}/notes",
        json={
            "text": "Abholung diese Woche durch Bruder.",
            "valid_until": (TODAY - timedelta(days=1)).isoformat(),
        },
    ).json()
    assert expired["expired"] is True
    visible = anna.get(f"/api/clients/{k1.id}/notes").json()
    assert [n["id"] for n in visible] == [created["id"]]
    updated = anna.put(
        f"/api/clients/{k1.id}/notes/{created['id']}",
        json={"text": "Verträgt keine lauten Räume (Gehörschutz nutzen)."},
    ).json()
    assert "Gehörschutz" in updated["text"]
    anna.post(f"/api/clients/{k1.id}/notes/{created['id']}/archive")
    assert anna.get(f"/api/clients/{k1.id}/notes").json() == []
    everything = anna.get(f"/api/clients/{k1.id}/notes", params={"include_inactive": True}).json()
    assert len(everything) == 2
    assert anna.post(f"/api/clients/{k1.id}/notes", json={"text": "x" * 501}).status_code == 422


# ----------------------------------------------------------------------- Einwilligungen


def consent(http, cid, purpose, **extra):
    data = {
        "purpose_id": str(purpose.id),
        "decision": "granted",
        "declared_on": TODAY.isoformat(),
        "given_by": "Gesetzliche Betreuung",
    }
    data.update(extra)
    return http.post(f"/api/clients/{cid}/consents", json=data)


def test_consents_by_staff_with_access_and_photo_gate(akte, db):
    """Entscheidung Nr. 24: Einwilligungen pflegen die Bezugsmitarbeitenden (Betreuungskräfte)."""
    http, k1 = akte["http"], akte["k1"]
    # Betreuungskraft ohne Zugriff auf den Klienten: weder erfassen noch Existenz erkennen
    assert consent(http["bernd"], k1.id, akte["photo"]).status_code == 404
    # ohne Einwilligung kein Foto (Org.-Admin lädt Fotos hoch)
    org = http["org"]
    png = PDF  # Inhalt egal – die Einwilligungsprüfung kommt vor der Bildprüfung
    no_consent = org.put(
        f"/api/admin/clients/{k1.id}/photo", files={"file": ("f.png", png, "image/png")}
    )
    assert no_consent.status_code == 409

    created = consent(http["anna"], k1.id, akte["photo"])
    assert created.status_code == 201
    overview = created.json()
    states = {s["purpose"]["name"]: s["state"] for s in overview["summary"]}
    assert states == {"Profilfoto": "granted", "Weitergabe an Dritte": "missing"}
    with_consent = org.put(
        f"/api/admin/clients/{k1.id}/photo", files={"file": ("f.png", png, "image/png")}
    )
    assert with_consent.status_code == 422  # jetzt greift die Bildprüfung

    consent_id = overview["history"][0]["id"]
    revoke_url = f"/api/clients/{k1.id}/consents/{consent_id}/revoke"
    assert http["bernd"].post(revoke_url, json={"revoked_on": TODAY.isoformat()}).status_code == 404
    revoked = http["anna"].post(
        f"/api/clients/{k1.id}/consents/{consent_id}/revoke",
        json={"revoked_on": TODAY.isoformat(), "note": "mündlich"},
    )
    assert {s["purpose"]["name"]: s["state"] for s in revoked.json()["summary"]}[
        "Profilfoto"
    ] == "revoked"
    assert (
        org.put(
            f"/api/admin/clients/{k1.id}/photo", files={"file": ("f.png", png, "image/png")}
        ).status_code
        == 409
    )
    # Verlauf bleibt vollständig; Leitung sieht ihn ebenso
    history = http["carla"].get(f"/api/clients/{k1.id}/consents").json()["history"]
    assert len(history) == 1 and history[0]["revoked_on"] == TODAY.isoformat()
    actions = {e.action for e in db.execute(select(AuditEvent)).scalars()}
    assert {"client_consent.recorded", "client_consent.revoked"} <= actions


def test_consent_rules(akte):
    carla, k1, k2 = akte["http"]["carla"], akte["k1"], akte["k2"]
    tomorrow = (TODAY + timedelta(days=1)).isoformat()
    assert consent(carla, k1.id, akte["third"], declared_on=tomorrow).status_code == 422
    past = (TODAY - timedelta(days=10)).isoformat()
    expired = consent(
        carla,
        k1.id,
        akte["third"],
        declared_on=past,
        valid_until=(TODAY - timedelta(days=1)).isoformat(),
    ).json()
    assert {s["purpose"]["name"]: s["state"] for s in expired["summary"]}[
        "Weitergabe an Dritte"
    ] == "expired"
    refused = consent(carla, k1.id, akte["third"], decision="refused").json()
    assert {s["purpose"]["name"]: s["state"] for s in refused["summary"]}[
        "Weitergabe an Dritte"
    ] == "refused"
    refused_id = next(h["id"] for h in refused["history"] if h["decision"] == "refused")
    assert (
        carla.post(
            f"/api/clients/{k1.id}/consents/{refused_id}/revoke",
            json={"revoked_on": TODAY.isoformat()},
        ).status_code
        == 409
    )
    # Dokument eines anderen Klienten darf nicht verknüpft werden
    org = akte["http"]["org"]
    other_doc = upload(org, k2.id, akte["bescheid"]).json()
    assert consent(carla, k1.id, akte["photo"], document_id=other_doc["id"]).status_code == 422


def test_catalog_admin(akte):
    anna, carla = akte["http"]["anna"], akte["http"]["carla"]
    assert anna.post("/api/admin/client-doc-types", json={"name": "Zeugnis"}).status_code == 403
    created = carla.post("/api/admin/client-doc-types", json={"name": "Zeugnis"})
    assert created.status_code == 201
    assert carla.post("/api/admin/client-doc-types", json={"name": "Zeugnis"}).status_code == 409
    assert "Zeugnis" in [t["name"] for t in anna.get("/api/client-doc-types").json()]
    # Zwecke mit Schlüssel (von der Software geprüft) sind nicht deaktivierbar
    photo = akte["photo"]
    assert carla.post(f"/api/admin/consent-purposes/{photo.id}/deactivate").status_code == 409
    assert (
        carla.patch(
            f"/api/admin/consent-purposes/{photo.id}", json={"name": "Profilfoto (Klientenakte)"}
        ).status_code
        == 200
    )

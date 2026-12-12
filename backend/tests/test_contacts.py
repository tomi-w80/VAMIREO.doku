"""Kontaktpersonen (VAMIREO.sys) und Zuordnung zu Klienten mit Zeitraum."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.documentation.service import berlin_today
from app.models import AuditEvent, ContactRole, Role
from tests import factories as f

TODAY = berlin_today()


@pytest.fixture
def setup(db, client, make_client):
    g = f.group(db, "Tischlerei")
    anna = f.user(db, "anna", Role.STAFF)
    f.user_in_group(db, anna, g)
    k1, k2 = f.client(db, "0815"), f.client(db, "0816")
    f.client_in_group(db, k1, g)
    f.user(db, "leitung", Role.LEAD)
    f.user(db, "org", Role.ORG_ADMIN)
    f.user(db, "fremd", Role.STAFF)
    roles = {}
    for name in ("Arzt/Ärztin", "Gesetzliche Betreuung", "Kostenträger"):
        r = ContactRole(name=name)
        db.add(r)
        db.commit()
        roles[name] = r
    http = {"anna": client}
    f.login(client, "anna")
    for name in ("leitung", "org", "fremd"):
        http[name] = make_client()
        f.login(http[name], name)
    return {"k1": k1, "k2": k2, "roles": roles, "http": http}


def person(http, roles, **extra):
    data = {
        "kind": "person",
        "first_name": "Erika",
        "last_name": "Musterärztin",
        "phone": "03946 000000",
        "email": "praxis@example.org",
        "role_ids": [str(r.id) for r in roles],
    }
    data.update(extra)
    response = http.post("/api/admin/contact-persons", json=data)
    assert response.status_code == 201, response.text
    return response.json()


def assign(http, client_id, person_id, role_id, **extra):
    data = {"person_id": person_id, "role_id": str(role_id), "valid_from": TODAY.isoformat()}
    data.update(extra)
    return http.post(f"/api/clients/{client_id}/contacts", json=data)


# ----------------------------------------------------------------------- Stammdaten


def test_lead_and_org_admin_manage_persons(setup):
    http, roles = setup["http"], setup["roles"]
    p = person(http["leitung"], [roles["Arzt/Ärztin"]], title="Dr. med.")
    assert p["display_name"] == "Dr. med. Erika Musterärztin"
    assert [r["name"] for r in p["roles"]] == ["Arzt/Ärztin"]
    person(
        http["org"],
        [roles["Kostenträger"]],
        kind="organization",
        last_name=None,
        first_name=None,
        organization="Landkreis Musterkreis",
    )
    anna = http["anna"]
    assert anna.post("/api/admin/contact-roles", json={"name": "X"}).status_code == 403
    # Suche für Zuordnungen: für alle, aber ohne Kontaktdaten
    hits = anna.get("/api/contact-persons", params={"q": "muster"}).json()
    assert {h["display_name"] for h in hits} == {
        "Dr. med. Erika Musterärztin",
        "Landkreis Musterkreis",
    }
    assert "phone" not in hits[0] and "email" not in hits[0]


def test_staff_creates_and_edits_persons_but_not_archive(setup):
    """Entscheidung Nr. 25: Betreuungskräfte pflegen Kontaktpersonen; Archivieren bleibt Leitung."""
    http, roles = setup["http"], setup["roles"]
    anna = http["anna"]
    role = roles["Gesetzliche Betreuung"]
    p = person(anna, [role], first_name="Paul", last_name="Betreuungsbeispiel")
    assert anna.get("/api/admin/contact-persons").status_code == 200
    body = {
        "kind": "person",
        "first_name": "Paul",
        "last_name": "Betreuungsbeispiel",
        "phone": "01234 5678",
        "role_ids": [str(role.id)],
    }
    changed = anna.put(f"/api/admin/contact-persons/{p['id']}", json=body)
    assert changed.status_code == 200 and changed.json()["phone"] == "01234 5678"
    assert anna.post(f"/api/admin/contact-persons/{p['id']}/archive").status_code == 403
    assert http["leitung"].post(f"/api/admin/contact-persons/{p['id']}/archive").status_code == 200
    # Kontaktrollen bleiben der Leitung vorbehalten
    assert anna.get("/api/admin/contact-roles").status_code == 403


def test_multiple_roles_and_validation(setup):
    http, roles = setup["http"], setup["roles"]
    lead = http["leitung"]
    p = person(lead, [roles["Gesetzliche Betreuung"], roles["Arzt/Ärztin"]])
    assert len(p["roles"]) == 2
    base = {"kind": "person", "last_name": "X", "role_ids": [str(roles["Kostenträger"].id)]}
    assert (
        lead.post("/api/admin/contact-persons", json={**base, "last_name": None}).status_code == 422
    )
    assert (
        lead.post("/api/admin/contact-persons", json={**base, "kind": "organization"}).status_code
        == 422
    )
    assert (
        lead.post("/api/admin/contact-persons", json={**base, "email": "kein-mail"}).status_code
        == 422
    )
    assert (
        lead.post("/api/admin/contact-persons", json={**base, "last_name": "=1+1"}).status_code
        == 422
    )
    assert lead.post("/api/admin/contact-persons", json={**base, "role_ids": []}).status_code == 422
    updated = lead.put(
        f"/api/admin/contact-persons/{p['id']}",
        json={
            **base,
            "last_name": "Neuname",
            "role_ids": [str(roles["Kostenträger"].id)],
        },
    ).json()
    assert updated["display_name"] == "Neuname" and [r["name"] for r in updated["roles"]] == [
        "Kostenträger"
    ]


def test_role_catalog(setup):
    lead = setup["http"]["leitung"]
    created = lead.post("/api/admin/contact-roles", json={"name": "Pflegeperson"})
    assert created.status_code == 201
    assert lead.post("/api/admin/contact-roles", json={"name": "Pflegeperson"}).status_code == 409
    lead.post(f"/api/admin/contact-roles/{created.json()['id']}/deactivate")
    active = [r["name"] for r in setup["http"]["anna"].get("/api/contact-roles").json()]
    assert "Pflegeperson" not in active and "Kostenträger" in active


# ----------------------------------------------------------------------- Zuordnung


def test_assign_with_period_and_history(setup, db):
    http, roles, k1 = setup["http"], setup["roles"], setup["k1"]
    arzt = roles["Arzt/Ärztin"]
    p = person(http["leitung"], [arzt])
    anna = http["anna"]
    start = (TODAY - timedelta(days=100)).isoformat()
    created = assign(
        anna, k1.id, p["id"], arzt.id, valid_from=start, is_emergency=True, note="Hausärztin"
    )
    assert created.status_code == 201, created.text
    contact = created.json()
    assert contact["status"] == "active" and contact["is_emergency"] is True
    assert contact["person"]["phone"] == "03946 000000"  # Kontaktdaten in der Akte sichtbar

    # gleiche Person/Rolle im überlappenden Zeitraum → Konflikt
    assert assign(anna, k1.id, p["id"], arzt.id).status_code == 409

    ended = anna.post(f"/api/clients/{k1.id}/contacts/{contact['id']}/end", json={}).json()
    assert ended["valid_until"] == TODAY.isoformat()
    # endet heute → heute noch aktiv; ab morgen beendet
    yesterday = (TODAY - timedelta(days=1)).isoformat()
    ended = anna.patch(
        f"/api/clients/{k1.id}/contacts/{contact['id']}", json={"valid_until": yesterday}
    ).json()
    assert ended["status"] == "ended"
    assert anna.get(f"/api/clients/{k1.id}/contacts").json() == []
    history = anna.get(f"/api/clients/{k1.id}/contacts", params={"include_ended": True}).json()
    assert [h["id"] for h in history] == [contact["id"]]

    # neue, nicht überlappende Zuordnung ab morgen → „future“
    tomorrow = (TODAY + timedelta(days=1)).isoformat()
    future = assign(anna, k1.id, p["id"], arzt.id, valid_from=tomorrow).json()
    assert future["status"] == "future"
    actions = {e.action for e in db.execute(select(AuditEvent)).scalars()}
    assert {"client_contact.created", "client_contact.ended", "client_contact.updated"} <= actions


def test_assignment_validation(setup):
    http, roles, k1 = setup["http"], setup["roles"], setup["k1"]
    p = person(http["leitung"], [roles["Arzt/Ärztin"]])
    anna = http["anna"]
    # Rolle, die die Person nicht hat
    assert assign(anna, k1.id, p["id"], roles["Kostenträger"].id).status_code == 422
    # Ende vor Beginn
    bad = assign(
        anna,
        k1.id,
        p["id"],
        roles["Arzt/Ärztin"].id,
        valid_until=(TODAY - timedelta(days=1)).isoformat(),
    )
    assert bad.status_code == 422
    # archivierte Person nicht neu zuordenbar
    http["leitung"].post(f"/api/admin/contact-persons/{p['id']}/archive")
    assert assign(anna, k1.id, p["id"], roles["Arzt/Ärztin"].id).status_code == 422
    assert anna.get("/api/contact-persons", params={"q": "muster"}).json() == []


def test_contacts_follow_client_access(setup):
    http, roles, k1, k2 = setup["http"], setup["roles"], setup["k1"], setup["k2"]
    p = person(http["leitung"], [roles["Arzt/Ärztin"]])
    assign(http["anna"], k1.id, p["id"], roles["Arzt/Ärztin"].id)
    # fremde Mitarbeiterin und Leitung ohne Zuordnung: kein Zugriff auf die Akte
    for name in ("fremd", "leitung"):
        assert http[name].get(f"/api/clients/{k1.id}/contacts").status_code == 404
        assert assign(http[name], k1.id, p["id"], roles["Arzt/Ärztin"].id).status_code == 404
    # Anna sieht K2 nicht
    assert http["anna"].get(f"/api/clients/{k2.id}/contacts").status_code == 404
    # Organisationsadministration pflegt alle Klienten
    assert len(http["org"].get(f"/api/clients/{k1.id}/contacts").json()) == 1
    assert assign(http["org"], k2.id, p["id"], roles["Arzt/Ärztin"].id).status_code == 201
    # Kontaktperson zählt jetzt zwei Klienten (n:m)
    persons = http["leitung"].get("/api/admin/contact-persons").json()
    assert persons[0]["client_count"] == 2


def test_duplicate_check(setup):
    http, roles = setup["http"], setup["roles"]
    lead = http["leitung"]
    arzt = roles["Arzt/Ärztin"]
    first = person(lead, [arzt], city="Quedlinburg")
    data = {
        "kind": "person",
        "first_name": "erika",
        "last_name": "MUSTERAERZTIN",
        "city": "quedlinburg",
        "role_ids": [str(arzt.id)],
    }
    warned = lead.post("/api/admin/contact-persons", json=data)
    assert warned.status_code == 409
    detail = warned.json()["detail"]
    assert detail["duplicates"][0]["id"] == first["id"]
    # anderer Ort → keine Dublette; ohne Vorname → mögliche Dublette
    assert (
        lead.post("/api/admin/contact-persons", json={**data, "city": "Thale"}).status_code == 201
    )
    assert (
        lead.post(
            "/api/admin/contact-persons", json={**data, "first_name": None, "city": None}
        ).status_code
        == 409
    )
    # bewusst trotzdem anlegen
    forced = lead.post("/api/admin/contact-persons", json={**data, "confirm_duplicate": True})
    assert forced.status_code == 201
    # auch archivierte zählen; eigene Person beim Bearbeiten nicht
    lead.post(f"/api/admin/contact-persons/{first['id']}/archive")
    assert (
        lead.post("/api/admin/contact-persons", json={**data, "city": "Quedlinburg"}).status_code
        == 409
    )
    org = {
        "kind": "organization",
        "organization": "Landkreis Musterkreis - Sozialamt",
        "role_ids": [str(roles["Kostenträger"].id)],
    }
    created = lead.post("/api/admin/contact-persons", json=org).json()
    assert (
        lead.post(
            "/api/admin/contact-persons",
            json={**org, "organization": "landkreis musterkreis – sozialamt"},
        ).status_code
        == 409
    )
    assert lead.put(f"/api/admin/contact-persons/{created['id']}", json=org).status_code == 200

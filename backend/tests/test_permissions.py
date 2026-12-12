"""Rollen & Rechte: konfigurierbare Rechte je Rolle (Entscheidung Nr. 26, AUTH-001, AUTH-009).

Seit 0.3.0 vergibt die Systemadministration die Rechte (Sys-Punkt, HL-404, Nr. 26 geändert)."""

import importlib.util
from pathlib import Path

import pytest

from app.models import Role
from app.permissions import BY_KEY, PERMISSIONS, default_grants, require_permission
from tests import factories as f

URL = "/api/admin/permissions"


@pytest.fixture
def setup(db, client, make_client):
    g = f.group(db, "Tischlerei")
    k = f.client(db, "0815")
    f.client_in_group(db, k, g)
    http = {}
    for name, role in {
        "org": Role.ORG_ADMIN,
        "anna": Role.STAFF,
        "carla": Role.LEAD,
        "sys": Role.SYSTEM_ADMIN,
    }.items():
        u = f.user(db, name, role)
        if name in ("anna", "carla"):
            f.user_in_group(db, u, g)
        http[name] = client if name == "sys" else make_client()
        f.login(http[name], name)
    return {"http": http, "k": k}


def grants(http) -> dict[str, list[str]]:
    return http.get(URL).json()["grants"]


def test_only_system_admin_manages_permissions(setup):
    http = setup["http"]
    body = http["sys"].get(URL).json()
    assert [r["key"] for r in body["roles"]] == [
        "staff",
        "lead",
        "org_admin",
    ]
    assert {p["key"] for p in body["permissions"]} == set(BY_KEY)
    assert "organization.manage" not in {p["key"] for p in body["permissions"]}  # Sys-Punkt
    for name in ("anna", "carla", "org"):
        assert http[name].get(URL).status_code == 403
        assert http[name].put(URL, json={"grants": {"staff": []}}).status_code == 403
        assert http[name].post(f"{URL}/reset").status_code == 403


def test_defaults_match_previous_decisions(setup):
    g = grants(setup["http"]["sys"])
    assert "contacts.edit" in g["staff"] and "contacts.archive" not in g["staff"]
    assert "record.consents.edit" in g["staff"]
    assert "record.documents.archive" in g["lead"]
    assert "clients.manage" not in g["lead"] and "clients.manage" in g["org_admin"]


def test_migrations_seed_same_defaults_as_code():
    """Die Grundmigration legt genau den Katalog im Code als Startwerte an."""
    versions = Path(__file__).parents[1] / "migrations" / "versions"
    path = next(versions.glob("*_0001_*.py"))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    seeded = {(r, k) for k, roles in module.DEFAULTS.items() for r in roles}
    # 0002 nimmt „Organisation und Logo“ heraus – seitdem Sys-Punkt (HL-404)
    assert seeded - {("org_admin", "organization.manage")} == default_grants()


def test_granting_and_revoking_changes_server_checks(setup):
    """Häkchen setzen/entfernen wirkt sofort serverseitig – nicht nur in der Oberfläche."""
    http, k = setup["http"], setup["k"]
    anna, org = http["anna"], http["sys"]
    role = http["carla"].post("/api/admin/contact-roles", json={"name": "Arzt/Ärztin"}).json()
    person = anna.post(
        "/api/admin/contact-persons",
        json={
            "kind": "person",
            "first_name": "Erika",
            "last_name": "Muster",
            "role_ids": [role["id"]],
        },
    )
    assert person.status_code == 201
    pid = person.json()["id"]
    archive = f"/api/admin/contact-persons/{pid}/archive"
    assert anna.post(archive).status_code == 403

    staff = grants(org)["staff"]
    assert org.put(URL, json={"grants": {"staff": [*staff, "contacts.archive"]}}).status_code == 200
    assert anna.post(archive).status_code == 200
    assert "contacts.archive" in anna.get("/api/auth/me").json()["permissions"]

    # Einwilligungen entziehen: Betreuungskraft wird serverseitig abgewiesen
    staff = [p for p in grants(org)["staff"] if p != "record.consents.edit"]
    assert org.put(URL, json={"grants": {"staff": staff}}).status_code == 200
    purpose = http["carla"].post("/api/admin/consent-purposes", json={"name": "Test"}).json()
    consent = {
        "purpose_id": purpose["id"],
        "decision": "granted",
        "declared_on": "2026-11-01",
        "given_by": "Klientin selbst",
    }
    assert anna.post(f"/api/clients/{k.id}/consents", json=consent).status_code == 403
    assert http["carla"].post(f"/api/clients/{k.id}/consents", json=consent).status_code == 201
    # Lesen der Akte bleibt – das regelt die Zuordnung, nicht die Rechtetabelle
    assert anna.get(f"/api/clients/{k.id}/consents").status_code == 200


def test_partial_update_keeps_other_roles(setup):
    org = setup["http"]["sys"]
    before = grants(org)
    org.put(URL, json={"grants": {"lead": [*before["lead"], "doc_categories.manage"]}})
    after = grants(org)
    assert after["staff"] == before["staff"] and after["org_admin"] == before["org_admin"]
    assert "doc_categories.manage" in after["lead"]


def test_invalid_changes_rejected(setup):
    org = setup["http"]["sys"]
    before = grants(org)
    # Rechte mit Zugriff auf alle Klienten bleiben der Organisationsadministration vorbehalten
    for role in ("staff", "lead"):
        r = org.put(URL, json={"grants": {role: [*before[role], "clients.manage"]}})
        assert r.status_code == 422
    assert org.put(URL, json={"grants": {"staff": ["gibt.es.nicht"]}}).status_code == 422
    assert org.put(URL, json={"grants": {"system_admin": []}}).status_code == 422
    assert grants(org) == before


def test_history_and_reset(setup):
    org = setup["http"]["sys"]
    before = grants(org)
    org.put(URL, json={"grants": {"staff": [*before["staff"], "contacts.archive"]}})
    org.put(URL, json={"grants": {"staff": before["staff"]}})  # unverändert: kein Eintrag
    org.put(URL, json={"grants": {"staff": before["staff"]}})
    history = org.get(f"{URL}/history").json()
    assert len(history) == 2
    assert history[0]["removed"] == ["staff:contacts.archive"]
    assert history[1]["added"] == ["staff:contacts.archive"]
    assert history[1]["actor_name"]

    org.put(URL, json={"grants": {"lead": []}})
    assert grants(org)["lead"] == []
    reset = org.post(f"{URL}/reset").json()
    assert reset["grants"] == before
    assert org.get(f"{URL}/history").json()[0]["reset"] is True


def test_assignable_roles_are_subset_and_defaults_assignable():
    for p in PERMISSIONS:
        assert p.defaults <= p.assignable, p.key


def test_unknown_permission_in_code_fails_fast():
    with pytest.raises(ValueError):
        require_permission("tippfehler")

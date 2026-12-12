"""Fachbereiche als zentrale Stammdaten (VAMIREO.sys) und Gruppen-Fachbereich als Auswahl."""

import pytest

from app.models import Role
from tests import factories as f


@pytest.fixture
def org(client, db):
    f.user(db, "org", Role.ORG_ADMIN)
    f.login(client, "org")
    return client


def test_create_list_rename_and_deactivate(org):
    created = org.post("/api/admin/departments", json={"name": "Wohnen"})
    assert created.status_code == 201
    dep = created.json()
    assert dep["is_active"] and dep["group_count"] == 0
    assert org.post("/api/admin/departments", json={"name": "Wohnen"}).status_code == 409

    renamed = org.patch(
        f"/api/admin/departments/{dep['id']}", json={"name": "Ambulant Betreutes Wohnen"}
    )
    assert renamed.json()["name"] == "Ambulant Betreutes Wohnen"
    off = org.post(f"/api/admin/departments/{dep['id']}/deactivate").json()
    assert off["is_active"] is False
    assert [d["name"] for d in org.get("/api/admin/departments").json()] == [
        "Ambulant Betreutes Wohnen"
    ]


def test_group_requires_active_department(org, db):
    werkstatt = f.department(db, "Werkstatt")
    old = f.department(db, "Alt", active=False)
    ok = org.post(
        "/api/admin/groups", json={"name": "Tischlerei", "department_id": str(werkstatt.id)}
    )
    assert ok.status_code == 201
    assert ok.json()["department"] == "Werkstatt"
    assert ok.json()["department_id"] == str(werkstatt.id)
    assert (
        org.post("/api/admin/groups", json={"name": "X", "department_id": str(old.id)}).status_code
        == 422
    )
    # Freitext wird nicht mehr angenommen
    assert (
        org.post("/api/admin/groups", json={"name": "Y", "department": "Werkstatt"}).status_code
        == 422
    )
    counted = {d["name"]: d["group_count"] for d in org.get("/api/admin/departments").json()}
    assert counted == {"Alt": 0, "Werkstatt": 1}


def test_change_group_department(org, db):
    werkstatt, wohnen = f.department(db, "Werkstatt"), f.department(db, "Wohnen")
    group = f.group(db, "Tischlerei")
    response = org.patch(f"/api/admin/groups/{group.id}", json={"department_id": str(wohnen.id)})
    assert response.status_code == 200 and response.json()["department"] == "Wohnen"
    f.group(db, "Garten")
    assert org.patch(f"/api/admin/groups/{group.id}", json={"name": "Garten"}).status_code == 409
    assert werkstatt.name == "Werkstatt"


def test_departments_only_for_org_admin(client, db):
    f.user(db, "sys", Role.SYSTEM_ADMIN, Role.LEAD)
    f.login(client, "sys")
    assert client.get("/api/admin/departments").status_code == 403
    assert client.post("/api/admin/departments", json={"name": "X"}).status_code == 403


def test_my_groups_show_department_name(client, db):
    staff = f.user(db, "anna", Role.STAFF)
    group = f.group(db, "Tischlerei")
    f.user_in_group(db, staff, group)
    f.login(client, "anna")
    assert client.get("/api/me/groups").json()[0]["department"] == "Werkstatt"

"""Objektbezogene Zugriffsrechte (AUTH-002, AUTH-003, AUTH-010; AT-01, AT-02, AT-12, AT-20)."""

import uuid

from app.models import Role
from tests import factories as f


def _ids(response) -> set[str]:
    assert response.status_code == 200, response.text
    return {c["id"] for c in response.json()}


def test_at01_group_rights(client, db):
    """A ist nur in G1. K1 in G1 sichtbar; K2 (nur G2) weder in Liste, Suche noch Detail."""
    a = f.user(db, "a", Role.STAFF)
    g1, g2 = f.group(db, "G1"), f.group(db, "G2")
    k1, k2 = f.client(db, last_name="Eins"), f.client(db, last_name="Zwei")
    f.user_in_group(db, a, g1)
    f.client_in_group(db, k1, g1)
    f.client_in_group(db, k2, g2)

    f.login(client, "a")
    assert _ids(client.get("/api/clients")) == {str(k1.id)}
    assert _ids(client.get("/api/clients", params={"q": "Zwei"})) == set()
    assert client.get(f"/api/clients/{k1.id}").status_code == 200
    assert client.get(f"/api/clients/{k2.id}").status_code == 404


def test_at02_direct_assignment_without_group(client, db):
    a = f.user(db, "a", Role.STAFF)
    g = f.group(db)
    k3, other = f.client(db), f.client(db)
    f.client_in_group(db, k3, g)
    f.client_in_group(db, other, g)
    f.assign(db, a, k3)

    f.login(client, "a")
    assert _ids(client.get("/api/clients")) == {str(k3.id)}
    assert client.get(f"/api/clients/{other.id}").status_code == 404


def test_at12_client_in_two_groups(client, db, make_client):
    g1, g2, g3 = f.group(db), f.group(db), f.group(db)
    k = f.client(db)
    f.client_in_group(db, k, g1)
    f.client_in_group(db, k, g2)
    for name, g in (("u1", g1), ("u2", g2), ("u3", g3)):
        f.user_in_group(db, f.user(db, name, Role.STAFF), g)

    for name, expected in (("u1", 200), ("u2", 200), ("u3", 404)):
        http = make_client()
        f.login(http, name)
        assert http.get(f"/api/clients/{k.id}").status_code == expected, name


def test_expired_and_future_memberships_grant_nothing(client, db):
    """AUTH-003: frühere (und noch nicht begonnene) Zuordnungen geben keine Rechte."""
    a = f.user(db, "a", Role.STAFF)
    g_old, g_future = f.group(db), f.group(db)
    k_old, k_future, k_direct_old = f.client(db), f.client(db), f.client(db)
    f.user_in_group(db, a, g_old, expired=True)
    f.client_in_group(db, k_old, g_old)
    f.user_in_group(db, a, g_future, future=True)
    f.client_in_group(db, k_future, g_future)
    f.assign(db, a, k_direct_old, expired=True)

    f.login(client, "a")
    assert _ids(client.get("/api/clients")) == set()


def test_expired_client_membership_grants_nothing(client, db):
    a = f.user(db, "a", Role.STAFF)
    g = f.group(db)
    k = f.client(db)
    f.user_in_group(db, a, g)
    f.client_in_group(db, k, g, expired=True)
    f.login(client, "a")
    assert _ids(client.get("/api/clients")) == set()


def test_inactive_group_grants_nothing(client, db):
    a = f.user(db, "a", Role.STAFF)
    g = f.group(db, active=False)
    k = f.client(db)
    f.user_in_group(db, a, g)
    f.client_in_group(db, k, g)
    f.login(client, "a")
    assert _ids(client.get("/api/clients")) == set()


def test_inactive_client_not_listed(client, db):
    a = f.user(db, "a", Role.STAFF)
    k = f.client(db, active=False)
    f.assign(db, a, k)
    f.login(client, "a")
    assert _ids(client.get("/api/clients")) == set()


def test_system_admin_has_no_implicit_client_access(client, db):
    """§4.1: Systemadministrator hat keinen pauschalen Zugriff auf Betreuungsinhalte."""
    f.user(db, "root", Role.SYSTEM_ADMIN, Role.ORG_ADMIN)
    k = f.client(db)
    f.login(client, "root")
    assert _ids(client.get("/api/clients")) == set()
    assert client.get(f"/api/clients/{k.id}").status_code == 404


def test_unknown_and_malformed_ids(client, db):
    """AT-20: fremde/erfundene IDs ergeben keinen Unterschied zu nicht berechtigten IDs."""
    f.user(db, "a", Role.STAFF)
    f.login(client, "a")
    assert client.get(f"/api/clients/{uuid.uuid4()}").status_code == 404
    assert client.get("/api/clients/1%20OR%201=1").status_code == 422


def test_unauthenticated_list_is_rejected(client, db):
    f.client(db)
    assert client.get("/api/clients").status_code == 401


def test_search_wildcards_are_literal(client, db):
    a = f.user(db, "a", Role.STAFF)
    k = f.client(db, last_name="Meyer")
    f.assign(db, a, k)
    f.login(client, "a")
    assert _ids(client.get("/api/clients", params={"q": "%"})) == set()
    assert _ids(client.get("/api/clients", params={"q": "mey"})) == {str(k.id)}

"""„Meine Klienten“: Übersicht, Favoriten, Fälligkeiten, Geburtstage (AUTH-002, AUTH-010)."""

from datetime import date, timedelta

import pytest

from app.api.clients import birthday_window
from app.documentation.service import berlin_today
from app.models import ClientDocType, ClientDocument, Role
from tests import factories as f

TODAY = berlin_today()
URL = "/api/clients/overview"


@pytest.fixture
def world(db, client, make_client):
    tischlerei, garten = f.group(db, "Tischlerei"), f.group(db, "Garten")
    anna, bernd = f.user(db, "anna", Role.STAFF), f.user(db, "bernd", Role.STAFF)
    f.user_in_group(db, anna, tischlerei)
    f.user_in_group(db, bernd, garten)
    meyer = f.client(db, "0815", last_name="Meyer")
    schulz = f.client(db, "00816", last_name="Schulz")
    fremd = f.client(db, "0899", last_name="Fremd")
    f.client_in_group(db, meyer, tischlerei)
    f.client_in_group(db, schulz, tischlerei)
    f.client_in_group(db, fremd, garten)
    f.login(client, "anna")
    other = make_client()
    f.login(other, "bernd")
    return {
        "anna": anna,
        "http": client,
        "bernd": other,
        "meyer": meyer,
        "schulz": schulz,
        "fremd": fremd,
        "tischlerei": tischlerei,
    }


def cards(http) -> dict[str, dict]:
    return {c["last_name"]: c for c in http.get(URL).json()["clients"]}


def test_overview_lists_only_accessible_clients(world, client):
    data = world["http"].get(URL).json()
    assert [c["last_name"] for c in data["clients"]] == ["Meyer", "Schulz"]
    assert data["clients"][1]["customer_number"] == "00816"  # führende Nullen bleiben
    assert [g["name"] for g in data["groups"]] == ["Tischlerei"]
    assert data["clients"][0]["groups"][0]["id"] == str(world["tischlerei"].id)
    assert [c["last_name"] for c in world["bernd"].get(URL).json()["clients"]] == ["Fremd"]


def test_overview_requires_login(make_client):
    assert make_client().get(URL).status_code == 401


def test_favorites_are_personal_and_need_access(world):
    http, bernd, meyer, fremd = world["http"], world["bernd"], world["meyer"], world["fremd"]
    assert http.put(f"/api/clients/{meyer.id}/favorite").status_code == 204
    assert http.put(f"/api/clients/{meyer.id}/favorite").status_code == 204  # doppelt schadet nicht
    assert cards(http)["Meyer"]["favorite"] is True
    assert cards(http)["Schulz"]["favorite"] is False
    # fremder Klient: kein Favorit möglich, Existenz nicht erkennbar
    assert http.put(f"/api/clients/{fremd.id}/favorite").status_code == 404
    # Favoriten sind je Benutzer getrennt
    assert bernd.put(f"/api/clients/{fremd.id}/favorite").status_code == 204
    assert cards(bernd)["Fremd"]["favorite"] is True
    assert http.delete(f"/api/clients/{meyer.id}/favorite").status_code == 204
    assert cards(http)["Meyer"]["favorite"] is False
    assert cards(bernd)["Fremd"]["favorite"] is True


def test_favorite_disappears_when_access_ends(world, db):
    from app.models import UserGroupMembership, utcnow

    http, meyer = world["http"], world["meyer"]
    http.put(f"/api/clients/{meyer.id}/favorite")
    db.query(UserGroupMembership).filter_by(user_id=world["anna"].id).update(
        {"valid_until": utcnow() - timedelta(minutes=1)}
    )
    db.commit()
    assert http.get(URL).json() == {"clients": [], "groups": []}  # Favorit gewährt keinen Zugriff


def test_last_documentation_and_own_drafts(world):
    http, bernd, meyer = world["http"], world["bernd"], world["meyer"]
    yesterday = (TODAY - timedelta(days=1)).isoformat()

    def quick(client_http, client_id, day):
        r = client_http.post(
            "/api/documentations",
            json={
                "doc_type": "quick",
                "service_date": day,
                "content": "Notiz",
                "participants": [{"client_id": str(client_id)}],
            },
        )
        assert r.status_code == 201, r.text
        return r.json()

    quick(http, meyer.id, yesterday)
    quick(http, meyer.id, TODAY.isoformat())
    card = cards(http)["Meyer"]
    assert card["open_drafts"] == 2
    assert card["last_documentation"] is None  # Entwürfe zählen nicht als Dokumentation
    assert cards(http)["Schulz"]["open_drafts"] == 0
    # fremde Entwürfe zählen nicht mit
    quick(bernd, world["fremd"].id, yesterday)
    assert cards(http)["Meyer"]["open_drafts"] == 2


def test_due_documents_counted_per_client(world, db):
    meyer, schulz, anna = world["meyer"], world["schulz"], world["anna"]
    doc_type = ClientDocType(name="Bescheid")
    db.add(doc_type)
    db.flush()

    def document(c, status="active", **dates):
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
                status=status,
                **dates,
            )
        )

    document(meyer, review_on=TODAY + timedelta(days=14))  # gerade noch fällig
    document(meyer, valid_until=TODAY - timedelta(days=1))  # abgelaufen
    document(meyer, review_on=TODAY + timedelta(days=15))  # noch nicht
    document(meyer, status="archived", valid_until=TODAY - timedelta(days=30))  # archiviert
    document(schulz, valid_until=TODAY)  # heute noch gültig
    db.commit()
    result = cards(world["http"])
    assert result["Meyer"]["due_documents"] == 2
    assert result["Schulz"]["due_documents"] == 0


def test_birthday_in_overview(world, db):
    meyer, schulz = world["meyer"], world["schulz"]
    in_three = TODAY + timedelta(days=3)
    meyer.birth_date = in_three.replace(year=in_three.year - 40)
    far = TODAY + timedelta(days=60)
    schulz.birth_date = far.replace(year=far.year - 30)
    db.commit()
    result = cards(world["http"])
    assert result["Meyer"]["birthday"] == {"date": in_three.isoformat(), "days": 3, "age": 40}
    assert result["Schulz"]["birthday"] is None


@pytest.mark.parametrize(
    ("birth", "today", "expected"),
    [
        (date(1985, 3, 14), date(2026, 3, 14), (0, 41)),  # heute
        (date(1985, 3, 28), date(2026, 3, 14), (14, 41)),  # in 14 Tagen: noch dabei
        (date(1985, 3, 29), date(2026, 3, 14), None),  # in 15 Tagen: nicht mehr
        (date(1985, 3, 7), date(2026, 3, 14), (-7, 41)),  # vor 7 Tagen: noch dabei
        (date(1985, 3, 6), date(2026, 3, 14), None),  # vor 8 Tagen: nicht mehr
        (date(1990, 12, 30), date(2027, 1, 3), (-4, 36)),  # über den Jahreswechsel zurück
        (date(1990, 1, 5), date(2026, 12, 28), (8, 37)),  # über den Jahreswechsel voraus
        (date(2000, 2, 29), date(2027, 2, 25), (3, 27)),  # 29.2. ohne Schaltjahr → 28.2.
        (date(2000, 2, 29), date(2028, 2, 25), (4, 28)),  # im Schaltjahr am 29.2.
        (None, date(2026, 3, 14), None),
    ],
)
def test_birthday_window(birth, today, expected):
    result = birthday_window(birth, today)
    assert (None if result is None else (result.days, result.age)) == expected

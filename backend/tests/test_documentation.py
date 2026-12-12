"""Dokumentationskern (DOK-001 … DOK-010; AT-09, AT-10, AT-15, AT-16, AT-20)."""

import logging
from datetime import timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.documentation.service import berlin_today
from app.models import AuditEvent, Documentation, Role
from tests import factories as f
from tests.conftest import IS_POSTGRES

TODAY = berlin_today()


@pytest.fixture
def world(db, client, make_client):
    """Anna & Carla (Leitung) in Tischlerei mit K1..K5; Bernd in Garten mit K9."""
    tischlerei, garten = f.group(db, "Tischlerei"), f.group(db, "Garten")
    anna = f.user(db, "anna", Role.STAFF)
    carla = f.user(db, "carla", Role.LEAD)
    bernd = f.user(db, "bernd", Role.STAFF)
    f.user_in_group(db, anna, tischlerei)
    f.user_in_group(db, carla, tischlerei)
    f.user_in_group(db, bernd, garten)
    ks = [f.client(db, f"08{i:02d}", last_name=f"Klient{i}") for i in range(1, 6)]
    for k in ks:
        f.client_in_group(db, k, tischlerei)
    k9 = f.client(db, "0899", last_name="Fremd")
    f.client_in_group(db, k9, garten)
    cat = f.category(db, "Verlaufsbericht")

    http = {}
    for name in ("anna", "carla", "bernd"):
        http[name] = client if name == "anna" else make_client()
        f.login(http[name], name)
    return SimpleNamespace(
        db=db,
        anna=anna,
        carla=carla,
        bernd=bernd,
        ks=ks,
        k9=k9,
        cat=cat,
        tischlerei=tischlerei,
        garten=garten,
        http=http,
        make_client=make_client,
    )


def body(w, *, doc_type="care", clients=None, content="Ruhiger Arbeitstag.", **extra):
    data = {
        "doc_type": doc_type,
        "service_date": TODAY.isoformat(),
        "category_id": str(w.cat.id),
        "content": content,
        "participants": [{"client_id": str(c.id)} for c in (clients or [w.ks[0]])],
    }
    data.update(extra)
    return data


def create(http, data):
    response = http.post("/api/documentations", json=data)
    assert response.status_code == 201, response.text
    return response.json()


def finalize(http, doc):
    return http.post(
        f"/api/documentations/{doc['id']}/finalize", json={"lock_version": doc["lock_version"]}
    )


# --------------------------------------------------------------------------- Grundablauf


def test_at09_quick_doc_converted_and_finalized(world):
    anna = world.http["anna"]
    quick = create(
        anna,
        {
            "doc_type": "quick",
            "service_date": TODAY.isoformat(),
            "content": "Kurz notiert: Werkzeugeinweisung gut verstanden.",
            "participants": [{"client_id": str(world.ks[0].id)}],
        },
    )
    assert quick["status"] == "draft" and quick["category_id"] is None
    assert finalize(anna, quick).status_code == 422  # erst umwandeln

    converted = anna.put(
        f"/api/documentations/{quick['id']}",
        json={
            **body(world, content=quick["content"] + " Nachmittags Pause eingehalten."),
            "lock_version": quick["lock_version"],
        },
    )
    assert converted.status_code == 200, converted.text
    final = finalize(anna, converted.json())
    assert final.status_code == 200, final.text
    doc = final.json()
    assert doc["status"] == "final" and doc["doc_type"] == "care"
    assert doc["content"].startswith("Kurz notiert: Werkzeugeinweisung")
    assert [v["version_no"] for v in doc["versions"]] == [1]
    assert len(doc["versions"][0]["content_hash"]) == 64


def test_finalize_requires_mandatory_fields(world):
    anna = world.http["anna"]
    doc = create(anna, body(world, category_id=None, content="  "))
    response = finalize(anna, doc)
    assert response.status_code == 422
    # Betreuungsdoku: nur Kategorie Pflicht (Entscheidung Nr. 19)
    assert response.json()["detail"] == "Zum Abschließen fehlen: Kategorie."
    # Gruppendokumentation behält ihren Pflichttext (Entscheidung Nr. 20)
    group = create(anna, body(world, doc_type="group", clients=world.ks[:2], content="  "))
    assert "Dokumentationstext" in finalize(anna, group).json()["detail"]


def test_group_doc_needs_two_clients_and_appears_for_each(world):
    """DOK-004"""
    anna = world.http["anna"]
    single = create(anna, body(world, doc_type="group"))
    assert finalize(anna, single).status_code == 422

    doc = create(
        anna, body(world, doc_type="group", clients=world.ks[:2], group_id=str(world.tischlerei.id))
    )
    assert finalize(anna, doc).status_code == 200
    for k in world.ks[:2]:
        params = {"client_id": str(k.id), "status": "finalized"}
        ids = [d["id"] for d in anna.get("/api/documentations", params=params).json()]
        assert ids == [doc["id"]]
    assert anna.get("/api/documentations", params={"client_id": str(world.ks[2].id)}).json() == []


def test_at10_measure_with_five_participants(world):
    """AT-10: „Belehrung Tischlerei“ – Teilnahme und Quittierung je Teilnehmer getrennt."""
    anna = world.http["anna"]
    participants = [{"client_id": str(k.id), "attendance": "present"} for k in world.ks]
    participants[4]["attendance"] = "excused"
    doc = create(
        anna,
        {
            **body(world, doc_type="measure", content="Sicherheitsunterweisung Kreissäge."),
            "title": "Belehrung Tischlerei",
            "group_id": str(world.tischlerei.id),
            "responsible": "Anna Beispiel",
            "materials": "Merkblatt Kreissäge, Stand 2026",
            "participants": participants,
        },
    )
    final = finalize(anna, doc).json()
    assert final["title"] == "Belehrung Tischlerei"
    assert len(final["participants"]) == 5
    acks = [p["ack_status"] for p in final["participants"]]
    assert acks == ["pending"] * 4 + ["not_required"]
    assert final["participants"][4]["attendance"] == "excused"
    assert final["ack"] == "pending"


def test_measure_requires_title(world):
    anna = world.http["anna"]
    doc = create(anna, body(world, doc_type="measure"))
    response = finalize(anna, doc)
    assert response.status_code == 422 and "Titel" in response.json()["detail"]


# --------------------------------------------------------------------------- Berechtigungen


def test_cannot_document_for_inaccessible_or_archived_client(world, db):
    anna = world.http["anna"]
    for k in (world.k9,):
        response = anna.post("/api/documentations", json=body(world, clients=[k]))
        assert response.status_code == 422
    world.ks[1].is_active = False
    db.commit()
    assert (
        anna.post("/api/documentations", json=body(world, clients=[world.ks[1]])).status_code == 422
    )


def test_drafts_are_private_to_author(world):
    doc = create(world.http["anna"], body(world))
    carla = world.http["carla"]
    assert carla.get(f"/api/documentations/{doc['id']}").status_code == 404
    assert carla.get("/api/documentations").json() == []


def test_other_group_sees_nothing(world):
    """AT-01/AT-20 für Dokumentationen."""
    anna, bernd = world.http["anna"], world.http["bernd"]
    doc = create(anna, body(world))
    finalize(anna, doc)
    assert bernd.get(f"/api/documentations/{doc['id']}").status_code == 404
    assert bernd.get(f"/api/documentations/{doc['id']}/versions/1").status_code == 404
    assert (
        bernd.post(f"/api/documentations/{doc['id']}/addenda", json={"text": "x"}).status_code
        == 404
    )
    assert bernd.get("/api/documentations", params={"q": "Ruhiger"}).json() == []
    # gleicher Status für erfundene IDs
    assert bernd.get("/api/documentations/00000000-0000-0000-0000-000000000000").status_code == 404


def test_partially_visible_group_doc_hides_foreign_participants(world, db):
    """Anna sieht K1, nicht K9: Doku erscheint, K9 wird nicht genannt – auch nicht in Versionen."""
    both = f.user(db, "springer", Role.STAFF)
    f.assign(db, both, world.ks[0])
    f.assign(db, both, world.k9)
    springer = world.make_client()
    f.login(springer, "springer")
    doc = create(springer, body(world, doc_type="group", clients=[world.ks[0], world.k9]))
    finalize(springer, doc)

    seen = world.http["anna"].get(f"/api/documentations/{doc['id']}").json()
    assert [p["customer_number"] for p in seen["participants"]] == ["0801"]
    assert seen["hidden_participants"] == 1
    version = world.http["anna"].get(f"/api/documentations/{doc['id']}/versions/1").json()
    assert [p["customer_number"] for p in version["snapshot"]["participants"]] == ["0801"]
    assert version["hidden_participants"] == 1
    assert "Fremd" not in str(version) and "Fremd" not in str(seen)
    # Korrektur nur mit Zugriff auf ALLE Teilnehmer
    assert seen["permissions"]["can_correct"] is False


def test_only_author_edits_draft(world, db):
    doc = create(world.http["anna"], body(world))
    other = f.user(db, "anna2", Role.STAFF)
    f.user_in_group(db, other, world.tischlerei)
    http = world.make_client()
    f.login(http, "anna2")
    # fremder Entwurf ist gar nicht sichtbar
    assert (
        http.put(
            f"/api/documentations/{doc['id']}", json={**body(world), "lock_version": 1}
        ).status_code
        == 404
    )
    assert http.delete(f"/api/documentations/{doc['id']}").status_code == 404


def test_unauthenticated_and_csrf(world, make_client):
    assert make_client().get("/api/documentations").status_code == 401
    anna = world.http["anna"]
    token = anna.headers.pop("X-CSRF-Token")
    assert anna.post("/api/documentations", json=body(world)).status_code == 403
    anna.headers["X-CSRF-Token"] = token


# ---------------------------------------------------------------- Unveränderbarkeit, Korrektur


def test_finalized_doc_cannot_be_overwritten_or_deleted(world):
    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world))).json()
    assert (
        anna.put(
            f"/api/documentations/{doc['id']}",
            json={**body(world), "lock_version": doc["lock_version"]},
        ).status_code
        == 409
    )
    assert anna.delete(f"/api/documentations/{doc['id']}").status_code == 409


def test_correction_creates_new_version_and_keeps_old(world):
    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world, content="Erste Fassung."))).json()
    url = f"/api/documentations/{doc['id']}/corrections"
    base = {k: v for k, v in body(world, content="Zweite Fassung.").items() if k != "doc_type"}

    assert (
        anna.post(url, json={**base, "lock_version": doc["lock_version"]}).status_code == 422
    )  # ohne Grund
    unchanged = {
        **base,
        "content": "Erste Fassung.",
        "lock_version": doc["lock_version"],
        "reason": "Tippfehler",
    }
    assert anna.post(url, json=unchanged).status_code == 422

    corrected = anna.post(
        url, json={**base, "lock_version": doc["lock_version"], "reason": "Inhalt präzisiert"}
    )
    assert corrected.status_code == 200, corrected.text
    new = corrected.json()
    assert new["status"] == "corrected" and new["content"] == "Zweite Fassung."
    assert [(v["version_no"], v["kind"], v["reason"]) for v in new["versions"]] == [
        (1, "final", None),
        (2, "correction", "Inhalt präzisiert"),
    ]
    old = anna.get(f"/api/documentations/{doc['id']}/versions/1").json()
    assert old["snapshot"]["content"] == "Erste Fassung."
    assert new["versions"][0]["content_hash"] != new["versions"][1]["content_hash"]


def test_correction_rights(world, db):
    anna, carla = world.http["anna"], world.http["carla"]
    doc = finalize(anna, create(anna, body(world))).json()
    base = {k: v for k, v in body(world, content="Von Leitung ergänzt.").items() if k != "doc_type"}

    colleague = f.user(db, "kollege", Role.STAFF)
    f.user_in_group(db, colleague, world.tischlerei)
    http = world.make_client()
    f.login(http, "kollege")
    assert (
        http.get(f"/api/documentations/{doc['id']}").json()["permissions"]["can_correct"] is False
    )
    assert (
        http.post(
            f"/api/documentations/{doc['id']}/corrections",
            json={**base, "lock_version": doc["lock_version"], "reason": "Ergänzung"},
        ).status_code
        == 403
    )
    # Leitung mit Zugriff auf alle Teilnehmer darf korrigieren
    response = carla.post(
        f"/api/documentations/{doc['id']}/corrections",
        json={**base, "lock_version": doc["lock_version"], "reason": "Ergänzung"},
    )
    assert response.status_code == 200


def test_at15_parallel_edit_conflict(world, make_client):
    anna = world.http["anna"]
    doc = create(anna, body(world))
    second_tab = make_client()
    f.login(second_tab, "anna")
    first = anna.put(
        f"/api/documentations/{doc['id']}", json={**body(world, content="Tab 1"), "lock_version": 1}
    )
    assert first.status_code == 200
    second = second_tab.put(
        f"/api/documentations/{doc['id']}", json={**body(world, content="Tab 2"), "lock_version": 1}
    )
    assert second.status_code == 409
    assert "zwischenzeitlich" in second.json()["detail"]
    stale_finalize = second_tab.post(
        f"/api/documentations/{doc['id']}/finalize", json={"lock_version": 1}
    )
    assert stale_finalize.status_code == 409
    assert anna.get(f"/api/documentations/{doc['id']}").json()["content"] == "Tab 1"


def test_addendum(world):
    anna, carla, bernd = world.http["anna"], world.http["carla"], world.http["bernd"]
    draft = create(anna, body(world))
    assert (
        anna.post(f"/api/documentations/{draft['id']}/addenda", json={"text": "x"}).status_code
        == 409
    )
    doc = finalize(anna, draft).json()
    response = carla.post(
        f"/api/documentations/{doc['id']}/addenda", json={"text": "Rückruf Eltern erfolgt."}
    )
    assert response.status_code == 201
    detail = response.json()
    assert detail["addenda"][0]["text"] == "Rückruf Eltern erfolgt."
    assert detail["addenda"][0]["author_name"] == "Test Person"
    assert detail["content"] == doc["content"]  # Inhalt unverändert
    assert (
        bernd.post(f"/api/documentations/{doc['id']}/addenda", json={"text": "x"}).status_code
        == 404
    )


# --------------------------------------------------------------------------- Datum, Gruppen, Suche


def test_backdating_is_visible_and_audited(world, db):
    """DOK-008"""
    anna = world.http["anna"]
    past = (TODAY - timedelta(days=5)).isoformat()
    doc = create(anna, body(world, service_date=past))
    assert doc["backdated_days"] == 5
    event = db.execute(select(AuditEvent).where(AuditEvent.action == "doc.created")).scalar_one()
    assert event.details["backdated_days"] == 5
    future = (TODAY + timedelta(days=1)).isoformat()
    assert (
        anna.post("/api/documentations", json=body(world, service_date=future)).status_code == 422
    )


def test_time_range_validation(world):
    anna = world.http["anna"]
    bad = body(world, start_time="14:00", end_time="13:00")
    assert anna.post("/api/documentations", json=bad).status_code == 422
    good = create(anna, body(world, start_time="13:00", end_time="14:30"))
    assert good["end_time"] == "14:30:00"


def test_group_must_be_own_and_active(world, db):
    anna = world.http["anna"]
    assert (
        anna.post(
            "/api/documentations", json=body(world, group_id=str(world.garten.id))
        ).status_code
        == 422
    )
    world.tischlerei.is_active = False
    db.commit()
    assert (
        anna.post(
            "/api/documentations", json=body(world, group_id=str(world.tischlerei.id))
        ).status_code
        == 422
    )


def test_inactive_category_not_selectable(world, db):
    old = f.category(db, "Alt", active=False)
    response = world.http["anna"].post(
        "/api/documentations", json=body(world, category_id=str(old.id))
    )
    assert response.status_code == 422


def test_search_and_filters(world):
    anna, bernd = world.http["anna"], world.http["bernd"]
    a = finalize(anna, create(anna, body(world, content="Ausflug zum Hexentanzplatz."))).json()
    create(anna, body(world, content="Entwurf zum Ausflug."))
    # Bernd schreibt dasselbe Wort über seinen eigenen Klienten
    b = create(bernd, body(world, clients=[world.k9], content="Ausflug in den Garten."))
    finalize(bernd, b)

    hits = anna.get("/api/documentations", params={"q": "ausflug"}).json()
    assert len(hits) == 2 and all(h["participants"][0]["customer_number"] == "0801" for h in hits)
    assert [
        d["id"]
        for d in anna.get(
            "/api/documentations", params={"q": "ausflug", "status": "finalized"}
        ).json()
    ] == [a["id"]]
    drafts = anna.get("/api/documentations", params={"status": "draft", "author": "me"}).json()
    assert len(drafts) == 1 and drafts[0]["is_own"]
    assert anna.get("/api/documentations", params={"q": "%"}).json() == []
    assert anna.get("/api/documentations", params={"doc_type": "measure"}).json() == []
    yesterday = (TODAY - timedelta(days=1)).isoformat()
    assert anna.get("/api/documentations", params={"date_to": yesterday}).json() == []


def test_discard_draft_removes_it(world, db):
    anna = world.http["anna"]
    doc = create(anna, body(world))
    assert anna.delete(f"/api/documentations/{doc['id']}").status_code == 204
    assert anna.get(f"/api/documentations/{doc['id']}").status_code == 404
    assert db.execute(select(Documentation)).first() is None
    assert db.execute(
        select(AuditEvent).where(AuditEvent.action == "doc.draft_discarded")
    ).scalar_one()


def test_at16_content_not_in_logs_but_audited(world, db, caplog):
    secret = "Erfundener Testinhalt XY-4711"
    with caplog.at_level(logging.DEBUG):
        anna = world.http["anna"]
        doc = finalize(anna, create(anna, body(world, content=secret))).json()
        anna.get("/api/documentations", params={"q": "XY-4711"})
    server_log = "\n".join(r.getMessage() for r in caplog.records if not r.name.startswith("httpx"))
    assert "XY-4711" not in server_log
    events = db.execute(select(AuditEvent).where(AuditEvent.entity_id == doc["id"])).scalars().all()
    assert {e.action for e in events} >= {"doc.created", "doc.finalized"}
    assert all("XY-4711" not in str(e.details) for e in events)


def test_my_groups_and_group_client_filter(world):
    anna = world.http["anna"]
    assert [g["name"] for g in anna.get("/api/me/groups").json()] == ["Tischlerei"]
    clients = anna.get("/api/clients", params={"group_id": str(world.tischlerei.id)}).json()
    assert len(clients) == 5
    assert anna.get("/api/clients", params={"group_id": str(world.garten.id)}).json() == []


def test_categories_admin(world, db, make_client):
    anna = world.http["anna"]
    assert anna.post("/api/admin/doc-categories", json={"name": "X"}).status_code == 403
    f.user(db, "org", Role.ORG_ADMIN)
    org = make_client()
    f.login(org, "org")
    created = org.post("/api/admin/doc-categories", json={"name": "Gespräch"}).json()
    assert org.post("/api/admin/doc-categories", json={"name": "Gespräch"}).status_code == 409
    assert "Gespräch" in [c["name"] for c in anna.get("/api/doc-categories").json()]
    org.post(f"/api/admin/doc-categories/{created['id']}/deactivate")
    assert "Gespräch" not in [c["name"] for c in anna.get("/api/doc-categories").json()]


@pytest.mark.skipif(not IS_POSTGRES, reason="Trigger existiert nur in PostgreSQL")
def test_versions_and_addenda_are_append_only(world, db):
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world))).json()
    anna.post(f"/api/documentations/{doc['id']}/addenda", json={"text": "Nachtrag"})
    for statement in (
        "UPDATE documentation_versions SET reason = 'x'",
        "DELETE FROM documentation_versions",
        "UPDATE documentation_addenda SET text = 'x'",
    ):
        with pytest.raises(DBAPIError):
            db.execute(text(statement))
        db.rollback()


# ------------------------------------------------------------ Offline erfasste Notizen


def test_offline_note_is_created_only_once(world, db):
    """ADR 0007: Dieselbe Gerätekennung legt auch bei wiederholter Übertragung nur eine
    Dokumentation an; fremde Benutzer teilen sich keine Kennungen."""
    import uuid as _uuid

    from sqlalchemy import func, select

    from app.models import AuditEvent, Documentation

    anna, carla = world.http["anna"], world.http["carla"]
    ref = str(_uuid.uuid4())
    payload = {
        "doc_type": "quick",
        "service_date": TODAY.isoformat(),
        "content": "Unterwegs notiert, ohne Empfang.",
        "participants": [{"client_id": str(world.ks[0].id)}],
        "client_ref": ref,
    }
    first = anna.post("/api/documentations", json=payload)
    again = anna.post("/api/documentations", json={**payload, "content": "zweiter Versuch"})
    assert first.status_code == 201 and again.status_code == 201
    assert again.json()["id"] == first.json()["id"]
    assert again.json()["content"] == "Unterwegs notiert, ohne Empfang."  # nicht überschrieben
    count = db.execute(
        select(func.count()).select_from(Documentation).where(Documentation.client_ref.is_not(None))
    ).scalar_one()
    assert count == 1
    # dieselbe Kennung eines anderen Benutzers ist eine eigene Notiz
    other = carla.post("/api/documentations", json=payload)
    assert other.status_code == 201 and other.json()["id"] != first.json()["id"]
    # ohne Kennung bleibt alles wie bisher: zwei Aufrufe, zwei Entwürfe
    plain = {k: v for k, v in payload.items() if k != "client_ref"}
    a, b = (
        anna.post("/api/documentations", json=plain),
        anna.post("/api/documentations", json=plain),
    )
    assert a.json()["id"] != b.json()["id"]
    # Prüfprotokoll kennzeichnet offline erfasste Notizen, ohne Inhalt
    events = [
        e.details
        for e in db.execute(select(AuditEvent).where(AuditEvent.action == "doc.created")).scalars()
    ]
    assert sum(1 for d in events if d.get("offline")) == 2
    assert all("notiert" not in str(d) for d in events)


def test_offline_note_respects_client_access(world):
    import uuid as _uuid

    r = world.http["anna"].post(
        "/api/documentations",
        json={
            "doc_type": "quick",
            "service_date": TODAY.isoformat(),
            "content": "x",
            "participants": [{"client_id": str(world.k9.id)}],  # fremder Klient
            "client_ref": str(_uuid.uuid4()),
        },
    )
    assert r.status_code in (403, 404, 422)

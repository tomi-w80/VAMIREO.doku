"""Verlaufsbericht je Klient als PDF (DAT-004, DAT-005)."""

from datetime import timedelta

import pytest
from reportlab import rl_config
from sqlalchemy import select

from app.documentation.service import berlin_today
from app.models import AuditEvent, Role
from tests import factories as f
from tests.test_documentation import body, create, finalize, world  # noqa: F401

TODAY = berlin_today()


@pytest.fixture(autouse=True)
def uncompressed(monkeypatch):
    monkeypatch.setattr(rl_config, "pageCompression", 0)


def report(http, client_id, **params):
    return http.get(f"/api/clients/{client_id}/report.pdf", params=params)


def test_client_history_contains_only_this_clients_finalized_docs(world, db):  # noqa: F811
    anna = world.http["anna"]
    k1, k2 = world.ks[0], world.ks[1]
    finalize(
        anna,
        create(
            anna,
            body(
                world,
                content="Eintrag-Eins-K1",
                action_taken="Bus geuebt",
                follow_up="Nachsorge planen",
            ),
        ),
    )
    finalize(
        anna,
        create(
            anna, body(world, doc_type="group", clients=[k1, k2], content="Gemeinsamer Ausflug")
        ),
    )
    finalize(anna, create(anna, body(world, clients=[k2], content="Nur-K2-Inhalt")))
    create(anna, body(world, content="Entwurf-geheim"))  # Entwurf → nicht im Bericht

    response = report(anna, k1.id)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith(
        'attachment; filename="verlaufsbericht_0801_'
    )
    pdf = response.content
    for text in (
        b"Verlaufsbericht",
        b"0801",
        b"Eintrag-Eins-K1",
        b"Bus geuebt",
        b"Handlungsbedarf",
        b"Gemeinsamer Ausflug",
        b"Gemeinsam mit 1 weiteren",
        b"Seite 1 von",
    ):
        assert text in pdf, text
    assert b"Nur-K2-Inhalt" not in pdf and b"Entwurf-geheim" not in pdf
    assert b"Klient2" not in pdf  # Name des anderen Teilnehmers wird nicht genannt
    event = db.execute(select(AuditEvent).where(AuditEvent.action == "client.report_exported"))
    assert event.scalar_one().details == {"entries": 2, "date_from": None, "date_to": None}


def test_period_filter_and_validation(world):  # noqa: F811
    anna = world.http["anna"]
    k1 = world.ks[0]
    old = (TODAY - timedelta(days=40)).isoformat()
    finalize(anna, create(anna, body(world, service_date=old, content="Alter-Eintrag")))
    finalize(anna, create(anna, body(world, content="Neuer-Eintrag")))
    recent = report(anna, k1.id, date_from=(TODAY - timedelta(days=7)).isoformat()).content
    assert b"Neuer-Eintrag" in recent and b"Alter-Eintrag" not in recent
    bad = report(anna, k1.id, date_from=TODAY.isoformat(), date_to=old)
    assert bad.status_code == 422
    empty = report(anna, world.ks[3].id).content
    assert b"keine Dokumentationen" in empty


def test_report_requires_client_access(world, db, make_client):  # noqa: F811
    anna = world.http["anna"]
    finalize(anna, create(anna, body(world, content="Vertraulich")))
    assert report(world.http["bernd"], world.ks[0].id).status_code == 404
    assert report(make_client(), world.ks[0].id).status_code == 401
    f.user(db, "org", Role.ORG_ADMIN, Role.SYSTEM_ADMIN)  # Verwaltung ohne Zuordnung
    org = make_client()
    f.login(org, "org")
    assert report(org, world.ks[0].id).status_code == 404

"""Telefonnummern mit Zwecken und Mitteilungen per WhatsApp (ADR 0006, Nr. 31).

Statt der echten Schnittstelle von Meta antwortet ein nachgebauter Server."""

import hashlib
import hmac
import json
import threading
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.documentation.service import berlin_today
from app.messaging.phone import PhoneError, normalize
from app.models import (
    AuditEvent,
    ClientContact,
    ContactPerson,
    ContactPersonRole,
    ContactRole,
    MessageRecipient,
    PhonePurpose,
    Role,
)
from tests import factories as f

TODAY = berlin_today()
APP_SECRET = "test-app-secret"  # noqa: S105
VERIFY = "test-verify-token"


class FakeMeta(BaseHTTPRequestHandler):
    requests: list[dict] = []

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        type(self).requests.append(
            {"path": self.path, "auth": self.headers.get("Authorization"), "body": body}
        )
        if body["to"].endswith("0000"):  # Nummer ohne WhatsApp
            status, payload = 400, {"error": {"code": 131026, "message": "undeliverable"}}
        else:
            status = 200
            payload = {"messages": [{"id": f"wamid.{len(type(self).requests)}"}]}
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture
def meta(monkeypatch):
    FakeMeta.requests = []
    server = HTTPServer(("127.0.0.1", 0), FakeMeta)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LH_WHATSAPP", "cloud")
    monkeypatch.setenv("LH_WHATSAPP_API_URL", f"http://127.0.0.1:{server.server_port}/v99.0")
    monkeypatch.setenv("LH_WHATSAPP_PHONE_NUMBER_ID", "1234567890")
    monkeypatch.setenv("LH_WHATSAPP_TOKEN", "geheimes-token")
    monkeypatch.setenv("LH_WHATSAPP_APP_SECRET", APP_SECRET)
    monkeypatch.setenv("LH_WHATSAPP_VERIFY_TOKEN", VERIFY)
    get_settings.cache_clear()
    yield FakeMeta
    server.shutdown()
    get_settings.cache_clear()


@pytest.fixture
def world(db, client, make_client):
    purposes = {
        key: PhonePurpose(key=key, name=name)
        for key, name in (
            ("contact", "Kontakt"),
            ("emergency", "Notfallinfo"),
            ("appointment", "Terminmitteilung"),
            ("marketing", "Marketing"),
        )
    }
    db.add_all(purposes.values())
    abw, garten = f.group(db, "ABW"), f.group(db, "Garten")
    anna, bernd = f.user(db, "anna", Role.STAFF), f.user(db, "bernd", Role.STAFF)
    carla = f.user(db, "carla", Role.LEAD)
    f.user_in_group(db, anna, abw)
    f.user_in_group(db, carla, abw)
    f.user_in_group(db, bernd, garten)
    meyer = f.client(db, "0815", last_name="Meyer")
    schulz = f.client(db, "0816", last_name="Schulz")
    fremd = f.client(db, "0899", last_name="Fremd")
    for c in (meyer, schulz):
        f.client_in_group(db, c, abw)
    f.client_in_group(db, fremd, garten)
    db.commit()
    http = {"anna": client}
    f.login(client, "anna")
    for name in ("bernd", "carla"):
        http[name] = make_client()
        f.login(http[name], name)
    return {
        "http": http,
        "anna": anna,
        "purposes": purposes,
        "abw": abw,
        "garten": garten,
        "meyer": meyer,
        "schulz": schulz,
        "fremd": fremd,
    }


def add_phone(http, client_id, number, purposes, whatsapp=True, **extra):
    return http.post(
        f"/api/clients/{client_id}/phones",
        json={
            "number": number,
            "whatsapp_ok": whatsapp,
            "purpose_ids": [str(p.id) for p in purposes],
            **extra,
        },
    )


def emergency_contact(db, client, mobile="0171 5550001", whatsapp=True, **validity):
    role = db.execute(
        select(ContactRole).where(ContactRole.name == "Gesetzliche Betreuung")
    ).scalar_one_or_none() or ContactRole(name="Gesetzliche Betreuung")
    person = ContactPerson(
        kind="person",
        first_name="Hans",
        last_name="Beispielbetreuer",
        mobile=mobile,
        whatsapp_ok=whatsapp,
        roles=[ContactPersonRole(role=role)],
    )
    db.add_all([role, person])
    db.flush()
    db.add(
        ClientContact(
            client_id=client.id,
            person_id=person.id,
            role_id=role.id,
            is_emergency=True,
            valid_from=validity.get("valid_from", TODAY - timedelta(days=30)),
            valid_until=validity.get("valid_until"),
        )
    )
    db.commit()
    return person


def template(http, purpose, body="Wichtige Information: {{1}}", name="Hinweis"):
    r = http.post(
        "/api/admin/message-templates",
        json={
            "name": name,
            "purpose_id": str(purpose.id),
            "whatsapp_name": "allgemeiner_hinweis",
            "language": "de",
            "body": body,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


# --------------------------------------------------------------------------- Rufnummern


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0170 1234567", "+491701234567"),
        ("+49 (170) 123-4567", "+491701234567"),
        ("0049170/1234567", "+491701234567"),
        ("+43 660 1234567", "+436601234567"),
    ],
)
def test_numbers_are_normalized_as_text(raw, expected):
    assert normalize(raw) == expected


@pytest.mark.parametrize("raw", ["12345", "abc", "+49", "0170 12 34 56 78 90 12 34 56"])
def test_invalid_numbers_rejected(raw):
    with pytest.raises(PhoneError):
        normalize(raw)


def test_client_phones_lifecycle_and_rights(world, db):
    http, meyer, p = world["http"], world["meyer"], world["purposes"]
    created = add_phone(
        http["anna"], meyer.id, "0170 1234567", [p["emergency"], p["contact"]], label="Handy"
    )
    assert created.status_code == 201
    phone = created.json()
    assert phone["number"] == "+491701234567" and phone["whatsapp_ok"] is True
    assert [x["name"] for x in phone["purposes"]] == ["Kontakt", "Notfallinfo"]
    # dieselbe Nummer nicht doppelt; ungültige Nummer abgelehnt
    assert add_phone(http["anna"], meyer.id, "+49 170 1234567", []).status_code == 409
    assert add_phone(http["anna"], meyer.id, "123", []).status_code == 422
    # fremder Klient: weder lesen noch anlegen
    assert http["bernd"].get(f"/api/clients/{meyer.id}/phones").status_code == 404
    assert add_phone(http["bernd"], meyer.id, "0171 1111111", []).status_code == 404
    # ändern und archivieren
    url = f"/api/clients/{meyer.id}/phones/{phone['id']}"
    changed = http["anna"].put(
        url, json={"number": "0170 1234567", "whatsapp_ok": False, "purpose_ids": []}
    )
    assert changed.status_code == 200 and changed.json()["purposes"] == []
    assert http["anna"].post(f"{url}/archive").json()["status"] == "archived"
    assert http["anna"].get(f"/api/clients/{meyer.id}/phones").json() == []
    # Prüfprotokoll ohne Rufnummer (SEC-003)
    events = db.execute(
        select(AuditEvent).where(AuditEvent.action.like("client_phone.%"))
    ).scalars()
    assert all("170" not in json.dumps(e.details or {}) for e in events)


def test_phone_editing_needs_permission(world, make_client, db):
    f.user(db, "org", Role.SYSTEM_ADMIN)  # vergibt die Rechte (HL-404)
    org = make_client()
    f.login(org, "org")
    grants = org.get("/api/admin/permissions").json()["grants"]
    staff = [x for x in grants["staff"] if x != "record.phones.edit"]
    assert org.put("/api/admin/permissions", json={"grants": {"staff": staff}}).status_code == 200
    anna, meyer = world["http"]["anna"], world["meyer"]
    assert add_phone(anna, meyer.id, "0170 1234567", []).status_code == 403
    assert anna.get(f"/api/clients/{meyer.id}/phones").status_code == 200  # lesen bleibt


def test_contact_person_whatsapp_needs_valid_mobile(world):
    carla = world["http"]["carla"]
    role = carla.post("/api/admin/contact-roles", json={"name": "Angehörige"}).json()
    base = {"kind": "person", "last_name": "Muster", "role_ids": [role["id"]], "whatsapp_ok": True}
    assert carla.post("/api/admin/contact-persons", json=base).status_code == 422
    bad = carla.post("/api/admin/contact-persons", json={**base, "mobile": "123"})
    assert bad.status_code == 422
    ok = carla.post("/api/admin/contact-persons", json={**base, "mobile": "0171 5550001"})
    assert ok.status_code == 201
    assert ok.json()["mobile"] == "+491715550001" and ok.json()["whatsapp_ok"] is True


# ----------------------------------------------------------------------------- Vorlagen


def test_templates_managed_by_lead_only(world):
    http, p = world["http"], world["purposes"]
    body = {
        "name": "Fahrdienst",
        "purpose_id": str(p["emergency"].id),
        "whatsapp_name": "fahrdienst_ausfall",
        "body": "Der Fahrdienst fällt heute wegen {{1}} aus.",
    }
    assert http["anna"].post("/api/admin/message-templates", json=body).status_code == 403
    created = http["carla"].post("/api/admin/message-templates", json=body)
    assert created.status_code == 201 and created.json()["param_count"] == 1
    assert http["carla"].post("/api/admin/message-templates", json=body).status_code == 409
    for wrong in (
        {"whatsapp_name": "Mit Leerzeichen"},
        {"body": "Lücke {{1}} und {{3}}"},
        {"language": "deutsch"},
    ):
        r = http["carla"].post("/api/admin/message-templates", json={**body, "name": "x", **wrong})
        assert r.status_code == 422
    # Betreuungskraft sieht aktive Vorlagen, aber keine deaktivierten
    assert [t["name"] for t in http["anna"].get("/api/message-templates").json()] == ["Fahrdienst"]
    tid = created.json()["id"]
    assert http["carla"].post(f"/api/admin/message-templates/{tid}/deactivate").status_code == 200
    assert http["anna"].get("/api/message-templates").json() == []


# ----------------------------------------------------------------- Empfänger und Versand


def test_preview_follows_purpose_whatsapp_flag_and_emergency_contacts(world, db):
    http, p, meyer, schulz = world["http"], world["purposes"], world["meyer"], world["schulz"]
    anna = http["anna"]
    add_phone(anna, meyer.id, "0170 1111111", [p["emergency"]])
    add_phone(anna, meyer.id, "0170 2222222", [p["marketing"]])  # anderer Zweck
    add_phone(anna, schulz.id, "0170 3333333", [p["emergency"]], whatsapp=False)  # kein WhatsApp
    emergency_contact(db, meyer)
    emergency_contact(db, schulz, mobile="0171 5550002", whatsapp=False)  # nicht freigegeben
    emergency_contact(
        db, schulz, mobile="0171 5550003", valid_until=TODAY - timedelta(days=1)
    )  # Beziehung beendet

    target = {"kind": "group", "group_id": str(world["abw"].id)}
    result = anna.post(
        "/api/messages/preview", json={"purpose_id": str(p["emergency"].id), "target": target}
    ).json()
    assert result["target_label"] == "Gruppe ABW" and result["clients"] == 2
    assert [(r["name"], r["relation"], r["number"]) for r in result["recipients"]] == [
        ("Monika Meyer", "Klient", "+491701111111"),
        ("Hans Beispielbetreuer", "Gesetzliche Betreuung", "+491715550001"),
    ]
    assert result["without"] == ["Monika Schulz"]
    # anderer Zweck: nur die dafür freigegebene Nummer, keine Notfallkontakte
    marketing = anna.post(
        "/api/messages/preview",
        json={"purpose_id": str(p["marketing"].id), "target": target},
    ).json()
    assert [r["number"] for r in marketing["recipients"]] == ["+491702222222"]


def test_send_to_group_uses_template_and_records_status(world, db, meta):
    http, p, meyer, schulz = world["http"], world["purposes"], world["meyer"], world["schulz"]
    anna = http["anna"]
    add_phone(anna, meyer.id, "0170 1111111", [p["emergency"]])
    add_phone(anna, schulz.id, "0170 9990000", [p["emergency"]])  # wird von Meta abgelehnt
    emergency_contact(db, meyer)
    tpl = template(http["carla"], p["emergency"], "Der Fahrdienst fällt heute wegen {{1}} aus.")

    sent = anna.post(
        "/api/messages",
        json={
            "template_id": tpl["id"],
            "params": [" Glatteis "],
            "target": {"kind": "group", "group_id": str(world["abw"].id)},
        },
    )
    assert sent.status_code == 201, sent.text
    assert sent.json()["body"] == "Der Fahrdienst fällt heute wegen Glatteis aus."
    assert sent.json()["total"] == 3

    # genau drei Aufrufe mit freigegebener Vorlage, Token und Nummer ohne Pluszeichen
    assert len(meta.requests) == 3
    first = meta.requests[0]
    assert first["path"] == "/v99.0/1234567890/messages"
    assert first["auth"] == "Bearer geheimes-token"
    assert first["body"]["template"] == {
        "name": "allgemeiner_hinweis",
        "language": {"code": "de"},
        "components": [{"type": "body", "parameters": [{"type": "text", "text": "Glatteis"}]}],
    }
    assert {r["body"]["to"] for r in meta.requests} == {
        "491701111111",
        "491709990000",
        "491715550001",
    }

    detail = anna.get(f"/api/messages/{sent.json()['id']}").json()
    assert detail["counts"] == {"queued": 0, "sent": 2, "delivered": 0, "read": 0, "failed": 1}
    failed = next(r for r in detail["recipients"] if r["status"] == "failed")
    assert failed["number"] == "+491709990000" and failed["error_code"] == "meta_131026"
    assert anna.get("/api/messages").json()[0]["total"] == 3
    # fremde Vorgänge sind nicht einsehbar
    assert http["carla"].get(f"/api/messages/{sent.json()['id']}").status_code == 404
    # Prüfprotokoll: nur Anzahl und Zweck, weder Nummern noch Text (SEC-003)
    event = db.execute(select(AuditEvent).where(AuditEvent.action == "message.sent")).scalar_one()
    assert event.details == {"purpose": "emergency", "target": "group", "recipients": 3}


def test_send_respects_selection_and_access(world, db, meta):
    http, p, meyer, fremd = world["http"], world["purposes"], world["meyer"], world["fremd"]
    anna = http["anna"]
    add_phone(anna, meyer.id, "0170 1111111", [p["emergency"]])
    emergency_contact(db, meyer)
    add_phone(http["bernd"], fremd.id, "0170 4444444", [p["emergency"]])
    tpl = template(http["carla"], p["emergency"])
    target = {"kind": "client", "client_id": str(meyer.id)}
    preview = anna.post(
        "/api/messages/preview", json={"purpose_id": str(p["emergency"].id), "target": target}
    ).json()
    only_contact = [r["key"] for r in preview["recipients"] if r["relation"] != "Klient"]
    sent = anna.post(
        "/api/messages",
        json={
            "template_id": tpl["id"],
            "params": ["Test"],
            "target": target,
            "selected": only_contact,
        },
    )
    assert sent.status_code == 201 and sent.json()["total"] == 1
    assert [r["body"]["to"] for r in meta.requests] == ["491715550001"]

    # fremder Klient bzw. fremde Gruppe: weder Vorschau noch Versand
    for foreign in (
        {"kind": "client", "client_id": str(fremd.id)},
        {"kind": "group", "group_id": str(world["garten"].id)},
    ):
        body = {"purpose_id": str(p["emergency"].id), "target": foreign}
        assert anna.post("/api/messages/preview", json=body).status_code == 404
        r = anna.post(
            "/api/messages", json={"template_id": tpl["id"], "params": ["x"], "target": foreign}
        )
        assert r.status_code == 404
    # manipulierte Auswahl kann keine fremden Empfänger hinzufügen
    forged = anna.post(
        "/api/messages",
        json={
            "template_id": tpl["id"],
            "params": ["x"],
            "target": target,
            "selected": [f"{fremd.id}||+491704444444"],
        },
    )
    assert forged.status_code == 422
    assert len(meta.requests) == 1


def test_send_validation_and_permission(world, meta, make_client, db):
    http, p, meyer = world["http"], world["purposes"], world["meyer"]
    anna = http["anna"]
    add_phone(anna, meyer.id, "0170 1111111", [p["emergency"]])
    tpl = template(http["carla"], p["emergency"])
    target = {"kind": "client", "client_id": str(meyer.id)}

    def send(params):
        return anna.post(
            "/api/messages", json={"template_id": tpl["id"], "params": params, "target": target}
        )

    assert send([]).status_code == 422  # Angabe fehlt
    assert send(["  "]).status_code == 422
    assert send(["Zeile 1\nZeile 2"]).status_code == 422
    assert send(["a", "b"]).status_code == 422
    assert meta.requests == []
    # ohne Recht kein Versand (Rechtevergabe: Systemadministration, HL-404)
    f.user(db, "org", Role.SYSTEM_ADMIN)
    org = make_client()
    f.login(org, "org")
    grants = org.get("/api/admin/permissions").json()["grants"]
    staff = [x for x in grants["staff"] if x != "messages.send"]
    org.put("/api/admin/permissions", json={"grants": {"staff": staff}})
    assert send(["ok"]).status_code == 403
    assert anna.get("/api/message-templates").status_code == 403


def test_send_refused_when_whatsapp_not_configured(world):
    http, p, meyer = world["http"], world["purposes"], world["meyer"]
    get_settings.cache_clear()
    add_phone(http["anna"], meyer.id, "0170 1111111", [p["emergency"]])
    tpl = template(http["carla"], p["emergency"])
    r = http["anna"].post(
        "/api/messages",
        json={
            "template_id": tpl["id"],
            "params": ["x"],
            "target": {"kind": "client", "client_id": str(meyer.id)},
        },
    )
    assert r.status_code == 503
    assert "whatsapp" not in http["anna"].get("/api/auth/me").json()["features"]


def test_provider_unreachable_marks_failed(world, monkeypatch):
    http, p, meyer = world["http"], world["purposes"], world["meyer"]
    monkeypatch.setenv("LH_WHATSAPP", "cloud")
    monkeypatch.setenv("LH_WHATSAPP_API_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("LH_WHATSAPP_PHONE_NUMBER_ID", "1")
    monkeypatch.setenv("LH_WHATSAPP_TOKEN", "t")
    get_settings.cache_clear()
    add_phone(http["anna"], meyer.id, "0170 1111111", [p["emergency"]])
    tpl = template(http["carla"], p["emergency"])
    sent = http["anna"].post(
        "/api/messages",
        json={
            "template_id": tpl["id"],
            "params": ["x"],
            "target": {"kind": "client", "client_id": str(meyer.id)},
        },
    )
    detail = http["anna"].get(f"/api/messages/{sent.json()['id']}").json()
    assert detail["counts"]["failed"] == 1
    assert detail["recipients"][0]["error_code"] == "unreachable"
    get_settings.cache_clear()


# ------------------------------------------------------------- Rückmeldungen von Meta


def signed(payload: dict) -> tuple[bytes, dict]:
    raw = json.dumps(payload).encode()
    digest = hmac.new(APP_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    return raw, {"X-Hub-Signature-256": f"sha256={digest}", "Content-Type": "application/json"}


def status_payload(message_id: str, status: str, **extra) -> dict:
    return {
        "entry": [
            {"changes": [{"value": {"statuses": [{"id": message_id, "status": status, **extra}]}}]}
        ]
    }


def test_webhook_updates_delivery_status(world, db, meta, make_client):
    http, p, meyer = world["http"], world["purposes"], world["meyer"]
    add_phone(http["anna"], meyer.id, "0170 1111111", [p["emergency"]])
    tpl = template(http["carla"], p["emergency"])
    sent = (
        http["anna"]
        .post(
            "/api/messages",
            json={
                "template_id": tpl["id"],
                "params": ["x"],
                "target": {"kind": "client", "client_id": str(meyer.id)},
            },
        )
        .json()
    )
    message_id = db.execute(select(MessageRecipient.provider_message_id)).scalar_one()
    outside = make_client()  # Meta ist nicht angemeldet

    def post(payload, headers=None):
        raw, good = signed(payload)
        return outside.post("/api/webhooks/whatsapp", content=raw, headers=headers or good)

    assert post(status_payload(message_id, "read")).status_code == 200
    assert post(status_payload(message_id, "delivered")).status_code == 200  # kein Rückschritt
    detail = http["anna"].get(f"/api/messages/{sent['id']}").json()
    assert detail["counts"]["read"] == 1
    # falsche oder fehlende Signatur wird abgewiesen und ändert nichts
    bad = {"X-Hub-Signature-256": "sha256=" + "0" * 64, "Content-Type": "application/json"}
    assert post(status_payload(message_id, "failed"), bad).status_code == 403
    assert (
        post(status_payload(message_id, "failed"), {"Content-Type": "application/json"}).status_code
        == 403
    )
    assert http["anna"].get(f"/api/messages/{sent['id']}").json()["counts"]["read"] == 1
    # unbekannte Nachricht und eingehende Antworten werden ignoriert, nichts wird gespeichert
    assert post(status_payload("wamid.unbekannt", "delivered")).status_code == 200
    incoming = {"entry": [{"changes": [{"value": {"messages": [{"text": {"body": "Danke"}}]}}]}]}
    assert post(incoming).status_code == 200


def test_webhook_verification_handshake(meta, make_client):
    outside = make_client()
    ok = outside.get(
        "/api/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": VERIFY, "hub.challenge": "12345"},
    )
    assert ok.status_code == 200 and ok.text == "12345"
    wrong = outside.get(
        "/api/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "falsch", "hub.challenge": "1"},
    )
    assert wrong.status_code == 403


def test_webhook_closed_without_secret(make_client):
    get_settings.cache_clear()
    outside = make_client()
    assert outside.post("/api/webhooks/whatsapp", content=b"{}").status_code == 403
    assert (
        outside.get("/api/webhooks/whatsapp", params={"hub.mode": "subscribe"}).status_code == 403
    )


def test_settings_require_credentials_for_whatsapp():
    with pytest.raises(ValueError):
        Settings(whatsapp="cloud")
    with pytest.raises(ValueError):
        Settings(whatsapp_api_url="ftp://example.org")

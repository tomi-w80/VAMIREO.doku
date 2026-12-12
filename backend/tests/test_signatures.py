"""Elektronisch erfasste Unterschriften (SIG-001 … SIG-005, DOK-006/007, AT-11)."""

import base64
import io
import logging

import pytest
from PIL import Image, ImageDraw, PngImagePlugin
from sqlalchemy import select

from app.models import AuditEvent, Role, Signature
from tests import factories as f
from tests.conftest import IS_POSTGRES
from tests.test_documentation import body, create, finalize, world  # noqa: F401 – Fixture


def signature_png(*, blank: bool = False, text_chunk: str | None = None, size=(600, 200)) -> str:
    img = Image.new("RGBA", size, (255, 255, 255, 0))
    if not blank:
        draw = ImageDraw.Draw(img)
        draw.line(
            [(40, 150), (120, 60), (200, 140), (300, 50), (420, 150)], fill=(0, 0, 0, 255), width=5
        )
    info = PngImagePlugin.PngInfo()
    if text_chunk:
        info.add_text("Comment", text_chunk)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG", pnginfo=info)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def sign(http, doc_id, kind="client", client_id=None, pointer="touch", image=None):
    payload = {"signer_kind": kind, "pointer_type": pointer, "image": image or signature_png()}
    if client_id:
        payload["client_id"] = str(client_id)
    return http.post(f"/api/documentations/{doc_id}/signatures", json=payload)


def measure(w, http, clients):
    doc = create(
        http,
        {
            **body(w, doc_type="measure", content="Unterweisung Schleifmaschine."),
            "title": "Belehrung Tischlerei",
            "participants": [{"client_id": str(k.id), "attendance": "present"} for k in clients],
        },
    )
    response = finalize(http, doc)
    assert response.status_code == 200, response.text
    return response.json()


def test_at11_employee_and_clients_sign_individually(world):  # noqa: F811
    anna = world.http["anna"]
    k1, k2 = world.ks[0], world.ks[1]
    doc = measure(world, anna, [k1, k2])
    assert doc["ack"] == "pending"

    employee = sign(anna, doc["id"], kind="employee", pointer="pen")
    assert employee.status_code == 201, employee.text
    first = sign(anna, doc["id"], client_id=k1.id).json()
    # SIG-003: Unterschrift gilt nur für diesen Klienten – K2 bleibt offen
    acks = {p["customer_number"]: p["ack_status"] for p in first["participants"]}
    assert acks == {"0801": "acknowledged", "0802": "pending"}
    assert first["ack"] == "partial"

    done = sign(anna, doc["id"], client_id=k2.id).json()
    assert done["ack"] == "complete"
    sigs = done["signatures"]
    assert [(s["signer_kind"], s["pointer_type"]) for s in sigs] == [
        ("employee", "pen"),
        ("client", "touch"),
        ("client", "touch"),
    ]
    assert {s["content_hash"] for s in sigs} == {done["versions"][-1]["content_hash"]}
    assert all(s["current"] and s["version_no"] == 1 for s in sigs)
    assert sigs[1]["signer_name"].endswith("Klient1")
    assert sigs[0]["captured_by_name"] == "Test Person"


def test_at11_signed_version_only_allows_addendum(world):  # noqa: F811
    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world))).json()
    sign(anna, doc["id"], client_id=world.ks[0].id)
    detail = anna.get(f"/api/documentations/{doc['id']}").json()
    assert detail["permissions"]["signed"] is True
    assert detail["permissions"]["can_correct"] is False

    base = {k: v for k, v in body(world, content="Geändert").items() if k != "doc_type"}
    response = anna.post(
        f"/api/documentations/{doc['id']}/corrections",
        json={**base, "lock_version": detail["lock_version"], "reason": "Änderung"},
    )
    assert response.status_code == 409
    assert "Nachtrag" in response.json()["detail"]

    after = anna.post(
        f"/api/documentations/{doc['id']}/addenda", json={"text": "Ergänzung."}
    ).json()
    assert after["content"] == doc["content"] and after["version_no"] == 1
    assert after["signatures"][0]["current"] is True


def test_signature_binds_to_current_version(world):  # noqa: F811
    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world, content="Fassung 1"))).json()
    base = {k: v for k, v in body(world, content="Fassung 2").items() if k != "doc_type"}
    corrected = anna.post(
        f"/api/documentations/{doc['id']}/corrections",
        json={**base, "lock_version": doc["lock_version"], "reason": "präzisiert"},
    )
    assert corrected.status_code == 200
    signed = sign(anna, doc["id"], kind="employee").json()
    assert signed["signatures"][0]["version_no"] == 2
    assert signed["signatures"][0]["content_hash"] == signed["versions"][1]["content_hash"]


def test_no_duplicates_and_no_drafts(world):  # noqa: F811
    anna = world.http["anna"]
    draft = create(anna, body(world))
    assert sign(anna, draft["id"], client_id=world.ks[0].id).status_code == 409
    doc = finalize(anna, draft).json()
    assert sign(anna, doc["id"], client_id=world.ks[0].id).status_code == 201
    assert sign(anna, doc["id"], client_id=world.ks[0].id).status_code == 409
    assert sign(anna, doc["id"], kind="employee").status_code == 201
    assert sign(anna, doc["id"], kind="employee").status_code == 409


def test_only_visible_participants_can_sign(world):  # noqa: F811
    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world))).json()
    assert sign(anna, doc["id"], client_id=world.ks[1].id).status_code == 422  # kein Teilnehmer
    assert sign(anna, doc["id"], client_id=world.k9.id).status_code == 422
    response = sign(anna, doc["id"], kind="employee", client_id=world.ks[0].id)
    assert response.status_code == 422
    assert (
        world.http["bernd"]
        .post(
            f"/api/documentations/{doc['id']}/signatures",
            json={"signer_kind": "employee", "pointer_type": "mouse", "image": signature_png()},
        )
        .status_code
        == 404
    )


@pytest.mark.parametrize(
    "image",
    [
        "kein-bild-aber-lang-genug-1234567890",
        "data:image/png;base64,@@@@",
        "data:image/png;base64," + base64.b64encode(b"GIF89a" + b"\0" * 64).decode(),
    ],
)
def test_invalid_images_rejected(world, image):  # noqa: F811
    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world))).json()
    assert sign(anna, doc["id"], kind="employee", image=image).status_code == 422


def test_blank_and_tiny_signatures_rejected(world):  # noqa: F811
    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world))).json()
    blank = sign(anna, doc["id"], kind="employee", image=signature_png(blank=True))
    assert blank.status_code == 422 and "leer" in blank.json()["detail"]
    assert (
        sign(anna, doc["id"], kind="employee", image=signature_png(size=(20, 10))).status_code
        == 422
    )


def test_signature_image_protected_and_clean(world, db, make_client):  # noqa: F811
    """AUTH-010/SIG-004: Bild nur für Berechtigte, ohne eingebettete Metadaten."""
    springer_user = f.user(db, "springer", Role.STAFF)
    f.assign(db, springer_user, world.ks[0])
    f.assign(db, springer_user, world.k9)
    springer = make_client()
    f.login(springer, "springer")
    doc = finalize(
        springer, create(springer, body(world, doc_type="group", clients=[world.ks[0], world.k9]))
    ).json()
    sign(
        springer,
        doc["id"],
        client_id=world.ks[0].id,
        image=signature_png(text_chunk="Monika privat"),
    )
    k9_sig = sign(springer, doc["id"], client_id=world.k9.id).json()["signatures"][-1]

    own = springer.get(f"/api/documentations/{doc['id']}/signatures/{k9_sig['id']}/image")
    assert own.status_code == 200 and own.headers["content-type"] == "image/png"
    assert "no-store" in own.headers["cache-control"]

    anna = world.http["anna"]
    seen = anna.get(f"/api/documentations/{doc['id']}").json()
    assert [s["client_id"] for s in seen["signatures"]] == [str(world.ks[0].id)]
    assert (
        anna.get(f"/api/documentations/{doc['id']}/signatures/{k9_sig['id']}/image").status_code
        == 404
    )
    k1_sig = seen["signatures"][0]
    image = anna.get(f"/api/documentations/{doc['id']}/signatures/{k1_sig['id']}/image")
    assert image.status_code == 200
    assert b"Monika" not in image.content
    assert Image.open(io.BytesIO(image.content)).mode == "L"
    assert (
        world.http["bernd"]
        .get(f"/api/documentations/{doc['id']}/signatures/{k1_sig['id']}/image")
        .status_code
        == 404
    )


def test_signature_not_in_logs_but_audited(world, db, caplog):  # noqa: F811
    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world))).json()
    image = signature_png()
    with caplog.at_level(logging.DEBUG):
        sign(anna, doc["id"], kind="employee", image=image)
    server_log = "\n".join(r.getMessage() for r in caplog.records if not r.name.startswith("httpx"))
    assert image[30:80] not in server_log
    event = db.execute(select(AuditEvent).where(AuditEvent.action == "doc.signed")).scalar_one()
    assert event.details == {"kind": "employee", "version": 1, "pointer": "touch"}


@pytest.mark.skipif(not IS_POSTGRES, reason="Trigger existiert nur in PostgreSQL")
def test_signatures_append_only(world, db):  # noqa: F811
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world))).json()
    sign(anna, doc["id"], kind="employee")
    assert db.execute(select(Signature)).scalar_one()
    for statement in ("UPDATE signatures SET pointer_type = 'mouse'", "DELETE FROM signatures"):
        with pytest.raises(DBAPIError):
            db.execute(text(statement))
        db.rollback()

"""Erweiterte Betreuungsdokumentation, beteiligte Mitarbeiter, PDF-Export (DAT-004, AT-14)."""

import io

import pytest
from PIL import Image
from reportlab import rl_config
from sqlalchemy import select

from app.models import AuditEvent, Role
from tests import factories as f
from tests.test_documentation import body, create, finalize, world  # noqa: F401
from tests.test_signatures import sign

CARE = {
    "goal": "Selbstständige Nutzung des ÖPNV (Teilhabeziel Mobilität)",
    "action_taken": "Busfahrt zur Werkstatt gemeinsam geübt.",
    "outcome": "Fahrkarte selbst gekauft, beim Umstieg unsicher.",
    "follow_up": "Umstieg nächste Woche erneut üben.",
    "involved_persons": "Mutter (telefonisch informiert)",
}


@pytest.fixture
def uncompressed_pdf(monkeypatch):
    monkeypatch.setattr(rl_config, "pageCompression", 0)


def test_care_fields_and_involved_staff(world, db):  # noqa: F811
    colleague = f.user(db, "kollegin", Role.STAFF)
    anna = world.http["anna"]
    doc = create(anna, body(world, content="", **CARE, involved_staff=[str(colleague.id)]))
    for key, value in CARE.items():
        assert doc[key] == value
    assert doc["involved_staff"] == [{"user_id": str(colleague.id), "name": "Test Person"}]
    final = finalize(anna, doc)
    assert final.status_code == 200, final.text  # Maßnahme/Ergebnis genügen ohne Freitext
    snapshot = anna.get(f"/api/documentations/{doc['id']}/versions/1").json()["snapshot"]
    assert snapshot["outcome"] == CARE["outcome"] and snapshot["involved_staff"] == ["Test Person"]
    assert anna.get("/api/documentations").json()[0]["has_follow_up"] is True


def test_care_has_no_mandatory_content_fields(world):  # noqa: F811
    """Entscheidung Nr. 19: Betreuungsdokumentation vorerst ohne inhaltliche Pflichtfelder."""
    anna = world.http["anna"]
    only_goal = create(anna, body(world, content="", goal="Nur ein Ziel"))
    assert finalize(anna, only_goal).status_code == 200
    empty = create(anna, body(world, content=""))
    assert finalize(anna, empty).status_code == 200
    # Kategorie bleibt Pflicht (Pflichtenheft DOK-001)
    no_category = create(anna, body(world, content="", category_id=None))
    assert "Kategorie" in finalize(anna, no_category).json()["detail"]


def test_involved_staff_validation(world, db):  # noqa: F811
    inactive = f.user(db, "alt", Role.STAFF, active=False)
    anna = world.http["anna"]
    for staff in ([str(inactive.id)], [str(world.anna.id)], [str(world.bernd.id)] * 2):
        response = anna.post("/api/documentations", json=body(world, involved_staff=staff))
        assert response.status_code == 422


def test_care_fields_only_for_care_docs(world):  # noqa: F811
    anna = world.http["anna"]
    doc = create(anna, body(world, doc_type="group", clients=world.ks[:2], **CARE))
    assert doc["goal"] is None and doc["outcome"] is None


def test_correction_of_care_field_creates_version(world):  # noqa: F811
    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world, **CARE))).json()
    data = {
        k: v
        for k, v in body(world, **{**CARE, "outcome": "Umstieg gelungen."}).items()
        if k != "doc_type"
    }
    corrected = anna.post(
        f"/api/documentations/{doc['id']}/corrections",
        json={**data, "lock_version": doc["lock_version"], "reason": "präzisiert"},
    )
    assert corrected.status_code == 200 and corrected.json()["version_no"] == 2


def test_colleagues_list(world, db):  # noqa: F811
    f.user(db, "alt", Role.STAFF, active=False)
    names = [c["display_name"] for c in world.http["anna"].get("/api/me/colleagues").json()]
    assert len(names) == 2  # carla, bernd – nicht anna selbst, nicht inaktive


def test_at14_pdf_export(world, db, uncompressed_pdf):  # noqa: F811
    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world, **CARE))).json()
    sign(anna, doc["id"], client_id=world.ks[0].id)
    response = anna.get(f"/api/documentations/{doc['id']}/pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("attachment")
    pdf = response.content
    assert pdf.startswith(b"%PDF")
    for text in (
        b"Betreuungsziel",
        b"Durchgef",
        b"Weiterer Handlungsbedarf",
        b"Version 1",
        doc["id"].encode(),
        b"Seite 1 von",
        b"gilt f",
        b"Klient",
        b"Unterschriften",
    ):
        assert text in pdf, text
    assert b"/Subtype /Image" in pdf  # Unterschriftsbild eingebettet
    event = db.execute(select(AuditEvent).where(AuditEvent.action == "doc.exported_pdf"))
    assert event.scalar_one().details == {"version": 1, "status": "final"}


def test_pdf_respects_permissions_and_marks_drafts(world, db, make_client, uncompressed_pdf):  # noqa: F811
    springer = f.user(db, "springer", Role.STAFF)
    f.assign(db, springer, world.ks[0])
    f.assign(db, springer, world.k9)
    http = make_client()
    f.login(http, "springer")
    doc = finalize(
        http, create(http, body(world, doc_type="group", clients=[world.ks[0], world.k9]))
    ).json()
    pdf = world.http["anna"].get(f"/api/documentations/{doc['id']}/pdf").content
    assert b"Fremd" not in pdf and b"0899" not in pdf
    assert b"1 weitere Teilnehmende" in pdf
    f.user(db, "fremd", Role.STAFF)  # ohne Zuordnung
    stranger = make_client()
    f.login(stranger, "fremd")
    assert stranger.get(f"/api/documentations/{doc['id']}/pdf").status_code == 404

    draft = create(world.http["anna"], body(world))
    assert b"ENTWURF" in world.http["anna"].get(f"/api/documentations/{draft['id']}/pdf").content


def test_organization_logo_in_pdf(world, db, make_client, uncompressed_pdf):  # noqa: F811
    f.user(db, "org", Role.SYSTEM_ADMIN)  # Sys → Organisation (HL-404)
    org = make_client()
    f.login(org, "org")
    assert world.http["anna"].put("/api/admin/organization", json={"name": "X"}).status_code == 403
    org.put("/api/admin/organization", json={"name": "Lebenshilfe Harzkreis-Quedlinburg gGmbH"})
    logo = io.BytesIO()
    Image.new("RGBA", (300, 100), (0, 105, 180, 255)).save(logo, format="PNG")
    assert org.put(
        "/api/admin/organization/logo", files={"file": ("logo.png", logo.getvalue(), "image/png")}
    ).json()["has_logo"]
    assert (
        org.put(
            "/api/admin/organization/logo", files={"file": ("x.png", b"kein bild", "image/png")}
        ).status_code
        == 422
    )

    anna = world.http["anna"]
    doc = finalize(anna, create(anna, body(world))).json()
    pdf = anna.get(f"/api/documentations/{doc['id']}/pdf").content
    assert b"Lebenshilfe Harzkreis-Quedlinburg" in pdf
    assert pdf.count(b"/Subtype /Image") >= 2  # Organisationslogo + Modul-Logo
    assert org.delete("/api/admin/organization/logo").json()["has_logo"] is False

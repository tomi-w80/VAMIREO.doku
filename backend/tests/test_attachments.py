"""Datei-Anhänge: Whitelist, Inhaltsprüfung, Virenprüfung, Zugriffsschutz (DAT-001 … 003, AT-13)."""

import io
import socket
import struct
import threading
import zipfile
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import select

from app.core.config import get_settings
from app.models import Attachment, AuditEvent
from tests.test_documentation import body, create, finalize, world  # noqa: F401

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
EICAR = rb"X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


def office(kind: str, extra: dict[str, bytes] | None = None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml" if kind == "docx" else "xl/workbook.xml", "<x/>")
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return buffer.getvalue()


def upload(http, doc_id, name, data, mime="application/octet-stream"):
    return http.post(
        f"/api/documentations/{doc_id}/attachments", files={"file": (name, data, mime)}
    )


@pytest.fixture
def fake_clamd(monkeypatch):
    """Minimaler clamd (INSTREAM-Protokoll) im Hintergrund."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen()
    port = server.getsockname()[1]

    def serve():
        while True:
            try:
                conn, _ = server.accept()
            except OSError:
                return
            with conn:
                assert conn.recv(10) == b"zINSTREAM\0"
                data = b""
                while True:
                    header = b""
                    while len(header) < 4:
                        header += conn.recv(4 - len(header))
                    (size,) = struct.unpack(">I", header)
                    if size == 0:
                        break
                    while size:
                        chunk = conn.recv(min(size, 65536))
                        data += chunk
                        size -= len(chunk)
                found = b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE" in data
                conn.sendall(b"stream: Eicar-Test-Signature FOUND\0" if found else b"stream: OK\0")

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    settings = get_settings()
    monkeypatch.setattr(settings, "malware_scan", "clamav")
    monkeypatch.setattr(settings, "clamav_host", "127.0.0.1")
    monkeypatch.setattr(settings, "clamav_port", port)
    yield
    server.close()


def test_upload_and_download_pdf(world):  # noqa: F811
    anna = world.http["anna"]
    doc = create(anna, body(world))
    response = upload(anna, doc["id"], "Arztbrief.pdf", PDF, "application/pdf")
    assert response.status_code == 201, response.text
    att = response.json()["attachments"][0]
    assert att["filename"] == "Arztbrief.pdf" and att["content_type"] == "application/pdf"
    assert att["scan_status"] == "not_scanned" and att["after_final"] is False

    download = anna.get(f"/api/documentations/{doc['id']}/attachments/{att['id']}")
    assert download.status_code == 200 and download.content == PDF
    assert download.headers["content-disposition"].startswith("attachment")
    assert download.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in download.headers["content-security-policy"]
    assert "no-store" in download.headers["cache-control"]


@pytest.mark.parametrize(
    ("name", "data", "reason"),
    [
        ("tool.exe", b"MZ\x90\x00" + b"\0" * 64, "nicht erlaubt"),
        ("notiz.txt", b"Hallo", "nicht erlaubt"),
        ("bild.png", PDF, "passt nicht zum Inhalt"),
        ("makro.docx", office("docx", {"word/vbaProject.bin": b"x"}), "Makros"),
        ("pfad.xlsx", office("xlsx", {"../../etc/passwd": b"x"}), "ungewöhnlich"),
        ("skript.pdf", b"%PDF-1.4\n<< /S /JavaScript /JS (app.alert(1)) >>", "Skripten"),
        ("leer.pdf", b"", "leer"),
    ],
)
def test_at13_disallowed_files_rejected(world, db, name, data, reason):  # noqa: F811
    anna = world.http["anna"]
    doc = create(anna, body(world))
    response = upload(anna, doc["id"], name, data)
    assert response.status_code == 422
    assert reason in response.json()["detail"]
    assert db.execute(select(Attachment)).first() is None


def test_office_files_accepted(world):  # noqa: F811
    anna = world.http["anna"]
    doc = create(anna, body(world))
    assert upload(anna, doc["id"], "Plan.docx", office("docx")).status_code == 201
    detail = upload(anna, doc["id"], "Liste.xlsx", office("xlsx")).json()
    assert [a["content_type"].split(".")[-1] for a in detail["attachments"]] == [
        "document",
        "sheet",
    ]


def test_at13_size_limit(world, monkeypatch):  # noqa: F811
    monkeypatch.setattr(get_settings(), "attachment_max_bytes", 1024)
    anna = world.http["anna"]
    doc = create(anna, body(world))
    assert upload(anna, doc["id"], "gross.pdf", PDF + b"0" * 2048).status_code == 413


def test_at13_malware_blocked_and_clean_files_marked(world, db, fake_clamd):  # noqa: F811
    anna = world.http["anna"]
    doc = create(anna, body(world))
    infected = upload(anna, doc["id"], "rechnung.pdf", b"%PDF-1.4\n" + EICAR)
    assert infected.status_code == 422 and "Schadsoftware" in infected.json()["detail"]
    assert db.execute(select(Attachment)).first() is None
    files_dir = Path(get_settings().files_dir) / "attachments"
    stored_before = set(files_dir.glob("*.bin")) if files_dir.exists() else set()
    clean = upload(anna, doc["id"], "ok.pdf", PDF).json()
    assert clean["attachments"][0]["scan_status"] == "clean"
    assert len(set(files_dir.glob("*.bin")) - stored_before) == 1
    rejected = db.execute(select(AuditEvent).where(AuditEvent.action == "attachment.rejected"))
    assert rejected.scalar_one().details["reason"].startswith("Die Datei wurde als Schadsoftware")


def test_scanner_unavailable_fails_closed(world, monkeypatch):  # noqa: F811
    settings = get_settings()
    monkeypatch.setattr(settings, "malware_scan", "clamav")
    monkeypatch.setattr(settings, "clamav_host", "127.0.0.1")
    monkeypatch.setattr(settings, "clamav_port", 9)  # nichts lauscht
    monkeypatch.setattr(settings, "clamav_timeout_seconds", 5)
    anna = world.http["anna"]
    doc = create(anna, body(world))
    assert upload(anna, doc["id"], "ok.pdf", PDF).status_code == 503


def test_image_metadata_removed_and_filename_sanitized(world):  # noqa: F811
    exif = Image.Exif()
    exif[0x010E] = "Monika Meyer GPS geheim"
    buffer = io.BytesIO()
    Image.new("RGB", (40, 40), (0, 105, 180)).save(buffer, format="JPEG", exif=exif.tobytes())
    anna = world.http["anna"]
    doc = create(anna, body(world))
    att = upload(anna, doc["id"], "../../<foto>.jpg", buffer.getvalue()).json()["attachments"][0]
    assert att["filename"] == "_foto_.jpg"
    data = anna.get(f"/api/documentations/{doc['id']}/attachments/{att['id']}").content
    assert b"Monika" not in data
    assert not Image.open(io.BytesIO(data)).getexif()


def test_at13_foreign_user_cannot_download_or_upload(world):  # noqa: F811
    anna, bernd = world.http["anna"], world.http["bernd"]
    doc = finalize(anna, create(anna, body(world))).json()
    att = upload(anna, doc["id"], "a.pdf", PDF).json()["attachments"][0]
    url = f"/api/documentations/{doc['id']}/attachments/{att['id']}"
    assert bernd.get(url).status_code == 404
    assert upload(bernd, doc["id"], "b.pdf", PDF).status_code == 404
    assert world.make_client().get(url).status_code == 401


def test_attachments_bound_to_version_and_not_deletable_after_final(world):  # noqa: F811
    anna = world.http["anna"]
    draft = create(anna, body(world))
    first = upload(anna, draft["id"], "vorher.pdf", PDF).json()["attachments"][0]
    removable = upload(anna, draft["id"], "falsch.pdf", PDF).json()["attachments"][1]
    after_delete = anna.delete(f"/api/documentations/{draft['id']}/attachments/{removable['id']}")
    assert [a["filename"] for a in after_delete.json()["attachments"]] == ["vorher.pdf"]

    doc = finalize(anna, after_delete.json()).json()
    snapshot = anna.get(f"/api/documentations/{doc['id']}/versions/1").json()["snapshot"]
    assert snapshot["attachments"] == [
        {"filename": "vorher.pdf", "sha256": first["sha256"], "size": len(PDF)}
    ]
    later = upload(anna, doc["id"], "spaeter.pdf", PDF).json()["attachments"][-1]
    assert later["after_final"] is True
    assert (
        anna.delete(f"/api/documentations/{doc['id']}/attachments/{first['id']}").status_code == 409
    )

"""Spracherfassung über den eigenen Whisper-Dienst (Entscheidung Nr. 27, ADR 0005)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.models import AuditEvent, Role
from tests import factories as f

WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 200
URL = "/api/speech/transcribe"


class FakeStt(BaseHTTPRequestHandler):
    """Nachgebauter Whisper-Dienst: merkt sich nur, was er bekommen hat."""

    received: list[bytes] = []
    status = 200
    answer = {"text": " Frau Meyer war heute konzentriert. ", "duration_s": 4.2}

    def do_POST(self):  # noqa: N802
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        type(self).received.append(body)
        payload = json.dumps(type(self).answer).encode()
        self.send_response(type(self).status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


@pytest.fixture
def stt(monkeypatch):
    FakeStt.received, FakeStt.status = [], 200
    server = HTTPServer(("127.0.0.1", 0), FakeStt)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LH_SPEECH", "whisper")
    monkeypatch.setenv("LH_SPEECH_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("LH_SPEECH_MAX_BYTES", "4096")
    get_settings.cache_clear()
    yield FakeStt
    server.shutdown()
    get_settings.cache_clear()


def post(http, raw=WEBM):
    return http.post(URL, files={"audio": ("aufnahme.webm", raw, "audio/webm")})


def test_transcribes_without_storing_content(client, db, stt, caplog):
    f.user(db, "anna", Role.STAFF)
    f.login(client, "anna")
    response = post(client)
    assert response.status_code == 200
    assert response.json() == {"text": "Frau Meyer war heute konzentriert.", "duration_s": 4.2}
    assert stt.received == [WEBM]
    # Funktion ist in /me sichtbar
    me = client.get("/api/auth/me").json()
    assert me["features"] == ["speech"] and "speech.use" in me["permissions"]
    # Prüfprotokoll: nur Metadaten, kein Text; auch nicht in den Logs (SEC-003)
    event = db.execute(
        select(AuditEvent).where(AuditEvent.action == "speech.transcribed")
    ).scalar_one()
    assert event.details == {"audio_s": 4.2, "bytes": len(WEBM)}
    assert "konzentriert" not in caplog.text and "konzentriert" not in json.dumps(event.details)


def test_requires_login_and_permission(client, db, stt, make_client):
    assert post(client).status_code == 401
    f.user(db, "sys", Role.SYSTEM_ADMIN)  # hat das Recht speech.use nicht
    f.login(client, "sys")
    assert post(client).status_code == 403
    # Recht entziehen wirkt sofort (Rechtevergabe: Systemadministration, HL-404)
    f.user(db, "org", Role.SYSTEM_ADMIN)
    f.user(db, "anna", Role.STAFF)
    org, anna = make_client(), make_client()
    f.login(org, "org")
    f.login(anna, "anna")
    assert post(anna).status_code == 200
    grants = org.get("/api/admin/permissions").json()["grants"]
    staff = [p for p in grants["staff"] if p != "speech.use"]
    assert org.put("/api/admin/permissions", json={"grants": {"staff": staff}}).status_code == 200
    assert post(anna).status_code == 403
    assert len(stt.received) == 1


def test_rejects_wrong_format_and_size(client, db, stt):
    f.user(db, "anna", Role.STAFF)
    f.login(client, "anna")
    assert post(client, b"<html>kein Ton</html>" * 5).status_code == 422
    assert post(client, WEBM + b"\x00" * 5000).status_code == 413
    assert stt.received == []  # nichts davon erreicht den Erkennungsdienst


def test_service_errors_are_mapped(client, db, stt):
    f.user(db, "anna", Role.STAFF)
    f.login(client, "anna")
    for upstream, expected in ((413, 413), (422, 422), (503, 503), (500, 503)):
        stt.status = upstream
        assert post(client).status_code == expected
    assert not db.execute(
        select(AuditEvent).where(AuditEvent.action == "speech.transcribed")
    ).first()


def test_unreachable_or_disabled_service(client, db, monkeypatch):
    f.user(db, "anna", Role.STAFF)
    f.login(client, "anna")
    # Standard: Funktion aus
    get_settings.cache_clear()
    assert post(client).status_code == 503
    assert client.get("/api/auth/me").json()["features"] == []
    # eingeschaltet, aber Dienst nicht erreichbar
    monkeypatch.setenv("LH_SPEECH", "whisper")
    monkeypatch.setenv("LH_SPEECH_URL", "http://127.0.0.1:9")
    get_settings.cache_clear()
    assert post(client).status_code == 503
    get_settings.cache_clear()


def test_speech_url_must_be_http():
    with pytest.raises(ValueError):
        Settings(speech_url="file:///etc/passwd")

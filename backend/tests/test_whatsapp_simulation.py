"""WhatsApp-Anbindung gegen einen simulierten Dienst (HL-413, ADR 0006).

Die Anbindung war in der Quelle nie mit dem echten Dienst erprobt. Diese Tests sprechen über HTTP
mit einem nachgebauten Server statt mit Meta – im Testreport als **Simulation** gekennzeichnet
(TA-T03). Die fachlichen Abläufe (Senden an Gruppen, Zustellstatus, Webhook) prüft
`test_messages.py` mit demselben Verfahren.
"""

import json
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.core.config import Settings, get_settings
from app.messaging import whatsapp


class Simulation(BaseHTTPRequestHandler):
    """Antwortet je nach Empfängernummer unterschiedlich."""

    requests: list[dict] = []

    def do_POST(self):  # noqa: N802
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        body = json.loads(raw)
        type(self).requests.append({"path": self.path, "headers": dict(self.headers), "body": body})
        to = body["to"]
        if to.endswith("1111"):  # Serverfehler ohne JSON
            self._send(502, b"Bad Gateway", "text/plain")
        elif to.endswith("2222"):  # unerwartete Antwort
            self._send(200, json.dumps({"ok": True}).encode())
        elif to.endswith("3333"):  # zu langsam
            time.sleep(3)
            self._send(200, json.dumps({"messages": [{"id": "wamid.spaet"}]}).encode())
        elif to.endswith("4444"):  # Token ungültig
            err = {"error": {"code": 190, "message": "Invalid OAuth access token"}}
            self._send(401, json.dumps(err).encode())
        else:
            self._send(200, json.dumps({"messages": [{"id": "wamid.sim-1"}]}).encode())

    def _send(self, status: int, data: bytes, ctype: str = "application/json"):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture
def dienst(monkeypatch):
    Simulation.requests = []
    server = HTTPServer(("127.0.0.1", 0), Simulation)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LH_WHATSAPP", "cloud")
    monkeypatch.setenv("LH_WHATSAPP_API_URL", f"http://127.0.0.1:{server.server_port}/v23.0/")
    monkeypatch.setenv("LH_WHATSAPP_PHONE_NUMBER_ID", "1098765")
    monkeypatch.setenv("LH_WHATSAPP_TOKEN", "sim-token")
    monkeypatch.setenv("LH_WHATSAPP_APP_SECRET", "sim-secret")
    monkeypatch.setenv("LH_WHATSAPP_VERIFY_TOKEN", "sim-verify")
    monkeypatch.setenv("LH_WHATSAPP_TIMEOUT_S", "2")
    get_settings.cache_clear()
    yield Simulation
    server.shutdown()
    get_settings.cache_clear()


def test_default_is_disabled_without_any_network_access(monkeypatch):
    # Standard aus (TECH-006): ohne Konfiguration keine Verbindung nach außen
    assert Settings().whatsapp == "disabled"
    for key in ("LH_WHATSAPP", "LH_WHATSAPP_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    get_settings.cache_clear()

    def kein_netz(*args, **kwargs):
        raise AssertionError("Netzzugriff trotz ausgeschalteter Anbindung")

    monkeypatch.setattr(urllib.request, "urlopen", kein_netz)
    assert whatsapp.enabled() is False
    with pytest.raises(whatsapp.ProviderError) as exc:
        whatsapp.send_template("+491701234567", "termin", "de", [])
    assert exc.value.code == "disabled"
    get_settings.cache_clear()


def test_sends_template_with_expected_request(dienst):
    wamid = whatsapp.send_template("+491701234567", "termin_erinnerung", "de", ["Montag", "9 Uhr"])
    assert wamid == "wamid.sim-1"
    [req] = dienst.requests
    assert req["path"] == "/v23.0/1098765/messages"  # Schrägstrich am Ende der Adresse egal
    assert req["headers"]["Authorization"] == "Bearer sim-token"
    assert req["headers"]["Content-Type"] == "application/json"
    assert req["body"] == {
        "messaging_product": "whatsapp",
        "to": "491701234567",  # ohne „+“
        "type": "template",
        "template": {
            "name": "termin_erinnerung",
            "language": {"code": "de"},
            "components": [
                {
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": "Montag"},
                        {"type": "text", "text": "9 Uhr"},
                    ],
                }
            ],
        },
    }


def test_template_without_parameters_has_no_components(dienst):
    whatsapp.send_template("+491701234567", "hinweis", "de", [])
    assert "components" not in dienst.requests[0]["body"]["template"]


@pytest.mark.parametrize(
    ("number", "code"),
    [
        ("+491701111111", "http_502"),  # Serverfehler ohne JSON
        ("+491702222222", "unexpected_response"),
        ("+491703333333", "unreachable"),  # Zeitüberschreitung
        ("+491704444444", "meta_190"),  # Token ungültig – Code ohne Freitext
    ],
)
def test_provider_failures_become_codes(dienst, number, code):
    with pytest.raises(whatsapp.ProviderError) as exc:
        whatsapp.send_template(number, "termin", "de", [])
    assert exc.value.code == code
    # Der Code enthält weder Nummer noch Text der Gegenstelle (SEC-003)
    assert number.lstrip("+") not in exc.value.code
    assert "OAuth" not in exc.value.code


def test_signature_check_of_status_callbacks(dienst):
    import hashlib
    import hmac

    body = b'{"entry":[]}'
    good = "sha256=" + hmac.new(b"sim-secret", body, hashlib.sha256).hexdigest()
    assert whatsapp.valid_signature(body, good)
    assert not whatsapp.valid_signature(body + b" ", good)
    assert not whatsapp.valid_signature(body, None)
    assert not whatsapp.valid_signature(body, good.replace("sha256=", "sha1="))

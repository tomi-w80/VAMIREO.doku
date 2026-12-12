"""Versand über die offizielle WhatsApp Business Platform (Cloud API von Meta) – ADR 0006.

- Es werden ausschließlich bei Meta freigegebene Vorlagen verschickt.
- Zugangsdaten kommen aus der Umgebung (`LH_WHATSAPP_*`), nie aus dem Repository.
- Logs enthalten weder Rufnummern noch Texte (SEC-003); Fehler werden als Code gemeldet.
"""

import hashlib
import hmac
import json
import urllib.error
import urllib.request

from app.core.config import get_settings


class ProviderError(Exception):
    """Versand fehlgeschlagen; `code` ist für das Protokoll bestimmt (keine Inhalte)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def enabled() -> bool:
    return get_settings().whatsapp != "disabled"


def send_template(number: str, template: str, language: str, params: list[str]) -> str:
    """Schickt eine Vorlagen-Nachricht und liefert die Nachrichtenkennung von WhatsApp."""
    settings = get_settings()
    if settings.whatsapp == "disabled":
        raise ProviderError("disabled")
    payload = {
        "messaging_product": "whatsapp",
        "to": number.lstrip("+"),
        "type": "template",
        "template": {"name": template, "language": {"code": language}},
    }
    if params:
        payload["template"]["components"] = [
            {"type": "body", "parameters": [{"type": "text", "text": p} for p in params]}
        ]
    url = f"{settings.whatsapp_api_url.rstrip('/')}/{settings.whatsapp_phone_number_id}/messages"
    # Die Adresse stammt aus der Server-Konfiguration (auf http/https geprüft), nie vom Benutzer.
    request = urllib.request.Request(  # noqa: S310
        url,
        data=json.dumps(payload).encode(),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.whatsapp_token}",
        },
    )
    try:
        opened = urllib.request.urlopen(request, timeout=settings.whatsapp_timeout_s)  # noqa: S310
        with opened as response:
            body = json.loads(response.read(64 * 1024))
    except urllib.error.HTTPError as exc:
        raise ProviderError(_error_code(exc)) from None
    except (OSError, ValueError):
        raise ProviderError("unreachable") from None
    try:
        return str(body["messages"][0]["id"])[:128]
    except (KeyError, IndexError, TypeError):
        raise ProviderError("unexpected_response") from None


def _error_code(exc: urllib.error.HTTPError) -> str:
    """Fehlercode von Meta (z. B. 131026 = Empfänger nicht erreichbar) – ohne Freitext."""
    try:
        detail = json.loads(exc.read(64 * 1024)).get("error", {})
        code = detail.get("code")
        if isinstance(code, int):
            return f"meta_{code}"
    except (ValueError, AttributeError, OSError):
        pass
    return f"http_{exc.code}"


def valid_signature(raw_body: bytes, header: str | None) -> bool:
    """Prüft `X-Hub-Signature-256` der Rückmeldungen von Meta (HMAC-SHA256 mit App-Secret)."""
    secret = get_settings().whatsapp_app_secret
    if not secret or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header[7:])

"""Verarbeitung gezeichneter Unterschriften (SIG-001, SIG-004, DAT-002).

Das Bild kommt als PNG-Data-URL vom Signaturfeld. Es wird geprüft (echtes PNG, Größe,
nicht leer), ohne Metadaten neu kodiert und mit zufälligem Namen geschützt abgelegt.
Signaturbilder sind schutzwürdige Daten: nie in Logs, Auslieferung nur über die API.
"""

import base64
import binascii
import hashlib
import io
import os
import re
import secrets
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings

MAX_DATA_URL = 400_000  # Zeichen (≈ 300 KB PNG)
MAX_WIDTH, MAX_HEIGHT = 2400, 1200
MIN_INK_PIXELS = 60
_PREFIX = "data:image/png;base64,"
_NAME_RE = re.compile(r"^[0-9a-f]{32}\.png$")


class SignatureImageError(ValueError):
    pass


def process(data_url: str) -> bytes:
    if not data_url.startswith(_PREFIX) or len(data_url) > MAX_DATA_URL:
        raise SignatureImageError("Die Unterschrift muss als PNG-Bild übermittelt werden.")
    try:
        raw = base64.b64decode(data_url[len(_PREFIX) :], validate=True)
    except (binascii.Error, ValueError):
        raise SignatureImageError("Die Unterschrift ist beschädigt.") from None
    invalid = SignatureImageError("Die Unterschrift ist kein gültiges Bild.")
    try:
        with Image.open(io.BytesIO(raw)) as probe:
            if probe.format != "PNG":
                raise invalid
            probe.verify()
        with Image.open(io.BytesIO(raw)) as img:
            if (
                img.width > MAX_WIDTH
                or img.height > MAX_HEIGHT
                or img.width < 50
                or img.height < 30
            ):
                raise SignatureImageError("Das Unterschriftsfeld hat eine ungültige Größe.")
            rgba = img.convert("RGBA")
    except SignatureImageError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError):
        raise invalid from None

    # Auf weißen Hintergrund legen und in Graustufen wandeln (entfernt Metadaten)
    canvas = Image.new("RGB", rgba.size, (255, 255, 255))
    canvas.paste(rgba, mask=rgba.getchannel("A"))
    gray = canvas.convert("L")
    ink = ImageOps.invert(gray).point(lambda v: 255 if v > 64 else 0)
    if ink.getbbox() is None or sum(1 for v in ink.getdata() if v) < MIN_INK_PIXELS:
        raise SignatureImageError("Das Unterschriftsfeld ist leer.")
    out = io.BytesIO()
    gray.save(out, format="PNG", optimize=True)
    return out.getvalue()


def _dir() -> Path:
    directory = Path(get_settings().files_dir) / "signatures"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    return directory


def store(data: bytes) -> tuple[str, str]:
    """Speichert das Bild; liefert (Dateiname, SHA-256)."""
    name = f"{secrets.token_hex(16)}.png"
    directory = _dir()
    tmp = directory / f".{name}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    tmp.replace(directory / name)
    return name, hashlib.sha256(data).hexdigest()


def path(name: str) -> Path | None:
    if not _NAME_RE.match(name or ""):
        return None
    p = _dir() / name
    return p if p.is_file() else None

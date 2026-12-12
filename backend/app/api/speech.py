"""Spracherfassung: Sprache zu Text über den eigenen Whisper-Container (ADR 0005, Nr. 27).

- Die Aufnahme geht ausschließlich an den Dienst im internen Docker-Netz – kein externer Dienst.
- Nichts wird gespeichert: weder die Aufnahme noch der erkannte Text. Der Text geht nur als
  Antwort an den Browser und wird dort in das Textfeld eingefügt.
- Logs und Prüfprotokoll enthalten nur Metadaten (Dauer, Größe), niemals Inhalte (SEC-003).
"""

import json
import urllib.error
import urllib.request
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from app import audit
from app.auth.deps import DbSession
from app.core.config import get_settings
from app.permissions import Perm

router = APIRouter(prefix="/speech", tags=["Spracherfassung"])

SpeechUser = Perm("speech.use")


class TranscriptOut(BaseModel):
    text: str
    duration_s: float


def _looks_like_audio(raw: bytes) -> bool:
    """Grobe Inhaltsprüfung der Containerformate, die Browser aufnehmen."""
    return (
        raw[:4] == b"\x1a\x45\xdf\xa3"  # WebM/Matroska (Chrome, Firefox, Edge)
        or raw[:4] == b"OggS"  # OGG (Firefox)
        or raw[4:8] == b"ftyp"  # MP4/AAC (Safari, iOS)
        or (raw[:4] == b"RIFF" and raw[8:12] == b"WAVE")
    )


def _unavailable() -> HTTPException:
    return HTTPException(
        503, detail="Die Spracherkennung ist derzeit nicht erreichbar. Bitte später erneut."
    )


@router.post(
    "/transcribe",
    response_model=TranscriptOut,
    summary="Aufnahme in Text umwandeln (nichts wird gespeichert)",
)
def transcribe(
    audio: Annotated[UploadFile, File(description="Tonaufnahme aus dem Browser")],
    user: SpeechUser,
    db: DbSession,
) -> TranscriptOut:
    settings = get_settings()
    if settings.speech == "disabled":
        raise HTTPException(
            503, detail="Die Spracherfassung ist auf diesem Server nicht eingerichtet."
        )

    raw = audio.file.read(settings.speech_max_bytes + 1)
    if len(raw) > settings.speech_max_bytes:
        raise HTTPException(
            413, detail="Die Aufnahme ist zu lang. Bitte in kürzeren Abschnitten diktieren."
        )
    if not _looks_like_audio(raw):
        raise HTTPException(422, detail="Die Aufnahme hat kein unterstütztes Format.")

    # speech_url ist auf http(s) geprüft (Settings) und keine Benutzereingabe.
    request = urllib.request.Request(  # noqa: S310
        f"{settings.speech_url.rstrip('/')}/transcribe?language=de",
        data=raw,
        method="POST",
        headers={"Content-Type": "application/octet-stream"},
    )
    try:
        # Ziel ist fest der interne Dienst aus der Konfiguration, keine Benutzereingabe.
        opened = urllib.request.urlopen(request, timeout=settings.speech_timeout_s)  # noqa: S310
        with opened as response:
            result = json.loads(response.read(1024 * 1024))
    except urllib.error.HTTPError as exc:
        if exc.code == 413:
            raise HTTPException(
                413, detail="Die Aufnahme ist zu lang. Bitte in kürzeren Abschnitten diktieren."
            ) from None
        if exc.code == 422:
            raise HTTPException(422, detail="Die Aufnahme konnte nicht gelesen werden.") from None
        raise _unavailable() from None
    except (OSError, ValueError):  # Dienst nicht erreichbar, Zeitüberschreitung, kaputte Antwort
        raise _unavailable() from None

    text = str(result.get("text", "")).strip()
    duration = float(result.get("duration_s", 0))
    audit.record(
        db,
        "speech.transcribed",
        actor_id=user.id,
        details={"audio_s": round(duration, 1), "bytes": len(raw)},
    )
    db.commit()
    return TranscriptOut(text=text, duration_s=duration)

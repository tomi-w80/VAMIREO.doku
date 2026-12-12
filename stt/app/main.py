"""VAMIREO-Spracherkennung: Whisper lokal im eigenen Container (ADR 0005).

- Kein Internetzugang zur Laufzeit; das Modell ist im Image enthalten.
- Tonaufnahmen werden nur im Arbeitsspeicher verarbeitet und nie gespeichert.
- Logs enthalten nur Dauer und Rechenzeit – niemals den erkannten Text (SEC-003).
- Nur aus dem internen Docker-Netz erreichbar; aufgerufen wird ausschließlich von der API.
"""

import io
import logging
import os
import threading
import time

import av
import numpy as np
import onnxruntime
from fastapi import FastAPI, HTTPException, Request
from faster_whisper import WhisperModel
from starlette.concurrency import run_in_threadpool

MODEL_DIR = os.environ.get("STT_MODEL_DIR", "/models/whisper")
MODEL_NAME = os.environ.get("STT_MODEL_NAME", "small")
MAX_BYTES = int(os.environ.get("STT_MAX_BYTES", str(15 * 1024 * 1024)))
MAX_SECONDS = int(os.environ.get("STT_MAX_SECONDS", "180"))
CPU_THREADS = int(os.environ.get("STT_THREADS", "0"))  # 0 = alle Kerne
QUEUE_TIMEOUT_S = int(os.environ.get("STT_QUEUE_TIMEOUT_S", "60"))
LANGUAGES = {"de", "en"}
SAMPLE_RATE = 16000

# Keine Telemetrie (TECH-006). Der Container hat zusätzlich keinen Internetzugang.
onnxruntime.disable_telemetry_events()

log = logging.getLogger("vamireo.stt")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

app = FastAPI(title="VAMIREO Spracherkennung", docs_url=None, redoc_url=None, openapi_url=None)
_model: WhisperModel | None = None
# Eine Erkennung zur Zeit: Whisper nutzt bereits alle Kerne.
_busy = threading.Semaphore(1)


def model() -> WhisperModel:
    global _model
    if _model is None:
        _model = WhisperModel(
            MODEL_DIR,
            device="cpu",
            compute_type="int8",
            cpu_threads=CPU_THREADS,
            local_files_only=True,
        )
    return _model


@app.on_event("startup")
def _load() -> None:
    started = time.monotonic()
    model()
    log.info("modell geladen name=%s sekunden=%.1f", MODEL_NAME, time.monotonic() - started)


@app.get("/health")
def health() -> dict[str, str]:
    model()
    return {"status": "ok", "model": MODEL_NAME}


@app.post("/transcribe")
async def transcribe(request: Request, language: str = "de") -> dict[str, object]:
    if language not in LANGUAGES:
        raise HTTPException(422, detail="Sprache wird nicht unterstützt.")
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > MAX_BYTES:
            raise HTTPException(413, detail="Die Aufnahme ist zu groß.")
    if not raw:
        raise HTTPException(422, detail="Leere Aufnahme.")
    return await _run(bytes(raw), language)


async def _run(raw: bytes, language: str) -> dict[str, object]:
    return await run_in_threadpool(_transcribe, raw, language)


class TooLong(Exception):
    pass


def decode(raw: bytes) -> np.ndarray:
    """Beliebiges Audioformat (WebM/Opus, MP4/AAC, OGG, WAV) → 16 kHz mono float32.

    Bricht ab, sobald die Höchstdauer überschritten ist (begrenzt Speicher und Rechenzeit).
    """
    limit = MAX_SECONDS * SAMPLE_RATE
    chunks: list[np.ndarray] = []
    total = 0
    resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
    with av.open(io.BytesIO(raw), mode="r") as container:
        stream = next((s for s in container.streams if s.type == "audio"), None)
        if stream is None:
            raise ValueError("keine Tonspur")
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                data = out.to_ndarray().reshape(-1)
                chunks.append(data)
                total += len(data)
            if total > limit:
                raise TooLong
        for out in resampler.resample(None):
            chunks.append(out.to_ndarray().reshape(-1))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32) / 32768.0


def _transcribe(raw: bytes, language: str) -> dict[str, object]:
    try:
        audio = decode(raw)
    except TooLong:
        raise HTTPException(
            413, detail=f"Die Aufnahme ist länger als {MAX_SECONDS} Sekunden."
        ) from None
    except Exception:
        raise HTTPException(422, detail="Die Aufnahme konnte nicht gelesen werden.") from None
    seconds = len(audio) / SAMPLE_RATE
    if seconds < 0.3:
        return {"text": "", "duration_s": round(seconds, 1)}

    if not _busy.acquire(timeout=QUEUE_TIMEOUT_S):
        raise HTTPException(503, detail="Die Spracherkennung ist ausgelastet.")
    started = time.monotonic()
    try:
        segments, _info = model().transcribe(
            audio,
            language=language,
            beam_size=5,
            vad_filter=True,  # Pausen/Stille überspringen
            condition_on_previous_text=False,  # weniger „Halluzinationen“ bei Pausen
        )
        text = " ".join(s.text.strip() for s in segments).strip()
    finally:
        _busy.release()
    log.info("erkannt audio_s=%.1f rechenzeit_s=%.1f", seconds, time.monotonic() - started)
    return {"text": text, "duration_s": round(seconds, 1)}

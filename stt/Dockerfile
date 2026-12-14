# VAMIREO-Spracherkennung (Whisper, lokal) – siehe docs/decisions/0005-spracherkennung-whisper.md
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
# Keine Telemetrie (TECH-006): onnxruntime (Sprachpausen-Erkennung) würde sonst Nutzungsdaten
# sammeln. Zusätzlich hat der Container zur Laufzeit keinen Internetzugang.
ENV ORT_DISABLE_TELEMETRY=1
WORKDIR /app

# Sicherheitsupdates der Systempakete beim Bauen (HL-601: Trivy prüft das fertige Image)
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --system app && useradd --system --gid app --home /app app

COPY requirements.txt ./
RUN pip install -r requirements.txt

# Das Sprachmodell wird beim BAUEN geladen (einmalig, von huggingface.co). Zur Laufzeit hat der
# Container keinen Internetzugang und braucht auch keinen. small = schnell, medium = genauer.
ARG STT_MODEL=small
ENV HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_TELEMETRY=1
RUN python -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-${STT_MODEL}', local_dir='/models/whisper')" \
    && rm -rf /root/.cache /models/whisper/.cache
ENV HF_HUB_OFFLINE=1 STT_MODEL_NAME=${STT_MODEL} STT_MODEL_DIR=/models/whisper

COPY app ./app
# Lesbar für den Benutzer app, auch wenn die Arbeitskopie nur für root lesbar ist (umask 077)
RUN chmod -R a+rX /app
USER app

EXPOSE 9000
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:9000/health', timeout=8).status == 200 else 1)"

# Kein Zugriffslog; der Dienst protokolliert nur Dauer und Rechenzeit (SEC-003).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "9000", "--no-access-log"]

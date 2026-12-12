FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PIP_DEFAULT_TIMEOUT=120 PIP_RETRIES=10
WORKDIR /app

# Sicherheitsupdates der Systempakete beim Bauen (HL-601: Trivy prüft das fertige Image)
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --system app && useradd --system --gid app --home /app app

# VERSION und CHANGELOG.md aus dem Wurzelverzeichnis (Build-Kontext „root“, siehe compose.yaml)
COPY --from=root VERSION CHANGELOG.md /
COPY pyproject.toml ./
COPY app ./app
RUN pip install .

COPY alembic.ini docker-entrypoint.sh ./
COPY migrations ./migrations

RUN mkdir -p /data/files && chown app:app /data/files
USER app

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health/ready', timeout=4).status == 200 else 1)"

ENTRYPOINT ["./docker-entrypoint.sh"]
# Weitergeleitete Header (X-Forwarded-For/-Proto) nur von LH_TRUSTED_PROXIES glauben – in Compose
# ist das der Proxy-Container (HL-504). Ohne Angabe: nur 127.0.0.1.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips \"${LH_TRUSTED_PROXIES:-127.0.0.1}\""]

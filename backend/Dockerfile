# ── Backend – FastAPI API server ──────────────────────────────────────────────
ARG PYTHON_VERSION=3.12
FROM python:${PYTHON_VERSION}-slim AS builder

WORKDIR /build
RUN pip install --no-cache-dir --upgrade pip
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ── Runtime ───────────────────────────────────────────────────────────────────
FROM python:${PYTHON_VERSION}-slim AS runtime

RUN useradd --create-home --shell /bin/sh app

WORKDIR /app

COPY --from=builder /install /usr/local

# Application source
COPY --chown=app:app . .

# Runtime data directories (volume mount will overlay /data at startup)
RUN mkdir -p /data/retriever/chroma /data/policies /data/routing \
    && chown -R app:app /data \
    && chmod +x /app/entrypoint.sh

ENV APP_ENV=production \
    DATABASE_URL=sqlite:////data/commerceops.db \
    REDIS_URL=redis://redis:6379/0 \
    CORS_ORIGINS=http://localhost:5173 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER app

EXPOSE 8000

HEALTHCHECK --interval=20s --timeout=10s --start-period=60s --retries=5 \
    CMD python -c \
    "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

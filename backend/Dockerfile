# ==============================================================================
# DevOpsPilot Backend Dockerfile (Multi-Stage, Non-Root Runtime)
# ==============================================================================
FROM python:3.13.5-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.13.5-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Create non-root runtime user
RUN groupadd --gid 10001 devopspilot && \
    useradd --uid 10001 --gid devopspilot --create-home devopspilot

WORKDIR /app
COPY --from=builder /install /usr/local
COPY --chown=devopspilot:devopspilot app ./app
COPY --chown=devopspilot:devopspilot alembic ./alembic
COPY --chown=devopspilot:devopspilot alembic.ini ./alembic.ini

USER devopspilot

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health')" || exit 1

# Single worker keeps the per-user in-memory RuntimeStore registry consistent across requests
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

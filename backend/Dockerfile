FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000 \
    WEB_CONCURRENCY=2 \
    FORWARDED_ALLOW_IPS="172.28.0.0/24" \
    UPLOAD_DIR="/var/lib/elfarida/uploads"

WORKDIR /app

# Create dedicated non-root runtime user with deterministic UID/GID
RUN groupadd --system --gid 999 appgroup \
    && useradd --system --uid 999 --gid appgroup --no-create-home --shell /usr/sbin/nologin appuser

# Install strictly from the locked dependency file for reproducible builds
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock

# Prepare upload directory owned by appuser (for newly initialized volumes)
RUN mkdir -p /var/lib/elfarida/uploads \
    && chown -R appuser:appgroup /var/lib/elfarida/uploads \
    && chmod 750 /var/lib/elfarida/uploads

COPY --chown=appuser:appgroup alembic.ini .
COPY --chown=appuser:appgroup alembic ./alembic
COPY --chown=appuser:appgroup app ./app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

# Migrations are run as a controlled deployment step (not on every replica startup).
# --no-access-log avoids duplicate plain-text access lines; RequestCorrelationMiddleware emits JSON logs.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers ${WEB_CONCURRENCY} --proxy-headers --forwarded-allow-ips ${FORWARDED_ALLOW_IPS} --no-access-log"]

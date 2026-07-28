FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    libgl1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN addgroup --system --gid 1001 appgroup \
    && adduser --system --uid 1001 --gid 1001 --no-create-home appuser

# ── AI layer — installed first so it stays cached when app code changes ───────
COPY backend/requirements/ai.txt requirements/ai.txt
RUN pip install -r requirements/ai.txt

# ── Development stage ─────────────────────────────────────────────────────────
FROM base AS development

COPY backend/requirements/base.txt requirements/base.txt
COPY backend/requirements/development.txt requirements/development.txt

RUN pip install -r requirements/base.txt -r requirements/development.txt

COPY backend/ .

RUN chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

# ── Production stage ──────────────────────────────────────────────────────────
FROM base AS production

COPY backend/requirements/base.txt requirements/base.txt
COPY backend/requirements/production.txt requirements/production.txt

RUN pip install -r requirements/base.txt -r requirements/production.txt

COPY backend/ .

RUN python manage.py collectstatic --noinput --settings=config.settings.production 2>/dev/null || true

RUN chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/api/health/ || exit 1

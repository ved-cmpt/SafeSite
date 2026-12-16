# syntax=docker/dockerfile:1

# ---- 1. Build the single-page app -------------------------------------------
FROM node:24-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- 2. Runtime: API + built SPA on one origin, as a non-root user -----------
FROM python:3.14-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ENV=production \
    STATIC_DIR=/app/static \
    PORT=8000
WORKDIR /app

RUN groupadd --system --gid 10001 safesite \
 && useradd --system --uid 10001 --gid safesite --home-dir /app --shell /usr/sbin/nologin safesite

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-compile -r requirements.txt

COPY backend/alembic.ini ./alembic.ini
COPY backend/alembic ./alembic
COPY backend/app ./app
COPY --from=web /web/dist ./static
COPY infra/start.sh ./start.sh
RUN chmod 0555 ./start.sh && chown -R root:root /app && chmod -R a-w /app

USER safesite
EXPOSE 8000

# Liveness needs no database; readiness is /api/v1/health/ready.
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/v1/health/live' % os.environ.get('PORT','8000'), timeout=4)"

CMD ["./start.sh"]

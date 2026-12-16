#!/bin/sh
# Container entrypoint: run the release step (migrations + baseline seed), then serve.
set -eu

if [ "${RUN_RELEASE_ON_START:-true}" = "true" ]; then
  python -m app.release
fi

exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8000}" \
  --proxy-headers \
  --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-127.0.0.1}" \
  --no-server-header \
  --log-level warning

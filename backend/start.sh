#!/usr/bin/env bash
# Starts the API for a deployment: migrations first, then uvicorn with a
# fixed number of worker processes. Every setting can be changed from the
# environment without touching the image.
set -e

if [ -f /app/prestart.sh ]; then
    . /app/prestart.sh
fi

exec uvicorn app.main:app \
    --host 0.0.0.0 \
    --port "${PORT:-80}" \
    --workers "${WEB_CONCURRENCY:-2}" \
    --timeout-keep-alive "${KEEP_ALIVE:-5}" \
    --log-level "${LOG_LEVEL:-info}" \
    --proxy-headers \
    --forwarded-allow-ips "*"

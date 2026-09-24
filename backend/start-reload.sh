#!/usr/bin/env bash
# Starts the API for development: migrations first, then a single uvicorn
# process that restarts when a source file changes.
set -e

if [ -f /app/prestart.sh ]; then
    . /app/prestart.sh
fi

exec uvicorn app.main:app \
    --reload \
    --host 0.0.0.0 \
    --port "${PORT:-80}" \
    --log-level "${LOG_LEVEL:-info}"

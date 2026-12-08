#! /usr/bin/env bash
# Runs before the API starts: applies any pending database migrations.
set -e
alembic upgrade head

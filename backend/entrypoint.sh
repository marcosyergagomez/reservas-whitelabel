#!/bin/sh
set -eu

echo "Running migrations..."
alembic upgrade head

if [ "${SEED_ON_START:-false}" = "true" ]; then
  echo "Seeding demo data (SEED_ON_START=true)..."
  python -m app.seed
fi

echo "Starting API..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000

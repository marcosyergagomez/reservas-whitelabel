#!/bin/sh
set -eu

INTERVAL_HOURS="${DEMO_RESET_HOURS:-6}"
INTERVAL_SECS=$((INTERVAL_HOURS * 3600))

echo "Demo reset worker started (every ${INTERVAL_HOURS}h)."
echo "Waiting for API health before first cycle..."

i=0
until curl -fsS "http://api:8000/health" >/dev/null 2>&1; do
  i=$((i + 1))
  if [ "$i" -ge 60 ]; then
    echo "API health check timed out; will retry seed anyway."
    break
  fi
  sleep 2
done

# First seed is usually done by SEED_ON_START on the API.
# This loop keeps the showcase agenda clean on a schedule.
while true; do
  echo "Sleeping ${INTERVAL_HOURS}h until next demo reset..."
  sleep "$INTERVAL_SECS"
  echo "Resetting demo data..."
  if python -m app.seed; then
    echo "Demo reset OK."
  else
    echo "Demo reset failed; will retry next cycle."
  fi
done

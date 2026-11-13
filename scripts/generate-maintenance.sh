#!/usr/bin/env sh
# Generate preventive maintenance requests due on or before a date (PM-05). Safe to re-run.
# Optional: --as-of 2026-11-30 --org bishkek-fs
set -eu
cd "$(dirname "$0")/.."
docker compose exec -T backend python -m app.jobs generate-maintenance "$@"

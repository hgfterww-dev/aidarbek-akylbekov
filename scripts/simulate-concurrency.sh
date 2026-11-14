#!/usr/bin/env sh
# DEVELOPMENT ONLY (SEED-06): fires parallel requests at the running, seeded stack and checks that double booking,
# overselling stock and duplicate offline replays are prevented. Creates its own demo requests on each run.
set -eu
cd "$(dirname "$0")/.."
docker compose exec -T backend python - < scripts/simulate_concurrency.py

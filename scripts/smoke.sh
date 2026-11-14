#!/usr/bin/env sh
# Smoke test of the running, seeded stack through real HTTP (QA-08): health, a full request lifecycle and
# expected 401/404/409 failures. Runs scripts/smoke.py inside the backend container against its own API.
# Exits non-zero on any unexpected result.
set -eu
cd "$(dirname "$0")/.."
docker compose exec -T backend python - < scripts/smoke.py

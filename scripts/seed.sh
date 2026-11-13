#!/usr/bin/env sh
# Load deterministic demo data (idempotent: re-running adds nothing). Disposable demo credentials.
set -eu
cd "$(dirname "$0")/.."
docker compose exec -T backend python -m app.seed

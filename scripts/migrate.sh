#!/usr/bin/env sh
# Apply migrations explicitly (they also run on every backend container start).
set -eu
cd "$(dirname "$0")/.."
docker compose exec backend alembic upgrade head

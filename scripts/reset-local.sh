#!/usr/bin/env sh
# DESTRUCTIVE: deletes the LOCAL compose database volume and recreates a migrated database with demo seed data.
# Only touches this compose project's volumes; never a remote database.
set -eu
cd "$(dirname "$0")/.."
if [ "${1:-}" != "--yes" ]; then
  echo "This wipes the local FixFlow database volume. Re-run with --yes to confirm." >&2
  exit 1
fi
docker compose down -v --remove-orphans
docker compose up -d --build --wait db backend
sh scripts/smoke.sh
sh scripts/seed.sh

#!/usr/bin/env sh
# DESTRUCTIVE: deletes the LOCAL compose database volume and recreates an empty, migrated database.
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

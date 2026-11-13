#!/usr/bin/env sh
# Build and start db + backend; migrations are applied automatically on backend start.
set -eu
cd "$(dirname "$0")/.."
docker compose up -d --build --wait db backend
sh scripts/smoke.sh

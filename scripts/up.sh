#!/usr/bin/env sh
# Build and start db + backend; migrations are applied automatically on backend start.
set -eu
cd "$(dirname "$0")/.."
docker compose up -d --build --wait db backend
API="http://localhost:${API_PORT:-8000}"
curl -fsS "$API/api/v1/health/live" && echo
curl -fsS "$API/api/v1/health/ready" && echo

#!/usr/bin/env sh
# Verify the running stack: liveness and DB-backed readiness.
set -eu
API="${API_URL:-http://localhost:${API_PORT:-8000}}"
curl -fsS "$API/api/v1/health/live" && echo
curl -fsS "$API/api/v1/health/ready" && echo

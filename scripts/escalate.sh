#!/usr/bin/env sh
# Detect overdue requests and create one escalation each (SLA-07). Safe to re-run.
# Optional: --now 2026-11-16T12:00:00+06:00
set -eu
cd "$(dirname "$0")/.."
docker compose exec -T backend python -m app.jobs escalate "$@"

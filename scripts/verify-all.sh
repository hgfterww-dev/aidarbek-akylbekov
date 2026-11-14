#!/usr/bin/env sh
# Runs every QA-05 check for backend, web and mobile; exits non-zero on the first failure.
# Backend tests need a local PostgreSQL test database (TEST_DATABASE_URL, see .env.example).
set -eu
root="$(cd "$(dirname "$0")/.." && pwd)"
: "${TEST_DATABASE_URL:=postgresql+psycopg://fixflow:fixflow@127.0.0.1:${DB_PORT:-5432}/fixflow_test}"
export TEST_DATABASE_URL

echo "== backend"
(cd "$root/backend" && uv sync --frozen && uv run ruff check . && uv run ruff format --check . && uv run ty check . && uv run pytest -q)

echo "== web"
(cd "$root/web" && bun install --frozen-lockfile && bun run lint && bun run typecheck && bun run test:ci && bun run build)

echo "== mobile"
(cd "$root/mobile" && flutter pub get && dart format --output=none --set-exit-if-changed lib test && flutter analyze && flutter test && flutter build apk --debug)

echo "All checks passed"

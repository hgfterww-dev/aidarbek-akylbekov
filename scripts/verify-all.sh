#!/usr/bin/env sh
# Lint, type-check and test the backend. Requires TEST_DATABASE_URL (see .env.example).
set -eu
cd "$(dirname "$0")/../backend"
: "${TEST_DATABASE_URL:=postgresql+psycopg://fixflow:fixflow@127.0.0.1:${DB_PORT:-5432}/fixflow_test}"
export TEST_DATABASE_URL
uv run ruff format --check .
uv run ruff check .
uv run ty check
uv run pytest -q
cd ../web
bun install --frozen-lockfile
bun run build
cd ../mobile
flutter pub get
dart format --output=none --set-exit-if-changed lib test
flutter analyze
flutter test
flutter build apk --debug

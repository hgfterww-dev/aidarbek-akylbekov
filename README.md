# FixFlow — field service operations platform

**Demo video:** https://youtu.be/MbXjV4sVCoA

Demo (3:50, real product behaviour, demo data only; Russian narration, English on-screen captions):
0:04 setup · 0:15 web request creation · 0:36 dispatcher assignment with **Suggest slots** (original feature) ·
0:59 Android technician: offline note, app restart, auto replay, note appears on the web without reload (SSE) ·
1:57 offline sync conflict · 2:29 completion and live dashboard update · 3:03 `verify-all.sh` + concurrency
simulation, engineering decision: invariants enforced by PostgreSQL constraints · 3:22 extras.

FixFlow is a multi-organization service platform for building maintenance and equipment repair: requesters submit
and track requests on the web, dispatchers triage, schedule and monitor SLAs, admins manage the organization, and
technicians execute jobs in an Android app that keeps working offline. One FastAPI backend with PostgreSQL serves
both clients from the same records.

## Feature status

| Area | Status |
|---|---|
| Auth (cookie for web, bearer for mobile), organization selection, roles, tenant isolation | Done |
| Request intake, search/filters/pagination, lifecycle with audit, cancel/close/reopen | Done |
| Skills, availability, time off, eligibility, schedule board, DB-level overlap protection, slot suggestions | Done |
| Estimates with versions, approval/rejection, start gating, SLA pause | Done |
| Inventory, stock additions, atomic replay-safe material usage, low stock | Done |
| Business-hours SLA with holidays, AT_RISK/OVERDUE, one-time escalation | Done |
| Preventive maintenance plans with deduplicated generation | Done |
| Notes (public/internal), evidence files, notifications, SSE live updates, activity timeline, feedback | Done |
| Dashboard, reports, charts, audit log, admin settings | Done |
| Android technician app: cached jobs, offline note/photo queue, conflicts, online actions, inbox, profile | Done |
| English and Russian UI (switch on the login page / sidebar on web, Settings → Language on Android) | Done |
| Original improvement: "Suggest slots" in the assignment dialog | Done — see [docs/PRODUCT_DECISIONS.md](docs/PRODUCT_DECISIONS.md) |

Incomplete items and risks: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

## Prerequisites (tested versions)

| Tool | Version |
|---|---|
| Docker Desktop / Engine + Compose | Docker 29.9, Compose v5.7 |
| uv (backend checks outside Docker) | 0.13.8, Python 3.13 |
| Bun (web checks outside Docker) | 1.4.4 |
| Flutter (Android) | 3.50.0 stable, Dart 3.14, Android SDK 37, NDK 28.2.13676358 |

Only Docker is needed to run the system; the other tools are for tests and the APK build.

## Start

```sh
cp .env.example .env            # optional; defaults work without it
docker compose up -d --build --wait   # db, backend (runs Alembic migrations on start), web
sh scripts/seed.sh              # deterministic demo data, safe to re-run
sh scripts/smoke.sh             # real HTTP lifecycle + expected 401/404/409 failures
```

| Address | What |
|---|---|
| http://localhost:3000 | Web app |
| http://localhost:8000/api/v1/docs | OpenAPI UI (`/api/v1/openapi.json`) |
| http://localhost:8000/api/v1/health/live, `/health/ready` | Liveness / DB readiness |
| 127.0.0.1:5432 | PostgreSQL (`fixflow`/`fixflow`, local only) |

Other commands:

- `sh scripts/up.sh` — build and start db + backend, check health.
- `sh scripts/migrate.sh` — apply migrations explicitly (also automatic on backend start).
- `sh scripts/escalate.sh [--now ISO]`, `sh scripts/generate-maintenance.sh [--as-of YYYY-MM-DD]` — SLA escalation and maintenance
  generation jobs (run on demand or from cron).
- `sh scripts/simulate-concurrency.sh` — **development only**: parallel double-booking, stock-race and duplicate
  offline-replay requests against the running stack; fails if any guard is violated (SEED-06). The offline Android
  scenario is exercised with Settings → *Simulate offline* in the app.
- `sh scripts/reset-local.sh --yes` — **destructive**: deletes the local compose database volume, recreates, migrates,
  seeds and smoke-tests. Only touches this compose project.

Data survives `docker compose restart` / `down` + `up` (named volumes `db-data` and `uploads`).

## Demo accounts (disposable seed data)

Password for every account: `FixFlow-demo-2026`. Emails are `<login>@demo.fixflow.test`.

| Login | Role |
|---|---|
| `admin.bfs` / `admin.osh` | Admin of Bishkek Facility Services / Osh TechCare |
| `dispatcher.bfs` | Dispatcher (BFS) |
| `dual` | Dispatcher in BFS **and** requester in Osh (organization switch) |
| `req1.bfs`, `req2.bfs`, `req3.bfs`, `req4.osh`, `req5.osh` | Requesters |
| `tech1.bfs` … `tech4.bfs`, `tech5.osh`, `tech6.osh` | Technicians (use `tech1.bfs` on Android) |

## Android

```sh
cd mobile
flutter pub get
flutter build apk --debug
adb install -r build/app/outputs/flutter-apk/app-debug.apk
```

APK: `mobile/build/app/outputs/flutter-apk/app-debug.apk`.

- **Emulator:** the default API URL `http://10.0.2.2:8000` reaches the host's backend.
- **Physical phone:** same Wi-Fi as the computer; on the login screen open **Settings** and set
  `http://<computer LAN IP>:8000` (allow port 8000 in the firewall). The URL is stored only on the device; the APK
  contains no secrets. Cleartext HTTP is allowed only in debug/profile builds.
- **Offline demo:** open a job online, then enable airplane mode (or Settings → *Simulate offline*), add a note with
  photos, kill and restart the app, reconnect: the **Sync** tab sends it once. Reassign the job on the web before
  reconnecting to see a **Sync conflict** instead.

More: [mobile/README.md](mobile/README.md).

## Tests and checks

```sh
./scripts/verify-all.sh   # backend + web + mobile, fails on the first failing check
```

It runs exactly:

```sh
(cd backend && uv sync --frozen && uv run ruff check . && uv run ruff format --check . && uv run ty check . && uv run pytest -q)
(cd web && bun install --frozen-lockfile && bun run lint && bun run typecheck && bun run test:ci && bun run build)
(cd mobile && flutter pub get && dart format --output=none --set-exit-if-changed lib test && flutter analyze && flutter test && flutter build apk --debug)
```

Backend tests need PostgreSQL at `TEST_DATABASE_URL` (default `postgresql+psycopg://fixflow:fixflow@127.0.0.1:5432/fixflow_test`,
created by `scripts/db-init` in the compose `db`); they never touch the main database.
Optional live Android check: `cd mobile && FIXFLOW_API=http://localhost:8000 flutter test test/live_backend_test.dart`.

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — components, storage, data flow, tenant isolation, concurrency
- [docs/API.md](docs/API.md) — endpoint overview and example HTTP flows
- [docs/PRODUCT_DECISIONS.md](docs/PRODUCT_DECISIONS.md) — original improvement and trade-offs
- [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) — gaps, defects, risk notes
- [docs/VERIFICATION.md](docs/VERIFICATION.md) — commands run and results
- [docs/AI_USAGE.md](docs/AI_USAGE.md) — AI tools and verification

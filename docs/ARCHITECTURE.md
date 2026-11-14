# Architecture

## Components

```
 Browser (Next.js 16 client components)          Android (Flutter, Riverpod, drift)
        │  same-origin /api/v1 rewrite                    │  HTTP + bearer token, base URL set on the device
        ▼                                                 ▼
  web (Next.js server, :3000) ──────────────▶  backend (FastAPI, uvicorn, :8000) ──▶ db (PostgreSQL 17)
                                                    │
                                                    └── uploads volume (evidence files)
```

| Component | Path | Responsibility |
|---|---|---|
| `db` | compose service | PostgreSQL with the `db-data` volume; the only source of truth for domain state, sessions, idempotency records and audit. |
| `backend` | `backend/` | FastAPI app (`app/api/*` routers), SQLAlchemy 2 models (`app/models.py`), Alembic migrations (applied on container start), domain rules (`app/lifecycle.py`, `app/sla.py`, `app/idempotency.py`), jobs (`app/jobs.py`: SLA escalation, maintenance generation), seed (`app/seed.py`). |
| `web` | `web/` | Next.js App Router UI for requester, dispatcher, admin (and read-only technician views). All tenant data is fetched in the browser through TanStack Query; the Next.js server only serves the bundle and proxies `/api/v1/*` to the backend, so it never renders or caches organization data. |
| `mobile` | `mobile/` | Flutter technician app. `lib/data` (dio API client, drift database, repositories for the job cache and the offline queue), `lib/domain` (models, formatting), `lib/ui` (screens + Riverpod providers). |

## Database and storage

- Tables follow the domain: organizations, users, memberships, technician profiles/skills/availability/time off,
  properties, assets, asset service history, categories, service requests, assignments, estimates (+ lines),
  inventory items/movements, material usage, maintenance plans, work notes, evidence files, notifications, feedback,
  audit events, user sessions, idempotency records, business hours, holidays.
- Every tenant table has `organization_id`; foreign keys between tenant tables are **composite**
  `(organization_id, id)`, so a row can never reference another organization's row.
- Money columns are `BIGINT` tyiyn; timestamps are `timestamptz` (UTC); the organization stores its IANA timezone.
- Evidence files live in the `uploads` volume under `<organization_id>/<file_id>.<ext>`; the DB keeps metadata,
  SHA-256 and the detected content type. Files are only served by `GET /files/{id}` after the same visibility checks
  as their request.
- Android stores in SQLite (drift): `key_values` (API URL, token, cached `/auth/me`), `cached_jobs` (per organization),
  `queued_notes` + `queued_photos` (offline commands with client IDs; photo copies live in the app documents dir).

## Data flow

**Web.** UI → TanStack Query → `fetch('/api/v1/...')` (cookie session + `X-CSRF-Token`) → Next.js rewrite → FastAPI.
Mutations invalidate the affected queries; an `EventSource` on `/api/v1/events` (SSE, polling-backed) invalidates
queries when request/assignment/notification events arrive and refetches everything after a reconnect. Login,
logout and organization switch drop every cached query.

**Android.** Screens read from drift streams (`cached_jobs`, `queued_notes`), so they render instantly offline and
after restarts. A sync (app start, pull-to-refresh, reconnect detected by a 10 s `/health/live` ping) first replays
the queue, then refreshes `GET /requests` and the details/notes/activity/materials of active jobs into drift.
Notes are always written to the queue first; replay uploads photos (`client_command_id` = photo UUID,
`assignment_id`) and then posts the note (`client_command_id` = note UUID, `attachment_ids`, `assignment_id`).
Lifecycle actions, completion and material usage call the API directly and are disabled while offline; the UI
shows success only from the server response.

## Tenant isolation

1. A session belongs to a user and stores the selected organization; `/auth/organization` verifies membership.
2. One FastAPI dependency (`app/deps.py: member(...)`) re-checks on **every** request that the session is valid,
   the user active, the membership active in the selected organization, and the role allowed. It yields a context
   with `organization_id` that every query filters by.
3. Resource loaders (`request_or_404`, `get_or_404`, `ref_or_422`) return 404 for foreign IDs, 422 for foreign
   references in bodies; requesters only see their own requests, technicians only requests they were assigned.
4. The DB enforces the same boundary with composite foreign keys; the web client clears caches on switch; the
   mobile cache is keyed by organization and cleared on sign-out/switch.

## Concurrency strategy

| Invariant | Mechanism |
|---|---|
| No double booking | `EXCLUDE USING gist (technician_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (active)`; violation → 409 `schedule_conflict`. |
| Valid status transitions | `UPDATE service_requests SET status=:to WHERE id=:id AND status IN (:expected)` + audit row in the same transaction; 0 rows → 409. |
| Non-negative stock | `CHECK (quantity >= 0)` and `UPDATE ... SET quantity = quantity - :n WHERE quantity >= :n`, usage row with price snapshot in the same transaction. |
| Exactly-once commands | `idempotency_records (organization_id, client_command_id)` UNIQUE + payload hash; concurrent duplicates lose on the constraint and replay the winner's stored response. File IDs are UUIDv5 of the command ID. |
| One request per maintenance occurrence | `UNIQUE (maintenance_plan_id, occurrence_date)` on service requests + `INSERT ... ON CONFLICT DO NOTHING`. |
| One escalation per request | `escalated_at` guard + `UNIQUE (organization_id, recipient_id, dedupe_key)` on notifications. |
| Estimate decisions | the decision names the reviewed `version` (409 `estimate_version_mismatch`) and is a compare-and-set from `AWAITING_APPROVAL`; a second simultaneous decision → 409. |

No correctness rule depends on process memory, so several API workers can run side by side.

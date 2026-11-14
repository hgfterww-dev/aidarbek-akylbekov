# Known limitations

## Not implemented yet

- Android: no SSE live updates; data refreshes on sync (app start, pull-to-refresh, reconnect, after actions). The inbox and availability are online-only (not cached); server photos are viewable online only.
- Android: only notes (with photos) are queued offline; lifecycle actions, completion (with its photos) and material usage are online-only by design (MOB-08).
- Android: if a queued note hits a conflict after its photos were uploaded, those uploads stay unattached on the server.
- Android: UI flows are covered by one widget test plus manual emulator checks; no automated device/integration test. `test/live_backend_test.dart` runs only with `FIXFLOW_API` set.
- Android: cleartext HTTP is allowed only in debug/profile builds; a release build needs HTTPS.
- Web: automated tests are component tests (bun test + happy-dom + Testing Library, `web/test/`) with a stubbed API: request form validation, list filters, protected routes/role navigation, notification mutation. There is no browser end-to-end suite; full flows were checked manually in Chrome. No dark mode.
- Demo video link in `README.md` is still a placeholder.
- Intake images are uploaded after the request is created (`POST /requests/{id}/files`, kind INTAKE, max 3), not in the same call.

- Localization: English (default) and Russian. Only interface text is translated; user content (titles, addresses, notes) is shown as entered. Server error messages are translated on the client when they are static sentences; messages with embedded values (e.g. "Cannot move request from X to Y") stay in English.

## Behaviour notes

- Estimates: one DRAFT per request (edit via PUT); submitting a new version supersedes earlier submitted ones; a decision must name the reviewed `version` (409 on mismatch). Withdrawal marks the estimate SUPERSEDED (no separate WITHDRAWN state). Work may start when no estimate was submitted or the latest submitted one is APPROVED.
- SLA pauses on estimate submission and resumes on approve/reject/withdraw from the remaining business-time budget.
- Material usage requires `client_command_id` in the body (the idempotency key); quantities are integer units. Only the assigned technician can record usage, only while IN_PROGRESS.
- Jobs: `scripts/escalate.sh` and `scripts/generate-maintenance.sh` (or `POST /sla/escalations/run`, `POST /maintenance-plans/generate`) run on demand; there is no built-in periodic scheduler — run them from cron/Task Scheduler if needed. Escalation happens once per request (`escalated_at` + notification `dedupe_key`), even if the request later becomes overdue again after a priority change. Paused, completed and terminal requests are not escalated.
- Maintenance: occurrences step WEEKLY (+7 days) or MONTHLY (same day, clamped to month end) from `first_date`; generated requests use the plan creator as requester. Plans for retired assets or disabled categories are skipped and reported; `MAX_OCCURRENCES` = 500 per plan.
- Files: content is verified with Pillow (JPEG/PNG/WebP only, ≤10 MiB, ≤10000 px per side, ≤40 MP); the stored content type comes from the detected format. Files live in the `uploads` volume under `<org>/<id>.<ext>` and are served only via `GET /files/{id}` after the same visibility checks as the request; attachments of INTERNAL notes are hidden from requesters. Every upload needs `client_command_id`; the file id is derived from it, so replays reuse the same file. Request bodies over 11 MiB are rejected with 413 before parsing. EXIF metadata is not stripped.
- Offline conflict (E2E-05): notes/files may carry `assignment_id`; if that assignment is no longer active the server returns 409 `assignment_changed` with the current assignment so the app can keep the draft and ask the technician.
- Live updates: `GET /events` is Server-Sent Events backed by polling the database every second (audit events + the user's notifications), so it works with several API workers and survives restarts, at the cost of ~1 s latency and one light query per connection per second. Streams end after `timeout` (default 300 s) with a `reconnect` event and stop with `session_expired` when the session is revoked/expired or membership is removed. Clients must re-fetch canonical state after reconnecting; `since` (max 1 h back) narrows the gap. Events carry only IDs/status, never note bodies.
- Request activity for requesters is filtered to customer-relevant actions and public notes. Security events without an organization (e.g. failed logins for unknown accounts) are stored but not shown in the organization audit timeline.
- Auth modes: `client: "web"` (default) sets an HttpOnly session cookie plus a readable `fixflow_csrf` cookie; the token is never in the response body. Cookie-authenticated POST/PUT/PATCH/DELETE require `X-CSRF-Token` (derived from the session token). `client: "mobile"` returns a bearer token and sets no cookies. CORS allows only `CORS_ORIGINS` (default `http://localhost:3000`, `http://127.0.0.1:3000`).
- Login throttling: 5 failed attempts per email or 30 per IP within 15 minutes → 429 with `Retry-After`; counted from `auth.login_failed` audit rows, so it works across workers. A successful login does not reset the window. Behind a reverse proxy the client IP depends on uvicorn `--proxy-headers` trust settings.
- Reports: ranges are local dates in the organization timezone (default last 30 days, max 366). Utilization = planned assignment minutes (scheduled/accepted/in progress/completed, clipped to the range) ÷ availability minutes minus time off, active technicians only; displayed percentage capped at 100 % (raw ratio also returned). Approved estimate totals are labelled as estimates, not revenue.
- Lifecycle commands accept an optional `Idempotency-Key` header (8–100 chars). Same key + same payload replays the stored response (`Idempotent-Replay: true`); a different payload returns 409 `idempotency_conflict`. Records live in `idempotency_records`, keyed per organization.
- Ineligible technician/appointment (skills, availability, time off, inactive, duration, past start) returns 422 `technician_not_eligible`/`invalid_appointment`; an overlap alone returns 409 `schedule_conflict` (also enforced by the DB `EXCLUDE` for races).
- Availability is checked in the organization timezone; an appointment must fit inside one availability interval of a single local day.
- A reopened request keeps its original `completed_at`, so its SLA outcome stays frozen at the first completion during rework.
- SLA state is derived from stored instants: `OVERDUE` when the reference time (completion/closure or now) is after `sla_due_at`, `AT_RISK` from `sla_at_risk_at` (25 % of budget left). `remaining_minutes` is business time, so it can be 0 outside business hours while the request is already overdue. While an estimate is awaiting approval, `sla_due_at` is cleared and `sla_consumed_minutes` holds the consumed budget.
- Seed timestamps are relative to the moment of the first seed run; re-running never changes existing rows, so relative dates drift as days pass. Use `scripts/reset-local.sh --yes` for a fresh demo.
- Seeded historical (closed/canceled) requests keep their SLA outcome, so several of them appear in the `OVERDUE` filter.
- Labor cost rounding: `labor_total = (minutes * rate_per_hour + 30) // 60` (half-up, tyiyn).

## Security / reliability risks

| Risk | Status | Verification |
|---|---|---|
| Brute-force on `/auth/login` | Mitigated: DB-backed throttling per email/IP (429), attempts audited | `tests/test_security.py::test_login_throttling` |
| CSRF on cookie sessions | Mitigated: SameSite=Lax + `X-CSRF-Token` bound to the session | `tests/test_security.py::test_web_login_uses_cookie_and_csrf` |
| Cross-tenant reference via forged IDs | Mitigated: composite `(organization_id, id)` foreign keys + API returns 404/422 | `tests/test_constraints.py::test_cross_tenant_reference_rejected`, `tests/test_requests.py::test_foreign_ids_rejected` |
| Double booking under concurrency | Mitigated at DB level: `EXCLUDE USING gist` on active assignments | `tests/test_constraints.py::test_exclude_rejects_overlap` |
| Negative stock under concurrency | Mitigated at DB level: `CHECK (quantity >= 0)` and conditional `UPDATE ... WHERE quantity >= :n` | `tests/test_constraints.py::test_inventory_never_negative` |
| Session token theft from logs/DB | Mitigated: only SHA-256 of the token is stored; tokens and passwords are never logged | `grep` logs after login; `user_sessions.token_hash` |

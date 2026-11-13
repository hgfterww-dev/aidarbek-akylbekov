# Known limitations

## Not implemented yet

- Web (`web/`) and Android (`mobile/`) are empty placeholders. The `web` compose service is behind the `web` profile until the Next.js app exists.
- Lifecycle transitions, assignment commands and candidate list, estimates API, material-usage commands, idempotent command handling, SLA pause/resume on estimate decisions, escalation job, maintenance generation, notes/files/notifications API, SSE, reports and audit timeline API.
- Business-hours and holiday management endpoints (the SLA calendar reads the tables; seed fills Mon–Fri 09:00–18:00).
- Request intake images (REQ-01) — upload endpoint comes with the files module.
- Requester ↔ property authorization: any active property/asset of the organization is accepted for a requester; there is no per-requester property assignment yet.
- Login rate limiting / lockout (SEC-03); CORS/CSRF configuration.

## Behaviour notes

- SLA state is derived from stored instants: `OVERDUE` when the reference time (completion/closure or now) is after `sla_due_at`, `AT_RISK` from `sla_at_risk_at` (25 % of budget left). `remaining_minutes` is business time, so it can be 0 outside business hours while the request is already overdue. While an estimate is awaiting approval, `sla_due_at` is cleared and `sla_consumed_minutes` holds the consumed budget.
- Seed timestamps are relative to the moment of the first seed run; re-running never changes existing rows, so relative dates drift as days pass. Use `scripts/reset-local.sh --yes` for a fresh demo.
- Seeded historical (closed/canceled) requests keep their SLA outcome, so several of them appear in the `OVERDUE` filter.
- Labor cost rounding: `labor_total = (minutes * rate_per_hour + 30) // 60` (half-up, tyiyn).

## Security / reliability risks

| Risk | Status | Verification |
|---|---|---|
| Brute-force on `/auth/login` | Open: failed attempts are audited (`auth.login_failed`), no rate limit yet | Repeated bad logins all return 401; check `audit_events` |
| Cross-tenant reference via forged IDs | Mitigated: composite `(organization_id, id)` foreign keys + API returns 404/422 | `tests/test_constraints.py::test_cross_tenant_reference_rejected`, `tests/test_requests.py::test_foreign_ids_rejected` |
| Double booking under concurrency | Mitigated at DB level: `EXCLUDE USING gist` on active assignments | `tests/test_constraints.py::test_exclude_rejects_overlap` |
| Negative stock under concurrency | Mitigated at DB level: `CHECK (quantity >= 0)` and conditional `UPDATE ... WHERE quantity >= :n` | `tests/test_constraints.py::test_inventory_never_negative` |
| Session token theft from logs/DB | Mitigated: only SHA-256 of the token is stored; tokens and passwords are never logged | `grep` logs after login; `user_sessions.token_hash` |

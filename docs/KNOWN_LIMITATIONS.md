# Known limitations

Status of the project skeleton module. Items here are not implemented yet.

- Seed data (SEED-01..04) and the `seed` command are not implemented; `scripts/reset-local.sh` recreates an empty migrated DB only.
- Web (`web/`) and Android (`mobile/`) are empty placeholders. The `web` compose service is behind the `web` profile until the Next.js app exists.
- Domain endpoints (requests, lifecycle, scheduling, estimates, inventory, idempotent commands, SLA, maintenance, files, notifications, SSE, reports) are not implemented; only the schema and constraints exist.
- No login rate limiting / lockout yet; failed attempts are only audited.

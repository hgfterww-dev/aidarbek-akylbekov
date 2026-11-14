# Android (mobile/) progress

## Plan
1. Scaffold Flutter app (Riverpod + drift + dio + image_picker); API base URL setting (default http://10.0.2.2:8000), cleartext only in debug/profile manifests.
2. Login (`client: "mobile"` bearer token), org selection (`POST /auth/organization`), session in drift; 401/403 -> explicit states, queue kept.
3. Jobs list/detail from `GET /requests` + `GET /requests/{id}` (+notes, activity), cached in drift per organization.
4. Offline queue: note + photos with stable UUIDs; replay = upload files (`kind=NOTE`, `client_command_id`, `assignment_id`) then `POST /notes` with `attachment_ids`.
5. Conflicts: 409 `assignment_changed` / 403 / 404 -> draft kept as conflict until user discards.
6. Online actions via `Idempotency-Key`: accept/decline/start/block/unblock/complete (+COMPLETION photo), materials.
7. Notifications inbox, availability, profile/sign-out, all explicit states. Tests (QA-03), verify-all.sh.

## Status
- Done (code + unit/widget tests): 1-7. APK: `mobile/build/app/outputs/flutter-apk/app-debug.apk`.
- In progress: manual emulator check against the live backend (E2E-04/05).

## Decisions
- Every note goes through the drift queue (also online) so there is one code path; online it is replayed immediately.
- Note replay: photos first (`POST /requests/{id}/files`, kind NOTE, photo UUID as `client_command_id`, `assignment_id`), stored file id kept in drift, then `POST /notes` with note UUID + `attachment_ids` + `assignment_id`. Max 5 photos (server `attachment_ids` limit).
- Notes require an active assignment in the cache, so the server can always detect a stale assignment (409 `assignment_changed`).
- Conflict = 403/404/409; failed = other 4xx (e.g. 422); network/5xx/429/401 keep the draft pending. Conflicts/failures are never auto-retried; Retry/Discard are explicit.
- Online detection: `GET /health/live` every 10 s + any network error; Settings "Simulate offline" blocks all calls (SEED-06 aid).
- Lifecycle commands send a fresh `Idempotency-Key` per tap; completion keeps one key and per-photo command IDs for the whole screen so retries reuse them; materials reuse the key until item/quantity change.
- Job cache keyed by organization; sign-out and org switch clear cached jobs, queue is kept and filtered by user+organization.
- Times shown in the organization IANA zone (`timezone` package).
- Release manifest has no cleartext; debug/profile allow it for the local backend.
- Riverpod 3 automatic provider retry disabled (`retry: (_, _) => null`) so errors are shown, not hidden.

## Contract issues found

## Known problems

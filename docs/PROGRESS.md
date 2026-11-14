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
- Verified on emulator (Medium_Phone_API_37, debug APK, live compose backend): login error state, jobs list/detail, airplane mode -> offline banner + disabled actions, note + camera photo queued offline, force-stop + relaunch -> draft still "Pending sync" with photo, airplane off -> auto replay, server has exactly 1 note with 1 attachment. Inbox and profile/availability render live data.
- `test/live_backend_test.dart` (opt-in, `FIXFLOW_API=http://localhost:8000`): real HTTP replay with a dropped response -> one note + one file; dispatcher unassign/assign -> 409 `assignment_changed` -> draft kept as conflict. Passed.
- Next: nothing mandatory left; see KNOWN_LIMITATIONS.md (Android section).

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
- None blocking; backend/web untouched.
- Observation: `GET /technicians` returns all technicians (skills + availability) to a technician; the app filters to its own `user_id`.
- Fixed: ASSET-04/05 were missing. Added `GET /assets/{id}/history` (staff; technicians only for assets of their jobs; requesters 403), web page `/assets/{id}` (linked from properties and request detail), Android job detail section (cached offline).
- Observation: a note that conflicts after its photos were uploaded leaves those NOTE uploads unattached on the server (not visible as notes).

## Known problems
- Installing NDK 28.2.13676358 was required for `flutter build apk` (done via sdkmanager).

## Spec completion pass (after mobile)
- Web: ESLint (flat config, next core-web-vitals + TS), `typecheck`, `test:ci` (bun test + happy-dom + Testing Library, 6 tests for QA-02); fixed 2 lint errors (setState in effect, Date.now in render).
- `scripts/verify-all.sh` now runs exactly the QA-05 commands for all three components; full run exit 0.
- `scripts/smoke.sh` -> `scripts/smoke.py`: real HTTP lifecycle + 401/404/409 checks (QA-08); `up.sh` does only health, `reset-local.sh` seeds before smoke.
- Docs added: README.md, docs/ARCHITECTURE.md, docs/API.md, docs/VERIFICATION.md, docs/AI_USAGE.md; trade-offs in PRODUCT_DECISIONS.md.
- Left for the author: YouTube demo video + link in README, submission branch/PR (SUBMIT/DEL items).

## Bug pass
- Android: server photo thumbnails cached a load error forever (offline open) -> provider is now autoDispose, reloads when reopened online.
- Android: per-job drift stream providers were never disposed -> autoDispose.
- Android: a job reassigned away stayed in the list as active until the next full sync -> a 404 on job refresh deletes the cached copy.
- Web: two lint findings fixed earlier (setState in effect, impure Date.now in render).

## Spec audit pass 2
- Fixed: REQ-04/E2E-11 web request list had no property or date filters -> added (organization-timezone day bounds, inclusive end).
- Fixed: REQ-03 web had no way to link duplicates -> "Link duplicate" action for staff (by request number, optional reason).
- Fixed: SEED-06 had no concurrency simulation -> `scripts/simulate-concurrency.sh`.
- Done: ASSET-03 requester <-> property access: table `property_access` (migration 0006 backfills access to properties of existing requests), enforced on request creation (422 `property_not_allowed`) and on property/asset reads for requesters; staff manage it via `GET/PUT /properties/{id}/requesters` and the "Requester access" dialog. Seed: every requester gets all but the last property of their org plus the properties of their seeded requests (req2.bfs lacks one).
- Done: Russian UI on web and Android (dictionaries `web/src/lib/ru.ts`, `mobile/lib/domain/ru.dart`; coverage checked by script: all wrapped strings have translations). Found and fixed on the way: Android `DateFormat(..., 'en')` crashed without English locale data.
- Next: demo video + README link, submission.

## Final pass (2026-11-14)
- Fixed: Android sign-out, organization switch and profile refresh threw Riverpod `CircularDependencyError` (AuthNotifier read apiProvider) -> shared `buildApi`, regression test `mobile/test/auth_test.dart`.
- Android: indigo theme matching the web, dark theme, adaptive "F" launcher icon (replaces the Flutter default).
- Demo video recorded from a scripted run on a clean database (see docs/VERIFICATION.md); README lists its chapters.
- Demo video published (Unlisted): https://youtu.be/MbXjV4sVCoA, linked at the top of README.md.
- Left: submission branch/PR in the shared repository (Sunday 16:00-18:00).

# Verification

Environment: Windows 11, Docker 29.9 / Compose v5.7, uv 0.13.8 (Python 3.13), Bun 1.4.4, Flutter 3.50.0
(Dart 3.14), Android SDK 37 + NDK 28.2, emulator `Medium_Phone_API_37.0`. Date of the run: 2026-11-14.

## Fresh start, seed, restart

| Command | Result |
|---|---|
| `sh scripts/reset-local.sh --yes` | Volumes removed, db + backend built and healthy, migrations applied on start, `Seed complete: 480 new rows`, smoke passed. Wall time 22 s. |
| `docker compose up -d --build --wait` | db, backend, web all `Healthy`; `GET http://localhost:3000/login` → 200. |
| `sh scripts/seed.sh` (second run) | `Seed complete: 0 new rows` — no duplicates. |
| `docker compose restart` then `up --wait` | Counts before/after identical: 54 requests, 27 evidence files, 114 audit events (`psql` on the `db` service). |

## Smoke test (`sh scripts/smoke.sh`)

Real HTTP against the running seeded API (script runs inside the backend container):

```
ok  health live/ready
ok  401 without a session, error body {code, message, details}
ok  requester created request #54 (SUBMITTED)
ok  other organization gets 404 for the request
ok  dispatcher triaged and assigned; identical replay ok, changed payload -> 409 idempotency_conflict
ok  technician accepted; second accept -> 409 invalid_transition
ok  technician started, uploaded a completion image and completed
ok  requester closed the request
SMOKE PASSED
```

## Concurrency simulation (`sh scripts/simulate-concurrency.sh`, SEED-06)

```
ok  overlapping assignments in parallel -> 200 + 409 schedule_conflict
ok  two parallel consumptions of 2 from stock 3 -> 201 + 409 insufficient_stock, stock 1
ok  five parallel deliveries of one note command -> one note
CONCURRENCY SIMULATION PASSED
```

Run twice in a row; both passed (each run creates its own requests and inventory item).

## Automated checks (`./scripts/verify-all.sh`, exit 0)

| Component | Commands | Result |
|---|---|---|
| Backend | `uv sync --frozen`, `ruff check .`, `ruff format --check .`, `ty check .`, `pytest -q` | All passed; **82 tests passed** (1 deprecation warning from `starlette.testclient`). Tests run against `fixflow_test` via `TEST_DATABASE_URL`. |
| Web | `bun install --frozen-lockfile`, `bun run lint` (ESLint, next core-web-vitals + TypeScript), `bun run typecheck` (`tsc --noEmit`, strict), `bun run test:ci`, `bun run build` | All passed; **8 tests** in 6 files; production build succeeded. |
| Mobile | `flutter pub get`, `dart format --set-exit-if-changed lib test`, `flutter analyze`, `flutter test`, `flutter build apk --debug` | All passed; **6 tests passed, 1 skipped** (live backend test, opt-in); APK built at `mobile/build/app/outputs/flutter-apk/app-debug.apk`. |

Last full run: 2026-11-14 evening, after the sign-out fix (`mobile/test/auth_test.dart`), exit 0 — backend 82 passed,
web 8 pass / 0 fail + production build, mobile analyze clean, 6 passed / 1 skipped, APK built.

What the tests cover:

- **Backend (QA-01):** lifecycle permissions, organization isolation per resource, estimate versions and decision
  races, schedule overlap and concurrent assignment, idempotent replay and key mismatch, inventory concurrency,
  business-hour/holiday SLA, maintenance deduplication, protected file downloads, security (throttling, CSRF),
  asset history (open work, last service, materials, attachments, next maintenance, role/tenant access).
- **Web (QA-02):** required-field validation with no request sent + server 422 field errors shown inline and a
  valid submit; list filters/search (status, text, property, created date range in the organization timezone) read from the URL and sent to the server, filter change updates the URL;
  unauthenticated visitor redirected to `/login` with no content, requester gets requester navigation only;
  marking a notification read refetches from the server and the unread count/button update; the asset history
  page shows open work, last service, next maintenance and service entries with materials; switching to Russian
  translates labels and validation messages.
  A test was confirmed to fail when the category required-check was removed from the form.
- **Mobile (QA-03):** assignment presentation (widget test: address, property, asset, category, priority,
  appointment in organization time, SLA, estimate, server-allowed actions disabled offline, queued note shown
  "Pending sync"); queue persistence across a reopened drift database (photos copied out of the picker cache);
  idempotent replay with a lost response → one note, one file per photo, same command IDs; 409
  `assignment_changed` → draft kept as conflict until discarded; the job detail renders in Russian (labels, statuses,
  Russian date format) after switching the language.

## Cross-component / Android

| Scenario | How | Result |
|---|---|---|
| APK install + connect to fresh backend | `adb install -r app-debug.apk` on the emulator, default URL `http://10.0.2.2:8000`, sign in as `tech1.bfs` | Jobs list loaded from the live API (5 active jobs); wrong password shows `invalid_credentials`. |
| E2E-04 offline note | Open job #21 online → `adb shell cmd connectivity airplane-mode enable` → offline banner, actions disabled → note + camera photo saved "Pending sync" → `am force-stop` + relaunch → draft and photo still in the Sync tab → airplane mode off | Queue sent automatically; server has **exactly 1 note with 1 attachment** for that `client_command_id` (checked via `GET /requests/{id}/notes` as dispatcher). |
| E2E-05 offline conflict | `FIXFLOW_API=http://localhost:8000 flutter test test/live_backend_test.dart` — queue a note under the current assignment, dispatcher unassigns and re-assigns, replay | Server answers 409 `assignment_changed`; draft kept as conflict, no note published. Same test also replays a note after a dropped response → one note + one file. |
| Inbox / profile | Emulator screens | Notifications with unread count; availability and skills from `/technicians`. |
| Web ↔ backend | Manual in Chrome (login, organization switch, queue, assignment with slot suggestions, schedule, maintenance) | Works; see KNOWN_LIMITATIONS for what is not automated. |

## Demo video run (2026-11-14, clean database)

The demo video was recorded from one scripted run against a freshly reset stack (`reset-local.sh --yes`):
the browser was driven by Playwright in Chrome, the emulator by `adb` (taps, airplane mode, `am force-stop`), and
both screens were recorded at the same time.

| Step | Observed |
|---|---|
| Requester submits an empty form, then a High-priority request with photo | Inline errors; request #55 created, SLA due in 8 business hours. |
| Dispatcher triage → Assign → Suggest slots | First suggestion is tech1 in the requester's preferred window (⭐); assignment saved, status Scheduled. |
| Technician: inbox → accept → start → airplane mode → note + camera photo → force-stop → relaunch → airplane off | Actions disabled offline, draft "Pending sync" survives the restart, queue sent automatically ("1 queued note(s) sent"). |
| Dispatcher's request page left open | The note appeared without a reload (SSE). |
| Technician offline note on #16, dispatcher unassigns #16, reconnect | Sync conflict `assignment_changed`, draft kept with Retry/Discard, nothing published. |
| Complete #55 with report + photo, requester closes | Completed → Closed. |
| Dashboard open while the technician completes #20 | Open requests 26 → 25, completed in range 11 → 12 without a reload. |

## Remaining failures

None in the checks above. Known gaps are listed in `docs/KNOWN_LIMITATIONS.md`.

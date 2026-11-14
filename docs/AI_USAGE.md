# AI usage

## Tools

- **Claude Code** (Anthropic, Claude Opus models) in the terminal: read the specification, generated and edited
  code for backend, web and the Flutter app, wrote tests, scripts and documentation drafts, and ran local commands
  (Docker Compose, uv, bun, flutter, adb).
- Claude Code also scripted the demo-video recording (Playwright driving Chrome, `adb` driving the Android emulator,
  ffmpeg for the cut and on-screen captions). Everything shown is a real recording of the running system; terminal
  segments are the real captured output of `docker compose`, `verify-all.sh` and `simulate-concurrency.sh`, re-drawn
  as a terminal. The narration is recorded by the author. The Android launcher icon was drawn by a script
  (vector + Pillow), not taken from a stock asset.
- No other code assistants or generated assets.

## How the output was verified

- **Contract first.** Mobile and web code was written against the running backend's `/api/v1/openapi.json` and the
  router/schema code in `backend/app`, not from memory; mismatches were fixed in the client.
- **Automated checks** for every component (`scripts/verify-all.sh`): ruff, ty and pytest against a real
  PostgreSQL test database; ESLint, `tsc --noEmit`, bun tests and `next build`; `dart format`, `flutter analyze`,
  `flutter test` and `flutter build apk --debug`. Results are recorded in `docs/VERIFICATION.md`.
- **Tests fail on purpose.** Tests assert concrete outcomes (status codes, row counts, stored payloads, rendered
  text). Some were checked by temporarily breaking the code (e.g. removing a required-field check in the request
  form makes the web validation test fail).
- **Real-system checks.** `scripts/smoke.sh` drives a full lifecycle plus expected 401/404/409 failures over HTTP.
  The Android offline scenario was run on an emulator against the live stack (airplane mode, process kill, reconnect)
  and the server state was inspected to confirm exactly one note and one attachment. `mobile/test/live_backend_test.dart`
  repeats the replay and reassignment conflict against the real API.
- **Human review.** Generated code was read before committing; a short list of project invariants given to the
  assistant (tenant filter, money in tyiyn, DB-level constraints, idempotency in the DB, error format) was checked in
  review.

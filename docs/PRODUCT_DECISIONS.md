# Product decisions

## WEB-09 workflow improvement: "Suggest slots" in the assignment dialog

**Problem.** To schedule a job a dispatcher had to guess a time window, check the candidate list, see conflicts or
missing availability, and try again. With several technicians, weekly availability, time off and existing jobs this
trial-and-error was the slowest part of triage — and the collision case (requester's preferred window already taken)
is common.

**Decision.** The assignment dialog has a **✨ Suggest slots** button. The backend endpoint
`GET /api/v1/requests/{id}/suggestions?days=14&limit=6` searches the next N days for the earliest free slots of every
*eligible* technician (all required category skills, active), using the category's default duration, the
technician's weekly availability in the organization timezone, time off and active assignments. It returns at most
one slot per technician per day; slots that fit inside the requester's preferred visit window are listed first and
marked ⭐. Clicking a suggestion fills technician, start and end; the normal assign command (with the DB
`EXCLUDE` constraint and 409 on races) still validates the choice, so suggestions never bypass server rules.

**Usage.** Request detail → *Assign technician* (or *Reschedule*) → *Suggest slots* → click a slot → *Assign*.

**Trade-offs.** Slots are aligned to 30-minute steps and the search is per request (no global optimisation). It
reads current data, so a slot can be taken between suggestion and assignment — the assign call then returns 409 and
the dispatcher can ask for new suggestions.

## Other decisions

- **Web data flow.** All organization data is fetched in client components through TanStack Query via a same-origin
  `/api/v1` rewrite, so the Next.js server never renders or caches tenant data (WEB-07). Login, logout and
  organization switching drop every cached query except the session itself.
- **Live updates.** The web app subscribes to `/api/v1/events` (SSE) and invalidates the affected queries; after a
  reconnect it refetches everything (WEB-08, API-06). The sidebar shows the live-update state.
- **Money input.** Prices are typed in KGS with two decimals and converted to integer tyiyn before sending.
- **Accessibility.** Status, priority and SLA badges always carry text and an icon in addition to color; charts have
  a data-table alternative; dialogs use the native `<dialog>` element for focus handling.
- **Android offline model.** Only notes with photos are queued offline; every note goes through the local queue
  even online, so there is one code path that is exercised all the time. Status changes, completion and material
  usage stay online-only because they depend on current server state (assignment, estimate, stock).

- **Localization.** English text is the translation key (`t()` on web, `tr()` on Android) with a Russian dictionary;
  a missing key falls back to English, so the UI is never blank. The language lives in the browser/device (web:
  localStorage; Android: SQLite settings) and switching remounts the UI tree. Status/role enums and static server error
  messages are translated on the client, so the API stays language-neutral (`code` is the stable identifier).

## Design and engineering trade-offs

1. **SSE backed by database polling instead of WebSocket + pub/sub.** One light query per connection per second,
   ~1 s latency. In exchange it needs no broker, works with several API workers and survives restarts; clients
   refetch canonical state after reconnecting, so a missed event is never data loss.
2. **Correctness in PostgreSQL, not in application locks.** Overlaps (`EXCLUDE`), stock (`CHECK` + conditional
   `UPDATE`), transitions (compare-and-set), idempotency and maintenance occurrences (unique keys) are enforced by
   the database. Error messages are less specific when a race hits a constraint (generic 409 code from the
   constraint), but no worker count or retry pattern can break an invariant.
3. **Cookie sessions for web, bearer tokens for mobile, both as opaque DB-backed sessions.** Revocation and
   expiry are immediate and auditable (only a SHA-256 of the token is stored), at the cost of one session lookup
   per request; JWTs would avoid the lookup but could not be revoked without extra state.
4. **Client-side rendering of tenant data on the web.** The Next.js server never renders organization data, which
   removes a whole class of cross-tenant cache leaks (WEB-07) but gives up server-rendered first paint for
   authenticated pages.
5. **Stale offline notes are rejected, not re-targeted.** A note written under an assignment that is no longer
   active returns 409 `assignment_changed` and stays on the phone as a conflict. Technicians sometimes have to copy
   and discard a draft manually, but a note is never published to a job the author no longer owns.

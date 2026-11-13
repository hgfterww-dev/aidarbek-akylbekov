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

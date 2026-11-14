# FixFlow API

Base URL: `http://localhost:8000/api/v1`. OpenAPI JSON: `/api/v1/openapi.json`, interactive docs: `/api/v1/docs`.

## Conventions

- **Auth.** `POST /auth/login` with `client: "web"` sets an HttpOnly session cookie plus a readable `fixflow_csrf`
  cookie (send it back as `X-CSRF-Token` on POST/PUT/PATCH/DELETE). `client: "mobile"` returns a bearer `token`
  instead (`Authorization: Bearer <token>`). Sessions expire (`SESSION_TTL_MINUTES`, default 12 h) and can be revoked.
- **Organization.** Every protected call runs in the session's selected organization. With one membership it is
  selected at login; otherwise call `POST /auth/organization`. Records of another organization answer **404**.
- **Errors.** Always `{"code": "...", "message": "...", "details": ...}` with 400/401/403/404/409/413/415/422/429.
- **Money** is integer tyiyn (`150000` = 1 500.00 KGS). **Time** is ISO 8601 UTC; local display uses the
  organization's IANA `timezone`.
- **Pagination.** `page` (≥1) and `page_size` (1–100, default 20); responses are `{items, total, page, page_size}`.
- **Idempotency.** Lifecycle/assignment/estimate-decision/maintenance commands accept an `Idempotency-Key` header
  (8–100 chars `[A-Za-z0-9._:-]`). Notes, file uploads and material usage *require* `client_command_id` in the body.
  Same key + same payload → stored response is replayed (`Idempotent-Replay: true`); same key + different payload →
  **409 `idempotency_conflict`**. Keys are stored per organization in PostgreSQL (`idempotency_records`), so they
  survive restarts and work across workers.

## Endpoint overview

| Area | Endpoints |
|---|---|
| Health | `GET /health/live`, `GET /health/ready` (503 when PostgreSQL is down) |
| Auth / memberships | `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `POST /auth/organization` |
| Organizations / staff | `GET /organizations/current`, `GET/PATCH /organizations/current/settings`, `GET /staff`, `POST /staff`, `PATCH /staff/{user_id}` |
| Business time | `GET/PUT /business-hours`, `GET/POST /holidays`, `DELETE /holidays/{id}` |
| Technicians / availability | `GET /technicians`, `PATCH /technicians/{id}` (skills, weekly availability), `GET/POST /technicians/{id}/time-off` |
| Categories / skills | `GET/POST /categories`, `PATCH /categories/{id}` |
| Properties / assets | `GET/POST /properties`, `GET/PATCH /properties/{id}`, `GET/PUT /properties/{id}/requesters` (which requesters may file requests there), `GET/POST /assets`, `GET/PATCH /assets/{id}`, `GET /assets/{id}/history` (service history, open work, last service, next maintenance) |
| Requests | `GET /requests` (search `q`, filters `status`, `priority`, `category_id`, `property_id`, `technician_id`, `sla_state`, `created_from/to`, `sort`), `POST /requests`, `GET /requests/{id}` (includes `allowed_actions`) |
| Lifecycle | `POST /requests/{id}/{triage,assign,reschedule,unassign,accept,decline,start,block,unblock,complete,close,reopen,cancel,priority,category,duplicate}` |
| Scheduling | `GET /requests/{id}/candidates`, `GET /requests/{id}/suggestions`, `GET /schedule?from=&to=` |
| Estimates | `GET/POST /requests/{id}/estimates`, `GET/PUT /estimates/{id}`, `POST /estimates/{id}/{submit,withdraw,approve,reject}` |
| Inventory / usage | `GET/POST /inventory`, `GET/PATCH /inventory/{id}`, `POST /inventory/{id}/stock-additions`, `GET/POST /requests/{id}/materials` |
| Maintenance / SLA | `GET/POST /maintenance-plans`, `GET/PATCH /maintenance-plans/{id}`, `POST /maintenance-plans/generate`, `POST /sla/escalations/run`, `GET /sla/summary` |
| Notes / files | `GET/POST /requests/{id}/notes`, `GET/POST /requests/{id}/files`, `GET /files/{id}` (authorized download) |
| Activity / feedback | `GET /requests/{id}/activity`, `GET/POST /requests/{id}/feedback` |
| Notifications / live | `GET /notifications`, `GET /notifications/unread-count`, `POST /notifications/{id}/read`, `POST /notifications/read-all`, `GET /events` (SSE) |
| Reports | `GET /reports/dashboard`, `GET /reports/daily`, `GET /reports/distribution` |
| Audit | `GET /audit-events` (admin) |

## Example flows

All accounts below are disposable seed data (password `FixFlow-demo-2026`).

### Authentication

```http
POST /api/v1/auth/login
Content-Type: application/json

{"email": "tech1.bfs@demo.fixflow.test", "password": "FixFlow-demo-2026", "client": "mobile"}
```

```json
{
  "user": {"id": "d0344c97-…", "email": "tech1.bfs@demo.fixflow.test", "full_name": "Azamat Plumber"},
  "memberships": [{"organization_id": "0749ebce-…", "organization_name": "Bishkek Facility Services",
                   "timezone": "Asia/Bishkek", "role": "TECHNICIAN"}],
  "current_organization_id": "0749ebce-…",
  "current_role": "TECHNICIAN",
  "session_expires_at": "2026-11-15T04:27:09Z",
  "token": "<bearer token>",
  "csrf_token": null
}
```

A user with several memberships (`dual@demo.fixflow.test`) gets `current_organization_id: null` and must choose:

```http
POST /api/v1/auth/organization
Authorization: Bearer <token>

{"organization_id": "0749ebce-…"}
```

### Request creation (requester)

```http
POST /api/v1/requests
Authorization: Bearer <requester token>

{"title": "Leaking pipe in the basement", "description": "Water is dripping from the main pipe near the boiler.",
 "category_id": "<Plumbing id>", "property_id": "<property id>", "asset_id": null, "priority": "HIGH"}
```

`201` with the request detail (`status: "SUBMITTED"`, `sla.due_at` computed in business time). A requester can
use only properties a dispatcher/admin granted them (`PUT /properties/{id}/requesters`); others answer
`422 property_not_allowed`, and `GET /properties`/`/assets` list only granted ones for requesters. Intake images:
`POST /requests/{id}/files` (multipart: `file`, `kind=INTAKE`, `client_command_id`).

### Assignment (dispatcher)

```http
POST /api/v1/requests/{id}/triage
POST /api/v1/requests/{id}/assign
Idempotency-Key: assign-7f3c2c8e-1d1a-4c37-9d63-2c1e5f8a9b10

{"technician_id": "<technician id>", "start_at": "2026-11-16T04:00:00Z", "end_at": "2026-11-16T05:30:00Z"}
```

`GET /requests/{id}/suggestions` returns free eligible slots; `GET /requests/{id}/candidates?start_at=&end_at=`
explains eligibility per technician.

### Conflict responses

Overlapping appointment for the same technician (also enforced by a PostgreSQL `EXCLUDE` constraint for races):

```json
HTTP/1.1 409 Conflict
{"code": "schedule_conflict", "message": "Technician already has an overlapping assignment",
 "details": {"conflicting_request_ids": ["f0056ffa-…"]}}
```

Invalid transition (e.g. accepting twice):

```json
HTTP/1.1 409 Conflict
{"code": "invalid_transition", "message": "Cannot move request from ACCEPTED to ACCEPTED",
 "details": {"from": "ACCEPTED", "to": "ACCEPTED", "allowed_from": ["SCHEDULED"]}}
```

Other 409 codes: `insufficient_stock`, `estimate_not_approved`, `idempotency_conflict`, `assignment_changed`,
`invalid_state`, `estimate_version_mismatch`.

### Offline replay (Android)

The app queues a note with photos while offline. Each photo and the note get a client UUID once, stored in SQLite.
On reconnect it replays in order, reusing the same IDs on every attempt:

```http
POST /api/v1/requests/{id}/files
Authorization: Bearer <technician token>
Content-Type: multipart/form-data

file=<jpeg>; kind=NOTE; client_command_id=3b8f…-photo-uuid; assignment_id=<assignment the note was written under>
```

```http
POST /api/v1/requests/{id}/notes
Authorization: Bearer <technician token>

{"client_command_id": "4e72a1ba-c611-4341-9dd3-05e0553511e7", "body": "Joint resealed, no leak",
 "visibility": "INTERNAL", "attachment_ids": ["<file id from the upload>"], "assignment_id": "<same assignment>"}
```

If the first response was lost, the identical retry returns the stored `201` body with `Idempotent-Replay: true`;
the server still has one note and one file. If the job was reassigned meanwhile, the server refuses to publish the
stale note:

```json
HTTP/1.1 409 Conflict
{"code": "assignment_changed", "message": "The job was reassigned or unassigned since this was written",
 "details": {"your_assignment_id": "…", "assignment_status": "UNASSIGNED", "current_assignment_id": "…"}}
```

The app keeps the draft, marks it **Sync conflict** with that reason and deletes it only when the technician presses
**Discard**.

### Material usage

```http
POST /api/v1/requests/{id}/materials
{"client_command_id": "mat-5f2d…", "item_id": "<item id>", "quantity": 2}
```

`201` with `unit_price_snapshot`, `total` and `remaining_stock`; a replay never decrements stock twice;
not enough stock → `409 insufficient_stock`.

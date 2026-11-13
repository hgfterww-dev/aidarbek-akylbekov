FIXFLOW
Field Service Operations Platform
Product Requirements & Delivery Specification
Project: FixFlow | Version: 2.0 | Issued: 12 November 2026
Implementation period: Thursday, 12 November 2026, 18:00 to Sunday, 15 November 2026, 18:00
Repository access begins: Sunday, 15 November 2026, 16:00
Submission closes: Sunday, 15 November 2026, 18:00
All times: Asia/Bishkek (UTC+06:00)
1. Product overview
PROD-01. Develop FixFlow, a multi-organization service operations platform for building maintenance, equipment
repairs, and on-site field work. One product must serve requests created by customers, work coordinated by
dispatchers, and jobs executed by technicians.
PROD-02. Deliver three connected components: a Python backend with PostgreSQL persistence, a Next.js web
application, and a Flutter Android application. They must use the same live domain records. No part may substitute
static fake data for required persisted workflows.
PROD-03. The product must support independent service organizations that cannot access one another's
customers, staff, assets, requests, attachments, financial records, notifications, or analytics.
PROD-04. Product design, navigation structure, interaction patterns, typography, component system, and other
unspecified user-experience details are implementation decisions. Interfaces must be complete, consistent, usable,
and responsive.
PROD-05. The system must run locally without paid services, external production credentials, proprietary APIs, or
physical IoT devices. Authentication, email delivery, payments, SMS, mapping, and file storage must not require a
commercial third-party account for the required scenarios.
2. Users, roles, and organization boundaries
ROLE-01. Support the following organization-scoped roles:
Role Web Android Responsibilities
Requester Required Not required
Submit and track own
requests, review
estimates, inspect
completion evidence,
confirm closure,
provide feedback
Dispatcher Required Not required
Triage, schedule,
assign, reassign,
manage work queues,
monitor SLAs and
incidents
Organization Admin Required Not required All dispatcher
functions, staff and
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 2
Role Web Android Responsibilities
catalog management,
organization policies,
reporting, audit access
Technician Optional Required
Receive assignments,
accept/decline, track
work, add
notes/evidence,
consume materials,
complete jobs
ROLE-02. One person may have an account in more than one organization. Every request must operate within one
explicitly selected organization membership. A role in Organization A grants no permission in Organization B.
ROLE-03. A requester can view and update only their own requests, estimates, messages, and feedback in the
selected organization. Dispatcher and admin can see all operational records in their organization. A technician can
see assigned work, the associated service address and asset details, and only the customer data required to
perform that job.
ROLE-04. All role checks, organization checks, resource ownership checks, and allowed state transitions must be
enforced by the backend. UI hiding is additional presentation behavior, not authorization.
ROLE-05. Deactivated users cannot create new sessions or perform protected actions. Deactivating a technician
prevents new assignments, while preserving prior job history, identity attribution, and audit entries.
3. Required technology and execution environment
TECH-01. Backend: Python 3.13 or newer; FastAPI; SQLAlchemy 2.x; PostgreSQL; Alembic migrations; Pydantic or
equivalent typed schemas; uv for Python environment and dependency management.
TECH-02. Web: Next.js 16.x stable; React; TypeScript in strict mode; Bun for dependency installation and package
scripts. A lockfile must be committed. Use a stable, documented TypeScript release compatible with the selected
Next.js release and build process.
TECH-03. Android: Flutter stable and Dart; Android APK output. Use one coherent, documented state-management
approach and a persistent local data store for required offline behavior.
TECH-04. Run PostgreSQL, API, and web app through a single compose.yaml at the participant project root. Required
Compose service names are db, backend, and web. Bind API to host port 8000 and web to 3000 by default; allow
environment overrides if needed.
TECH-05. Use uv.lock, bun.lock, and pubspec.lock (or the lockfile format produced by the installed compatible tool
version), environment templates, repeatable database migrations, deterministic seed data, and copyable setup
commands. Do not commit .env files containing secrets.
TECH-06. Database migrations must be versioned and executable automatically during documented setup. Schema
recreation must not be necessary for routine upgrades. A database restart must preserve records.
TECH-07. Include liveness and database-backed readiness endpoints. Container startup must handle readiness
and recovery without requiring arbitrary manual sleeps.
TECH-08. Existing open-source libraries and UI kits may be used under their licenses. The system architecture,
code integration, product behavior, and technical decisions must form a coherent individual implementation.
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 3
4. Data and domain model
DATA-01. Persist at least the following entities or equivalent normalized representations: Organization,
OrganizationMembership, User, TechnicianProfile, TechnicianSkill, TechnicianAvailability, Property, Asset,
AssetServiceHistory, ServiceCategory, ServiceRequest, Assignment, Estimate, EstimateLine, InventoryItem,
MaterialUsage, MaintenancePlan, WorkNote, EvidenceFile, Notification, Feedback, and AuditEvent.
DATA-02. Every tenant-owned record must identify its owning organization. Referential relationships must not
connect records from different organizations. Preserve stable database identifiers, created/updated timestamps,
relevant actor IDs, and state change histories.
DATA-03. Use UTC instants for persisted timestamps and convert for display using the organization's configured
IANA timezone. Default seed organization timezone is Asia/Bishkek. Preserve scheduling timezone context for
future events.
DATA-04. Monetary amounts use integer minor units in Kyrgyz som (1 KGS = 100 tyiyn). Currency is KGS. Financial
rounding must be deterministic. Do not store monetary amounts in binary floating point.
DATA-05. Use explicit database constraints and transactions to protect domain invariants. Do not rely only on
client-side checks for uniqueness, eligibility, nonnegative inventory, status correctness, or cross-tenant references.
DATA-06. Deletions of users, categories, assets, inventory items, and organizations must not destroy audit history
or leave references invalid. Soft deletion or deactivation is acceptable where historical records must be preserved.
5. Identity and access management
AUTH-01. Implement sign-in and sign-out for all four roles. Seeded account credentials are sufficient. Selfregistration, external identity providers, and email-based password recovery are not required.
AUTH-02. Store passwords using a contemporary password hashing algorithm intended for password storage.
Implement expiring sessions or expiring access tokens. Reject invalid, expired, revoked, or missing credentials.
AUTH-03. Organization switching must be explicit when a user has multiple memberships. The selected
organization must be verified against membership on every protected request. Switching organization must not
expose cached data from the previous organization.
AUTH-04. Provide a current user / current membership endpoint. Session expiration and forbidden responses
must produce clear web/mobile states; avoid silent data loss on mobile.
AUTH-05. Record security-relevant events including failed authentication attempts, account deactivation, role
changes, and session revocation. Do not log passwords, complete access tokens, or secret configuration.
6. Organization administration
ORG-01. An organization admin must be able to manage basic organization settings, business hours, timezone,
service categories, technician profiles, technician skills, and staff activation state.
ORG-02. Business hours are a set of opening intervals per weekday. Support at least one interval per day and
closed days. Allow an admin to mark specific dates as holidays, during which SLA business time does not advance.
ORG-03. A service category has a name, description, required technician skills, default estimated duration, and
enabled/disabled state. A disabled category must remain visible on historical work and cannot be used for new
requests.
ORG-04. Staff management must allow assignment of organization roles but must never permit an organization
admin to elevate themselves or others to a platform-wide role. There is no platform-wide admin role in the required
product.
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 4
ORG-05. Show administrative changes in an immutable, organization-scoped audit timeline with actor, timestamp,
action, target, and relevant before/after fields excluding secrets.
7. Properties and equipment assets
ASSET-01. Dispatchers/admins must create and manage service properties with a name, textual address, optional
contact instructions, and organization ownership.
ASSET-02. Each property may contain multiple assets. An asset has an identifying code unique within its
organization, name, category/type, optional serial number, installation date, status (ACTIVE, OUT_OF_SERVICE, RETIRED),
and notes.
ASSET-03. A requester must be able to associate a new request with a property and optionally an asset they are
authorized to use. Unauthorized property or asset IDs must be rejected, not silently accepted.
ASSET-04. Display asset history: previous requests, technicians, service dates, outcomes, material usage, and
attachments. Retiring an asset must preserve its historical records and prevent creation of new maintenance plans
for it.
ASSET-05. Asset detail pages must show current open work, last completed service, and next scheduled
preventive maintenance if one exists.
8. Service request intake and management
REQ-01. A requester must create a request with title, detailed description, category, property, optional asset,
requested priority (LOW, NORMAL, HIGH), optional preferred visit interval, and up to three intake images.
REQ-02. Require a title of 5-120 characters and description of 20-3,000 characters. Validate every required field on
both web and server. Server validation is authoritative.
REQ-03. A dispatcher must be able to review request details, change category or priority with a reason, identify
duplicates, and record triage notes. Duplicate detection may be manual but must retain a link to the related request.
REQ-04. Request lists must support server-side pagination, search by request ID/title/address, filters by
status/priority/category/technician/property/SLA state, and sorting by newest, oldest, priority, or due time.
REQ-05. Request detail must show organization, creator, asset/property, status, assigned technician, appointment,
estimate state, SLA details, notes, activity history, material usage, attachments, and allowed actions.
REQ-06. Requesters see only their own requests. A dispatcher may not transfer a request from one organization to
another. All submitted information must persist through web refreshes and backend restarts.
9. Request lifecycle and transitions
LIFE-01. Implement the following server-enforced statuses:
SUBMITTED -> TRIAGED -> SCHEDULED -> ACCEPTED -> IN_PROGRESS -> COMPLETED -> CLOSED
 | | | | | |
 v v v v v v
 CANCELED CANCELED CANCELED TRIAGED BLOCKED REOPENED
 TRIAGED -> IN_PROGRESS -> TRIAGED
LIFE-02. SUBMITTED -> TRIAGED is performed by dispatcher/admin. TRIAGED -> SCHEDULED requires a valid
appointment and eligible technician. SCHEDULED -> ACCEPTED is performed by the assigned technician.
LIFE-03. An assigned technician may decline before starting, returning the request to TRIAGED and releasing the
appointment. Dispatcher/admin may unassign or reschedule before work begins; the previous assignment remains
in history.
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 5
LIFE-04. Only an accepted technician may start work. The assigned technician may move IN_PROGRESS -> BLOCKED
with a required blocker reason, then BLOCKED -> IN_PROGRESS with a resolution note.
LIFE-05. A technician may complete work only from IN_PROGRESS, with a completion note of at least 20 characters,
at least one valid completion image, and successful validation of any material usage.
LIFE-06. A requester may close a completed request. Dispatcher/admin may also close it with a documented
reason. A requester may request rework, moving COMPLETED -> REOPENED with a reason; a dispatcher must triage the
rework, moving REOPENED -> TRIAGED.
LIFE-07. A requester may cancel a SUBMITTED request. Dispatcher/admin may cancel in SUBMITTED, TRIAGED, or
SCHEDULED with a reason. CLOSED and CANCELED are terminal. All other transitions must be rejected with an explicit
conflict/validation response.
LIFE-08. Every transition creates a timestamped, attributed activity/audit entry as part of the same transaction as
the status change. Transitions requiring current state must be concurrency safe.
LIFE-09. The UI may present the lifecycle in its own design, but actions unavailable in the current state must be
visibly disabled or absent, and backend enforcement remains mandatory.
10. Technician skills, availability, scheduling, and dispatch
SCHED-01. A technician has assigned skill labels, an active state, weekly availability intervals, and dated time-off
intervals. A category's required skills must all be present before the technician is eligible.
SCHED-02. An appointment has start_at and end_at UTC instants, with end_at > start_at and a minimum duration
of 30 minutes. Appointments must fall within technician availability, not intersect time off, and not begin in the past
when newly created.
SCHED-03. Two active assignments for the same technician cannot have overlapping half-open appointment
intervals [start_at, end_at). An appointment ending at 11:00 and another beginning at 11:00 do not overlap. Active
reservations are assignments whose requests are SCHEDULED, ACCEPTED, IN_PROGRESS, or BLOCKED.
SCHED-04. Concurrent assignment attempts must not both succeed when they would violate the constraint. Use a
database-backed atomic mechanism, not a client-only check or an in-memory mutex. Return a clear 409 Conflict to
the losing operation.
SCHED-05. Dispatchers must see a filterable candidate list showing availability, relevant skills, current workload,
and conflict reasons. A valid assignment, reschedule, and unassignment must update request state and notification
records atomically.
SCHED-06. Reassignment after technician decline must preserve historical assignment records. Completed and
canceled assignments must not be silently deleted.
SCHED-07. Provide a calendar or timeline view showing planned technician workloads for at least one day and one
week. Show status and conflicts clearly; implementation and interaction design are open.
11. Estimates, approvals, and cost records
EST-01. A dispatcher/admin can create an estimate with labor minutes, labor rate, and material lines with quantity,
unit price, and line totals. All values must be nonnegative; quantities must be positive where a line exists.
EST-02. Estimate states are DRAFT, AWAITING_APPROVAL, APPROVED, REJECTED, and SUPERSEDED. Submitted estimate
contents become immutable. Changes after submission require a new version linked to the previous version.
EST-03. A requester can review, approve, or reject an estimate for their own request. Rejection requires a reason.
The decision and estimate version must be audited. Two simultaneous decisions on the same estimate must not
both succeed.
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 6
EST-04. For requests with a submitted estimate, a technician may not move ACCEPTED -> IN_PROGRESS until the
current estimate is APPROVED. If no estimate was submitted, work may start without approval. A rejected estimate
must be replaced or withdrawn by dispatcher/admin before work proceeds.
EST-05. The current total is labor cost plus material lines, using integer minor units. The estimate detail and request
detail must show itemized totals and currency. No real payment gateway, bank transfer, or payment-card storage is
required.
EST-06. Preserve estimate revision history and the identity of the approving/rejecting requester. An approval must
never silently approve a different estimate version.
12. Inventory and material consumption
INV-01. Admins must manage organization-owned inventory items with code, name, unit, current stock quantity,
reorder threshold, and unit price. Item codes are unique per organization.
INV-02. Support stock additions with quantity, reason, actor, and timestamp. Stock quantity must not become
negative.
INV-03. A technician may record material consumption against an assigned, in-progress request. Each operation
names an item and positive quantity. Consumption reduces stock and creates a material-usage record in the same
database transaction.
INV-04. If two technicians attempt to consume the last units concurrently, no more than available stock may be
consumed. The failed operation must return a conflict, preserve stock, and not create a usage record.
INV-05. Material consumption must be replay safe using a stable client command identifier. Replaying the same
consumption must not decrement stock twice. The material unit cost at consumption time must be retained as a
snapshot.
INV-06. Provide a low-stock list and highlight items at or below the reorder threshold. Inventory from another
organization must never be visible or usable.
13. SLA policies, business time, and escalation
SLA-01. Each organization has configurable business hours and dates excluded from business time. Default policy:
Monday-Friday, 09:00-18:00 in Asia/Bishkek, with weekends closed and no predefined holidays.
SLA-02. SLA budgets begin at request creation: HIGH = 8 business hours, NORMAL = 24 business hours, LOW = 48
business hours. Time outside business hours and on configured holidays does not consume the budget.
SLA-03. While an estimate is AWAITING_APPROVAL, SLA time is paused. On approval or rejection, the remaining
business-time budget resumes. Preserve enough event history to derive the budget consumed and the next due
instant accurately.
SLA-04. Show due instant, time remaining or overdue duration, and a visual ON_TRACK, AT_RISK, or OVERDUE indicator.
AT_RISK means less than or equal to 25% of the original budget remains; OVERDUE means remaining budget is below
zero. Closed/canceled requests retain their historical SLA outcome.
SLA-05. A change in priority must create an audit event and recalculate the remaining SLA using the new total
budget minus already-consumed business hours. A completed request retains its SLA outcome at completion.
SLA-06. Generate a persisted, organization-scoped escalation notification when a request first becomes overdue.
Repeated scheduler runs must not create duplicate escalation events. An administrator/dispatcher dashboard must
show overdue queues and counts.
SLA-07. Provide a reproducible scheduled-task command that detects overdue requests and creates escalations. It
must run locally on demand without a hosted scheduler.
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 7
14. Preventive and recurring maintenance
PM-01. An admin/dispatcher can create a preventive maintenance plan linked to an active asset, category, title,
description, assigned priority, first scheduled date, and recurrence rule (WEEKLY or MONTHLY).
PM-02. The plan must generate a service request for each occurrence due on or before a supplied as-of date.
Each generated request must be traceable to its originating plan and occurrence date.
PM-03. Re-running generation for the same plan/occurrence must not create duplicates, including when two
workers run simultaneously. A unique database constraint or equivalent persistent guard is required.
PM-04. Disabling a plan stops future generation without deleting already-created requests. Retiring an asset
prevents future plan generation. Manually created and generated requests use the same lifecycle.
PM-05. Provide a local command to execute maintenance generation for a specified date; no paid cron service is
required. Show next occurrence and generated history in the web interface.
15. Notes, communication, notifications, and evidence
COMM-01. Requester, dispatcher, and assigned technician must be able to add role-appropriate notes to a request.
Support public/customer-visible notes and internal operational notes; requesters may not view internal-only notes.
COMM-02. Every note has a stable ID, author, creation timestamp, visibility, and optional attachment references.
Notes are immutable after creation; if correction is supported, retain the prior content in history.
COMM-03. Store in-app notifications for new assignments, technician decline, estimate decisions, job completion,
rework request, and overdue escalation. Web must show unread counts and mark-as-read behavior. Android must
show notifications/inbox for technician-relevant events.
COMM-04. Notifications must be scoped to individual recipients and organizations. A user must not be able to
enumerate another user's notifications, even within the same organization.
COMM-05. Upload JPEG, PNG, or WebP evidence files up to 10 MiB each. Verify file content, bound pixel
dimensions, avoid unsafe path handling, and store files in a persistent local volume. Reject unsupported formats
and oversized requests.
COMM-06. Serve attachments only via authenticated, authorized endpoints or short-lived authorized links. Hiding a
download link in the UI is not sufficient. Evidence must remain accessible after a backend restart.
COMM-07. Request detail must include a chronological activity timeline comprising meaningful changes: creation,
triage, assignment/reassignment, estimate submission/decision, work events, material usage, completion,
feedback, and closure.
16. Android technician application
MOB-01. Provide an Android application with a sign-in screen, organization selector where relevant, assignment
inbox, job detail, availability view, status controls, notes, evidence capture/selection, material usage, notifications,
and profile/sign-out.
MOB-02. Job detail must display the service address, property, asset, category, priority, appointment, estimated
work, history permitted to the technician, SLA status, and contextual actions.
MOB-03. Implement explicit loading, empty, error, permission-denied, expired-session, offline, and
synchronization-conflict states. The UI must not show success for actions the backend rejected.
MOB-04. Persist the most recently synchronized assigned jobs locally so a signed-in technician can view essential
details without a connection. The app must survive process termination and restart without losing queued offline
work.
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 8
MOB-05. While offline, a technician must be able to create work notes and attach one or more images to an
already-cached assigned job. Display Pending sync, queued time, and a visible retry/discard flow.
MOB-06. Reconnect must replay pending commands using stable client-generated IDs and safe retry semantics.
Duplicate delivery must result in one server-side note and one attachment record per intended item, not duplicate
records.
MOB-07. If a request was reassigned, closed, or lost authorization before an offline command can replay, preserve
the local draft, mark it as a conflict, show a comprehensible reason, and require explicit user action before
discarding it.
MOB-08. Online-only actions, including assignment acceptance, lifecycle transitions, estimate-dependent start,
and inventory consumption, must be visibly unavailable offline with an explanation. Do not fake their completion
locally.
MOB-09. Android networking must support both emulator and physical-device local-backend configurations. The
README must explain how to set the API base URL without embedding secrets in the APK.
MOB-10. Provide a reproducible flutter build apk --debug (or release) command and state the resulting artifact
path. The produced APK must install and connect to a freshly started local backend.
17. Web application and user experience
WEB-01. Provide role-appropriate application navigation, authenticated layouts, and responsive screens suitable
for desktop and mobile-width browsers.
WEB-02. Requester portal: request creation, own-request list and detail, estimate approval/rejection, message
history, completion evidence, closure/rework decision, and satisfaction feedback.
WEB-03. Dispatcher workspace: operational overview, searchable request queue, triage detail, assignment form
with eligibility feedback, schedule board, estimates, property/asset directory, and overdue/escalation view.
WEB-04. Organization admin workspace: organization settings, staff/roles, categories/skills, business
hours/holidays, inventory and low-stock view, maintenance plans, SLA and operations reports, and audit history.
WEB-05. All forms must have clear labels, inline validation feedback, duplicate-submit protection, mutation pending
states, and helpful error recovery. Destructive actions require explicit confirmation.
WEB-06. Use consistent UI primitives, accessible keyboard interaction, visible focus, semantic labels, and text
alternatives for meaningful images. Avoid relying only on color to communicate status.
WEB-07. No route may disclose another organization’s information via page caching, preload, server rendering,
client-side cache persistence, or route parameters. Organization switching must clear or isolate cached state.
WEB-08. The system must not depend on a full browser reload after each mutation. Server state must be reflected
correctly through invalidation, refresh, or live updates.
WEB-09. Add at least one intentional, original workflow improvement beyond the specified screens. It must change
real product behavior and be discoverable in the UI; decorative polish alone is insufficient. Document the problem,
decision, and usage in docs/PRODUCT_DECISIONS.md.
18. Dashboard, reports, and search
REPORT-01. Dashboard must show counts for requests by status, open requests, overdue requests, upcoming
appointments, completed jobs in a selected date range, and technician utilization.
REPORT-02. Implement a chart showing daily new and completed requests for the past 14 days, and a second
chart showing priority or category distribution. Tooltips and legends must identify units and date ranges.
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 9
REPORT-03. Technician utilization for a selected date range is sum(planned assignment minutes) / sum(available
working minutes) for active technicians. Exclude inactive technicians from denominator; cap displayed percentage
at 100% only if the chosen definition and treatment of overlaps are explained. Use consistent timezone boundaries.
REPORT-04. Provide totals for approved estimate values and material usage costs within a selected range. Label
estimates as estimates, not collected revenue. No actual payment processing is in scope.
REPORT-05. Dashboard filters must include date range, category, and technician where meaningful. Values must
be calculated from persisted backend data, not hardcoded UI arrays.
REPORT-06. Lists with potentially large datasets must use server-driven pagination and a documented page-size
limit. Seed data must exercise filters, empty states, and multiple pages.
19. API contract and integration
API-01. Expose versioned REST endpoints under /api/v1, consistent machine-readable errors, and OpenAPI
documentation. Use appropriate 400/401/403/404/409/422 responses where applicable; never report a failed domain
operation as successful.
API-02. Document at least these API areas: auth/memberships, organizations/staff, properties/assets,
categories/skills, requests/lifecycle, availability/assignments, estimates/approvals, inventory/usage, maintenance
plans/generation, notes/files, notifications, reports, and audit.
API-03. Support a documented idempotency mechanism for requests that can be retried: assignments, estimate
decisions, work-note creation, material usage, and recurring generation. An identical command replay must
preserve its original effect; key reuse with a different payload must return a conflict.
API-04. At minimum, work-note and material-usage commands require persistent, unique client command IDs.
Retry identity must remain valid across service restarts and offline replays, and must not rely on in-memory storage.
API-05. Transition guards, inventory updates, estimate decisions, and audit entries must be atomic. A failure during
a transaction must not leave a partial assignment, double consumption, or orphaned event.
API-06. Provide organization-scoped live updates for request/assignment status changes and notifications via
WebSocket or Server-Sent Events. Authenticate subscriptions. Reconnecting clients must re-fetch canonical state
so they do not rely on uninterrupted delivery.
API-07. Backend list endpoints must cap page size and avoid unbounded related-record loading. Database indexes
must cover tenant/resource lookup and primary filtering/scheduling queries.
API-08. Expose GET /api/v1/health/live and GET /api/v1/health/ready. Readiness returns a non-2xx response
when required database services are unavailable.
API-09. Publish an API contract overview with example authentication, request creation, assignment, conflict
response, and offline replay commands in docs/API.md. Generated OpenAPI alone is not a replacement for example
flows.
20. Security, privacy, and reliability
SEC-01. Demonstrate server-side denial for cross-organization access to each major resource type: request, asset,
assignment, estimate, material usage, file, notification, report, and audit event.
SEC-02. Use parameterized database operations or ORM query parameters. Do not construct SQL using untrusted
concatenated strings. Validate IDs, pagination, filter values, timestamps, and numeric boundaries.
SEC-03. Protect authentication endpoints with basic rate limiting, guard against credential exposure in
browser/mobile output, and reject cross-origin access except explicitly configured development origins. If using
cookies, implement appropriate CSRF protections.
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 10
SEC-04. Enforce finite request body sizes, file count/size/type rules, and bounded list pagination. Failed uploads
must not create accessible incomplete evidence records.
SEC-05. Persist data in PostgreSQL and file volumes. Validate that stopping and starting containers does not erase
requests, reports, assignments, inventory, audit entries, or evidence.
SEC-06. When the database is unavailable, readiness must fail and mutations must return errors rather than
misleading success. Recovery must not require deleting the database or losing pending mobile work.
SEC-07. The application must support multiple API workers or concurrent requests without violating uniqueness,
schedule conflict, inventory, or replay rules. Do not rely on single-process memory for domain correctness.
SEC-08. Use structured or consistently formatted logs with request IDs or trace identifiers. Remove credentials and
secrets from exception details. Expose actionable errors to users while keeping internals private.
SEC-09. Include at least three security/reliability risk notes, their mitigation status, and a reproduction or
verification method in docs/KNOWN_LIMITATIONS.md.
21. Data fixtures and reproducible environment
SEED-01. A deterministic seed operation must create at least two organizations, five requesters, three
dispatchers/admins, six technicians, ten properties, fifteen assets, eight service categories, and twenty inventory
items across the organizations.
SEED-02. Include at least 50 service requests covering all nonterminal and terminal statuses, all priorities, valid
assignments, a collision candidate, an overdue job, estimate states, attachments, feedback, and asset history.
SEED-03. Include at least three preventive maintenance plans, including an already-due occurrence; at least one
low-stock item; and at least one account that belongs to both organizations with distinct role memberships.
SEED-04. Re-running the seed command must not duplicate reference data or existing seeded records. Seed
identities and test credentials must be deterministic and clearly marked disposable.
SEED-05. Provide commands to create a new empty database, run migrations, seed it, verify readiness, and reset
the local demonstration environment. Any destructive reset command must be clearly marked and must not target
nonlocal databases by default.
SEED-06. Provide a development-only mechanism to exercise an offline Android scenario and simulate concurrent
requests without external services.
22. End-to-end acceptance scenarios
E2E-01. Request-to-closure. Requester creates a high-priority request for an asset. Dispatcher triages and assigns
a skilled, available technician. Technician accepts and starts work in Android, records a work note and completion
image, completes the job, and requester closes it. Audit and reports reflect the workflow.
E2E-02. Scheduling conflict. Two overlapping assignment commands target the same technician. Exactly one
succeeds. The other receives a conflict, and neither job obtains a corrupted assignment. Adjacent nonoverlapping
windows remain valid.
E2E-03. Estimates. Dispatcher submits an estimate. Technician cannot start while approval is pending. Requester
rejects with a reason; dispatcher submits a revised version; requester approves. Technician can then start.
Versions, actors, and totals remain visible.
E2E-04. Offline mobile. Technician opens an assigned job while connected, goes offline, writes a note and
attaches an image, restarts the app, then reconnects. The queue persists, retries, and produces exactly one
note/evidence record on the server.
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 11
E2E-05. Offline conflict. While the technician is offline, a dispatcher reassigns the job. On reconnection, the stale
offline note is not silently published to the new assignment; the app retains it with a visible conflict and recovery
decision.
E2E-06. Inventory race. Two concurrent commands attempt to consume more stock than exists. Stock never
becomes negative, at most one applicable consumption succeeds, and command retries cannot charge stock
again.
E2E-07. SLA calendar. A high-priority request created near the end of Friday business hours computes a due date
after the weekend; a holiday and a pending estimate pause affect its remaining business-time budget correctly. An
overdue notification appears once.
E2E-08. Preventive maintenance. A due recurring plan generates a request with a stable plan/occurrence identity.
Running generation twice or concurrently does not duplicate the request. Disabling the plan prevents future
occurrences.
E2E-09. Tenant isolation. A user from Organization B attempts to access Organization A's known request, asset,
attachment, inventory item, notification, report, and stream. All attempts are denied without leaking private data.
E2E-10. Restart and recovery. After creating records and queued mobile drafts, restart PostgreSQL/API/web
services and the Android application. Persisted state, file evidence, and unsent mobile drafts remain recoverable.
E2E-11. Search and reporting. A dispatcher filters requests by priority, date, technician, and overdue state.
Pagination and counts match stored data. Reports update after a new completion.
E2E-12. User experience. On both desktop and narrow mobile-width browser displays, users can navigate the key
flows with readable states, keyboard-accessible controls, and actionable error messages.
23. Automated verification
QA-01. Backend tests must cover lifecycle permissions, organization isolation, estimate versioning/approval races,
schedule overlap and concurrent assignment attempts, idempotency replay and key mismatch, inventory
concurrency, business-hour/holiday SLA calculations, recurring generation deduplication, and protected file
downloads.
QA-02. Web automated tests must cover required-field validation, a request list filter or search, a protected
action/route, and correct behavior after a successful backend-driven mutation.
QA-03. Flutter automated tests must cover assignment presentation, offline queue persistence after simulated
restart, idempotent replay, and a replay conflict state.
QA-04. Provide lint/format/type validation: ruff and ty for Python; linter plus strict TypeScript type checking for
web; dart format and flutter analyze for mobile.
QA-05. Provide the following executable commands from each participant project root, with scripts/verify-all.sh
delegating to the three components and failing if any required check fails:
(cd backend && uv sync --frozen && uv run ruff check . && uv run ruff format --check . && uv run ty check .
&& uv run pytest -q)
(cd web && bun install --frozen-lockfile && bun run lint && bun run typecheck && bun run test:ci && bun run
build)
(cd mobile && flutter pub get && dart format --output=none --set-exit-if-changed lib test && flutter analyze
&& flutter test && flutter build apk --debug)
./scripts/verify-all.sh
QA-06. Each web/package.json must declare working lint, typecheck, test:ci, and build scripts. Tests must fail on
assertions; they must not be placeholders that always succeed.
QA-07. Automated checks must run without private keys or paid services. Backend tests must accept a locally
provided PostgreSQL test connection string through TEST_DATABASE_URL and must not destroy a production
database.
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 12
QA-08. Include a scripts/smoke.sh entry point that checks a running seeded system through real HTTP requests,
including a positive request lifecycle and at least one expected authorization or conflict failure. Exit nonzero on
unexpected results.
QA-09. Document commands actually executed, observable outcomes, and remaining failures in
docs/VERIFICATION.md. A CI badge or screenshot is not a substitute for describing relevant test coverage.
24. Documentation and engineering decisions
DOC-01. Include docs/ARCHITECTURE.md with component boundaries, database/storage layout, a data-flow
explanation for web and mobile, and a clear explanation of tenant isolation and concurrency strategy.
DOC-02. Include docs/API.md with the required endpoint overview and sample HTTP interactions. The OpenAPI
endpoint must be reachable in the local environment.
DOC-03. Include docs/PRODUCT_DECISIONS.md describing the original workflow improvement, the user problem, its
actual behavior, verification steps, and at least three meaningful design/engineering trade-offs.
DOC-04. Include docs/KNOWN_LIMITATIONS.md containing incomplete requirements, known reproducible defects, and
relevant risk mitigations. Do not mark unfinished features as complete.
DOC-05. Include docs/VERIFICATION.md with fresh-start, seed, tests, Android build, and cross-component
demonstration results.
DOC-06. Include docs/AI_USAGE.md listing coding assistants/tools used and the verification methods applied to their
output. Private prompts or complete chat logs are not required.
DOC-07. Use consistent English for code, API fields, and engineering documentation. UI localization beyond
English is optional; English must be complete.
25. Submission schedule and repository delivery
SUBMIT-01. Fixed delivery and submission schedule. The full implementation period starts Thursday, 12
November 2026, at 18:00. Access to the designated shared GitHub repository opens Sunday, 15 November 2026,
at 16:00. The submission window is 16:00-18:00 on Sunday, 15 November 2026. All times are in Asia/Bishkek
(UTC+06:00). The submission deadline does not move if a participant starts uploading late.
SUBMIT-02. Work before repository access. Develop and verify the product locally before 16:00 on Sunday.
Maintain local Git history and prepare the monorepo, README, and demonstration video in advance. When access
opens, accept the GitHub invitation, create the required submission branch, copy or move your complete project
into your own top-level folder, commit, push, and open the PR. Do not place a second nested Git repository inside
your submitted folder.
DEL-01. All work must be committed in the designated shared GitHub repository. The repository root contains the
organizer-provided README.md, project requirements, and CI files. Do not modify, move, or replace organizer-owned
files.
DEL-02. Create exactly one top-level folder named using your own lowercase Latin name-surname, for example
amina-askarova. Keep all your project source, configurations, scripts, tests, and documentation inside that folder as
one monorepo. Do not add your application code at repository root or inside someone else's folder.
DEL-03. Create a branch named submission/name-surname, matching your folder exactly. Open a pull request from
that branch into the repository's main branch. Do not merge your own PR.
DEL-04. Required layout inside your folder:
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 13
shared-repository/
├── README.md # Provided; do not edit
├── docs/ # Provided requirements; do not edit
├── .github/ # Provided CI; do not edit
├── amina-askarova/ # Replace with your own name-surname
│ ├── README.md # Your project README and video link
│ ├── compose.yaml
│ ├── backend/
│ │ ├── pyproject.toml
│ │ ├── uv.lock
│ │ ├── alembic/
│ │ ├── app/
│ │ └── tests/
│ ├── web/
│ │ ├── package.json
│ │ ├── bun.lock
│ │ └── ...
│ ├── mobile/
│ │ ├── pubspec.yaml
│ │ ├── pubspec.lock
│ │ ├── lib/
│ │ ├── test/
│ │ └── android/
│ ├── scripts/
│ │ ├── verify-all.sh
│ │ └── smoke.sh
│ ├── docs/
│ │ ├── ARCHITECTURE.md
│ │ ├── API.md
│ │ ├── PRODUCT_DECISIONS.md
│ │ ├── KNOWN_LIMITATIONS.md
│ │ ├── VERIFICATION.md
│ │ └── AI_USAGE.md
│ └── .env.example # Or per-component examples
└── other-name-surname/ # Another person's independent work
DEL-05. All mandatory instructions to install and use your system belong in name-surname/README.md, not in the
organizer's root README. The individual README must show the actual YouTube URL near its top.
DEL-06. Submit a final commit and a non-draft, open pull request targeting main by Sunday, 15 November 2026,
18:00 Asia/Bishkek. The submitted version is the commit at the PR head at the deadline. Commits pushed after
18:00 are not part of the submitted snapshot. The participant must not merge the PR.
DEL-07. The PR title must be FixFlow: Name Surname. The PR description must link to your folder README, video,
and setup/verification instructions, and clearly indicate what is implemented and what remains incomplete.
DEL-08. Maintain meaningful commits. Include the source needed to rebuild the Android app. Do not commit
generated builds, dependency caches, local databases, credentials, or private production data.
26. README and demonstration requirements
README-01. Your name-surname/README.md must include: project summary, feature status, direct video link,
prerequisites with tested versions, environment setup, local startup, migration/seed commands, addresses and
ports, disposable accounts, Android emulator and physical-device connection, APK build/location, tests, smoke
test, architecture links, and known limitations.
README-02. A reviewer using a clean machine and the documented prerequisites must be able to start
PostgreSQL, API, and web from your folder, seed disposable data, log in as each role, and install an Android build
without needing undocumented paid integrations.
README-03. Publish an approximately five-minute demonstration on YouTube, set to Public or Unlisted. The
video must be accessible through a normal link without requesting access. Finish uploading and processing it
before submission; add the direct URL near the top of your individual README before the 18:00 deadline.
README-04. The video must show real product behavior, not only designs or slides. It must visibly include web
request creation, dispatcher assignment, Android technician interaction, a backend-driven update, at least one
conflict or offline workflow, and the implemented original product feature.
FIXFLOW / PRODUCT REQUIREMENTS
FIXFLOW | PRODUCT SPECIFICATION 14
README-05. Include a short segment showing how to run tests or a CI check result and identify at least one
important engineering decision. Spoken narration or readable on-screen explanations are acceptable.
README-06. The video and screenshots must not reveal real passwords, access tokens, customer data, or secret
environment values. Seeded disposable test credentials may appear in README if clearly labeled as demo-only.
27. Completion checklist
• ☐ All source code is inside one name-surname/ directory in the shared repository.
• ☐ submission/name-surname branch exists and has an open pull request into main.
• ☐ Backend, PostgreSQL, web, and Flutter Android client operate on the same persisted records.
• ☐ Membership-scoped authentication, roles, organization separation, and protected evidence work.
• ☐ Request lifecycle, assignment eligibility, schedule collision protection, and concurrency rules work.
• ☐ Estimate revisions and approval gating work.
• ☐ Inventory consumption is atomic, nonnegative, and replay safe.
• ☐ Business-time SLAs, estimate pauses, escalations, and recurring maintenance work.
• ☐ Notes, in-app notifications, evidence, and activity/audit history work.
• ☐ Flutter can cache assigned jobs, persist offline notes/photos, and recover conflicts.
• ☐ Web supports the required role-specific workflows, search, filters, charts, and live updates.
• ☐ Deterministic seeds, migrations, repeatable startup, and documented test accounts work.
• ☐ Backend/web/mobile tests, lint/type checks, build, and smoke script are present and executable.
• ☐ An original, working product improvement and its design decisions are documented.
• ☐ Individual README explains all setup, build, test, run, and limitation details.
• ☐ Five-minute YouTube demo is published and linked from the individual README.
• ☐ Accept the repository invitation after access opens Sunday at 16:00; push the final commit and open a
non-draft PR before Sunday, 15 November 2026, 18:00 Asia/Bishkek.
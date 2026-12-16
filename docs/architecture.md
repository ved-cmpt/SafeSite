# Architecture

SafeSite is one deployable: a FastAPI application that serves both the JSON API under
`/api/v1` and the built React single-page app from the same origin, backed by one
PostgreSQL database. There are no queues, caches or extra services.

```mermaid
flowchart LR
    B["Browser<br/>React SPA"] -- "same origin, HTTPS<br/>cookie session + CSRF header" --> A
    subgraph A["Web container (one process)"]
        direction TB
        MW["Middleware<br/>request ID · security headers · size cap"]
        R["Routers /api/v1<br/>typed Pydantic schemas"]
        S["Services<br/>lifecycle rules · permissions · audit"]
        J["Maintenance runner<br/>reminders · cleanup"]
        ST["Static SPA + fallback"]
        MW --> R --> S
        MW --> ST
        R -. "after a response,<br/>at most every 5 min" .-> J
    end
    S --> P[("PostgreSQL<br/>constraints · triggers · advisory locks")]
    J --> P
```

## Request path

1. **Middleware** assigns a request ID (returned as `X-Request-ID` and in every error body),
   applies security headers (strict CSP, `frame-ancestors 'none'`, `nosniff`,
   `same-origin` referrer) and rejects oversized bodies.
2. **Dependencies** resolve the session cookie to a request context: workspace, acting user,
   role and the set of sites that user may see. Writes additionally require the CSRF
   header to match the CSRF cookie, and pass a per-workspace write rate limit.
3. **Routers** are thin: they validate input with Pydantic and call one service function.
4. **Services** own every rule: who may do what, which transitions are legal, closure
   gates, independence of verification, optimistic concurrency (`expected_version`) and
   the audit event for each change, all inside one transaction.
5. **PostgreSQL** is the final guard: composite foreign keys keep every reference inside
   its workspace, check constraints pin enums and ranges, and triggers stop audit events,
   risk assessments and template versions from ever being edited.

## Isolation model

Every business table carries `workspace_id`. Foreign keys are composite
(`workspace_id, id`), so a row in one workspace cannot point at a row in another even if
application code had a bug. Each query is scoped by workspace and, below admin level, by
the user's site memberships. Records outside a visitor's scope return **404**, never 403,
so their existence is not disclosed; actions the role may not take return **403**.

Visitors get their own workspace, cloned from a deterministic seed when they press
*Try the demo*. The session token is 32 random bytes, sent only in an HttpOnly,
SameSite=Lax cookie (Secure in production) and stored only as a keyed hash.
Sessions end after 2 hours idle or 24 hours total; the maintenance runner deletes expired
workspaces with their rows in foreign-key-safe order.

## Module map

| Path | Responsibility |
| --- | --- |
| `backend/app/main.py` | App factory, middleware, static SPA with fallback, error handlers |
| `backend/app/api/deps.py` | Session → context, CSRF, write rate limit |
| `backend/app/api/v1/*` | Routers: session/health, hazards + incidents, inspections + actions, everything else |
| `backend/app/services/*` | Lifecycle rules per record type, gates, risk scoring, dashboard metrics, CSV exports, jobs |
| `backend/app/models/*` | SQLAlchemy 2 typed models, no ORM relationships (explicit queries only) |
| `backend/alembic/` | Migrations, including the immutability triggers |
| `backend/app/seed/` | Deterministic demo builder, used for visitor workspaces and the baseline |
| `backend/app/release.py` | Release step: migrate under an advisory lock, seed baseline once |
| `frontend/src/app/` | Router, session and persona state, shell, toasts, guided demo |
| `frontend/src/features/` | Hazards, incidents, inspections, actions; shared lists, transitions, history |
| `frontend/src/pages/` | Landing, overview dashboard, reports, documents, admin pages, print views |
| `e2e/` | Playwright journeys, isolation, phone, keyboard, axe; screenshot capture |

## Data model

Twenty tables. The core records and how they link:

```mermaid
erDiagram
    WORKSPACE ||--o{ SITE : has
    WORKSPACE ||--o{ USER : has
    USER }o--o{ SITE : "site_memberships"
    SITE ||--o{ HAZARD : records
    SITE ||--o{ INCIDENT : records
    SITE ||--o{ INSPECTION : records
    HAZARD ||--o{ RISK_ASSESSMENT : "rated by (append-only)"
    INCIDENT ||--o{ RISK_ASSESSMENT : "rated by (append-only)"
    INSPECTION_TEMPLATE ||--o{ TEMPLATE_VERSION : "published (immutable)"
    TEMPLATE_VERSION ||--o{ TEMPLATE_ITEM : contains
    INSPECTION }o--|| TEMPLATE_VERSION : "snapshot of"
    INSPECTION ||--o{ INSPECTION_ANSWER : has
    HAZARD ||--o{ CORRECTIVE_ACTION : "source"
    INCIDENT ||--o{ CORRECTIVE_ACTION : "source"
    INSPECTION_ANSWER ||--o{ CORRECTIVE_ACTION : "source (failed item)"
    INSPECTION_ANSWER ||--o| HAZARD : "raised from"
    CORRECTIVE_ACTION ||--o| CORRECTIVE_ACTION : "replaced by"
    USER ||--o{ NOTIFICATION : receives
    WORKSPACE ||--o{ AUDIT_EVENT : "append-only"
```

Supporting tables: `demo_sessions`, `reference_counters` (gap-free `HAZ-0001` style
references per workspace), `rate_limits`, `job_runs`, `evidence` (metadata only).

## Lifecycles

Hazards (transition commands in `backend/app/services/hazards.py`):

```mermaid
stateDiagram-v2
    direction LR
    [*] --> draft
    draft --> submitted: submit
    submitted --> under_review: start_review
    submitted --> voided: void
    under_review --> voided: void
    under_review --> action_required: require_action
    under_review --> monitored: monitor
    monitored --> action_required: require_action
    action_required --> ready_for_review: request_closure
    monitored --> ready_for_review: request_closure
    ready_for_review --> closed: close (HSE)
    closed --> under_review: reopen (HSE)
    voided --> under_review: reopen (HSE)
```

`require_action` needs at least one corrective action; `close` needs every required
action verified (or cancelled with a disposition) and is HSE-only. Incidents follow
`submitted → under_review → investigation → action_required → verification → closed`;
an HSE coordinator may record "no action required" with a reason, and investigation
needs a summary before actions are required.

Corrective actions run `open → in_progress → submitted → verified`, with `reject` back to
`in_progress`, `cancel` with a disposition (replacement action or written justification)
and `reopen`. Verification must be done by an HSE coordinator who neither owns nor
completed the action. Inspections run `scheduled → in_progress → submitted → reviewed →
closed`; required items must be answered, fails and N/A need notes, and every failed item
needs a disposition (linked action, raised hazard or a written reason) before HSE review.

## Time

All timestamps are stored in UTC. Due dates are calendar dates. "Overdue", dashboard
periods and reminders are computed in the workspace's timezone
(`America/Edmonton` in the demo): a period runs from local midnight at the start date to
the local midnight after the end date, converted to UTC.

## Background work without a worker

Reminders (due soon / overdue, deduplicated per action, due date and kind) and expired
workspace cleanup run inside the web process, triggered after a normal API response at most
once every `MAINTENANCE_INTERVAL_SECONDS`. A transaction-scoped advisory lock ensures only
one instance runs it at a time. `python -m app.jobs all` runs the same code on demand, for
example from a host's cron feature. See [decisions.md](decisions.md#adr-006).

## Observability

Logs are single-line JSON on stdout: one access line per request with `request_id`,
method, path, status and duration, plus job and release events. Request bodies, cookies and
tokens are never logged. `/api/v1/health/live` does no I/O; `/api/v1/health/ready` checks
the database with a short timeout.

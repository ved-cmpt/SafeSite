# SafeSite — Product Specification

SafeSite is a construction-oriented health, safety and environment (HSE) application that connects hazard and incident reporting, risk assessment, inspections and corrective-action tracking with dashboards and auditable workflows.

## 1. Purpose and boundaries

**Problem.** Hazard observations, inspections, incident records and corrective actions often live in disconnected spreadsheets and paper forms. That makes recurring concerns hard to see, accountability hard to assign and follow-through hard to demonstrate.

**Solution.** A role-aware, site-scoped application that turns reports and inspection findings into traceable action records and management dashboards. Anyone can try the complete process in a public demo without an invitation or payment.

**Boundaries.**

- SafeSite is a demonstration product, not a certified safety management system, an emergency reporting service, or a determination of legal compliance.
- All organizations, workers and sites are fictional. No real incident records, medical information, personal identifiers or proprietary documents.
- A demo disclaimer appears on the landing page and inside the application. In a real emergency, follow your employer's emergency procedures and contact emergency services; the demo does not monitor emergencies.
- The 5×5 risk matrix is illustrative, not an authoritative risk assessment method. The system never automates safety-critical decisions or implies whether work may proceed.

## 2. Scope and success criteria

One complete product: responsive landing page and public demo, role-aware access, site register, hazard and incident workflows, template-based inspections, risk matrix, corrective actions with verification, notifications, documentation, analytics and exports, audit history, secure deployment configuration, a test suite, reproducible demo data and a README. Every visible navigation item and primary action works; no static mock screens.

Out of scope for the first release: offline capture, real email, external integrations, SSO, native mobile apps, advanced analytics, AI or computer vision.

**Demo journeys**

1. Landing page → Try the demo → dashboard → submit a hazard → review and classify it → assign an action → verify completion → updated dashboard and export.
2. Inspection failure → linked corrective action → verification → inspection closure.
3. Incident submission → investigation → action → verified closure.

Each journey is possible with the seeded demo and the labelled persona switcher.

## 3. Architecture

- **Frontend:** React + TypeScript, Vite, React Router, TanStack Query, React Hook Form + Zod, Tailwind CSS, accessible primitives, Lucide icons, Recharts. Vitest + Testing Library; Playwright for browser tests.
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy 2.x, Alembic, psycopg, Uvicorn. pytest + HTTPX, Ruff, mypy. Application services own lifecycle rules, permissions and audit events. OpenAPI generated from typed routes.
- **Database:** PostgreSQL. UTC timestamps, UUID identifiers, explicit foreign keys, check constraints and indexes.
- **Delivery:** one multi-stage Docker image serving the SPA and `/api/v1` from the same origin with SPA fallback. Docker Compose for local development. GitHub Actions CI. In-app notification inbox backed by a database table; no SMTP. No microservices, Kubernetes or Redis.

Flow: Browser → same-origin app → FastAPI → PostgreSQL.

## 4. Access, demo workspaces and roles

One fictional organization with multiple sites. All records are scoped to a workspace and a site. Role and site assignments are checked on the server on every request, including object IDs and exports. Hiding UI actions is a convenience, never the security boundary.

| Role | Can | Cannot |
| --- | --- | --- |
| Worker | View own permitted sites and own submissions; report hazards, near misses and incidents; view and update actions assigned to them | Classify, close or approve reports |
| Supervisor | View assigned sites; triage reports; conduct inspections; propose risk ratings; assign and update actions; request verification | Verify actions; verify their own completion |
| HSE coordinator | Review risk ratings; verify corrective actions; approve closure; manage inspection templates; view analytics | Verify an action they completed themselves |
| Demo administrator | Manage fictional users, sites and template configuration | Make safety decisions (verify, close) |

**Public demo.** "Try the demo" creates an isolated workspace from a deterministic seed; visitors modify only their own copy.

- Opaque random session tokens, stored only as hashes; HttpOnly, SameSite cookies (Secure in production).
- CSRF checks on all state-changing requests.
- Rate limits for session creation, writes and exports. Quotas: 100 new records per workspace and 10 exports per hour.
- Sessions expire after 2 hours idle or 24 hours total; expired workspaces are purged with foreign-key-safe cleanup.
- Demo reset is a confirmed POST that resets only the current visitor.
- Persona switching is a demo-only endpoint; roles are never read from arbitrary request bodies.
- No public registration and no personal data entry.

## 5. Functional requirements

### FR-01 Landing and navigation

`/` has a product identity, a short explanation, feature overview, workflow preview, real product screenshots, a primary Try the demo button, a demo disclaimer and an accessible footer. No fake logos, testimonials or statistics. `/app` has a site filter, sidebar, global search within authorized records, notification inbox, persona control and help, with responsive navigation and explicit empty, loading and error states. An optional guided demo is available but never forced.

### FR-02 Sites and hazard register

Routes: `/app/sites`, `/app/hazards`, `/app/hazards/new`, `/app/hazards/:id`.

- Report fields: site, location/area, title, category (fall, struck-by, electrical, equipment, ergonomics, environmental, other), description, observation date/time, immediate controls (optional), suggested follow-up, optional fictional evidence.
- A server-generated, per-workspace reference (HAZ-0001), never used as an authorization key.
- Meaningful title/description and an authorized active site are required. Drafts and submission. Search and filter by status, category, site, risk, owner and date. Detail timeline and action links.
- Lifecycle: submitted → under review → action required or monitored → ready for review → closed. Void with reason (history preserved); reopen with reason. Reporters amend drafts; changes after submission are audited. Archived sites keep history and reject new records.

### FR-03 Risk assessment

An illustrative 5×5 matrix on hazards and incidents.

- Likelihood: 1 rare, 2 unlikely, 3 possible, 4 likely, 5 almost certain.
- Severity: 1 minor, 2 low, 3 moderate, 4 major, 5 severe.
- Score = likelihood × severity, computed on the backend. Bands: 1–4 low, 5–9 moderate, 10–16 high, 17–25 critical.
- Stores matrix version, rationale, assessor, kind (initial or residual) and proposed control type (elimination, substitution, engineering, administrative, PPE, other) with a description. History is never replaced.
- Text labels and icons, never colour alone. High and critical ratings create a priority inbox event and require HSE review. No automatic closure or declaration of safety. The matrix is labelled illustrative in the UI and README.

### FR-04 Incidents and near misses

Routes: `/app/incidents`, `/app/incidents/new`, `/app/incidents/:id`.

- Types: near miss, injury/illness (fictional, no diagnoses or names), property damage, environmental event, other.
- Fields: site, occurrence time, report time, description, immediate response, potential consequence, risk review, contributing factors, investigation summary.
- Lifecycle: draft → submitted → under review → investigation → action required → verification → closed.
- An HSE coordinator may mark "no action required" only with a documented rationale; otherwise closure depends on verification of all required actions.
- Submission is acknowledged as a demo record, not an emergency response. No regulatory report generation, injury rates without exposure denominators or medical claims. The original submission and later investigation notes are retained.

### FR-05 Inspections

Routes: `/app/inspections`, `/app/inspections/templates`, `/app/inspections/:id`.

- Seeded versioned templates: general site safety, housekeeping, equipment pre-use. Items have question, category and required flag.
- Inspection: site, area, inspector, scheduled/actual date, template version, answers (pass, fail, not applicable), notes, optional evidence.
- Fail requires an observation and either a linked hazard/action or a documented HSE disposition. N/A requires a rationale. Submission requires all required items answered.
- Completed records keep their template version. Lifecycle: scheduled → in progress → submitted → reviewed → closed; closure only after failure disposition and verification of required actions.
- Pass percentage is never presented as a declaration of site safety.

### FR-06 Corrective and preventive actions

Routes: `/app/actions`, `/app/actions/:id`.

- Every action references exactly one source: a hazard, an incident or an inspection finding.
- Fields: title, description, control type, priority, assignee, site, due date, status, completion notes, evidence reference, verifier, verification date, rejection/reopen reason.
- Lifecycle: open → in progress → submitted for verification → verified; a rejected verification returns to in progress. Cancel only by an authorized reviewer with a reason; a cancelled required action needs a replacement or an HSE-approved disposition.
- Due/overdue is derived from the workspace timezone and due date. The owner submits completion; an independent HSE verifier confirms or rejects, transactionally with the audit event. Required actions gate source closure. Assignment and due-date history is kept.

### FR-07 Notifications and documentation

- `/app/notifications`: read/unread, source link, timestamp, type, priority. Events: new high-risk report, assignment, reassignment, due within 3 days, overdue, verification request, rejection, closure, reopening. Periodic reminders use deduplication keys; events are stored durably. A runnable reminder job with tests. No promise of real-world emergency notification.
- `/app/documents`: record summaries, evidence references and printable report views.
- CSV exports of authorized registers with formula-injection protection (risky leading characters, including tabs and control whitespace, are prefixed; numeric values preserved).

### FR-08 Dashboard and reporting

`/app/dashboard`, `/app/reports`: site/date/category filters, KPI cards, risk distribution, incidents by type over time, hazard category trends, inspection outcomes, overdue actions by site, action aging, drill-through links. All numbers come from database queries with consistent filters and access scope.

- **Report dates:** hazards and incidents use observation/occurrence date; inspections use submitted date; actions use created date. Backlog cards are as-of-now within the selected sites, and are labelled that way.
- **Date ranges:** inclusive start, exclusive end at the next local midnight after the end date, converted to UTC. Current status is never presented as a historical snapshot.
- **Metrics:**
  - Open hazards = hazards in nonterminal submitted, review, action or verification states.
  - Overdue actions = nonterminal actions with a due date before local today.
  - Verified closure rate = verified actions / all non-cancelled actions created in the period.
  - Inspection pass % = pass answers / (pass + fail), excluding N/A.
  - Near misses are counted by type.
  - Risk distribution uses the latest assessed rating and counts unassessed separately.
- Denominators and zero-data states are shown. Exports include filter metadata, a generation timestamp and a synthetic-data label.

## 6. Data model and integrity

Migrations, constraints and a seed script; no implicit table creation. Workspace-owned entities carry `workspace_id`, UUID PK, `created_at`, `updated_at` and `created_by` where applicable, with indexes on workspace/site/status/date and foreign keys. A workspace-scoped, transaction-safe reference counter prevents collisions. Linked entities share workspace and site via service validation plus composite foreign keys.

| Entity | Key fields |
| --- | --- |
| workspace, session | name, timezone (America/Edmonton default), demo flag, expiry; hashed token, current persona |
| user, site, site_membership | synthetic name, role, active; code, name, location, status; unique user-site pair |
| hazard | reference, site, reporter, title, category, observed_at, description, immediate controls, status, reviewer, closure reason |
| incident | reference, site, reporter, kind, occurred_at, reported_at, summary, response, investigation, contributing factors, status |
| risk_assessment | exactly one of hazard/incident; likelihood 1–5; severity 1–5; matrix version; kind; rationale; control; assessor |
| inspection_template, template_version, template_item | title, published version, immutable versions, ordering, required, question, category |
| inspection, inspection_answer | site, version, inspector, scheduled/submitted; unique inspection/item, result, notes, disposition |
| corrective_action | exactly one of hazard/incident/inspection answer; site; owner; priority; due date; state; completion note; verifier; verified_at; resolution reason |
| evidence | exactly one parent, seeded object reference, media type, size, caption, uploader |
| notification | recipient, resource type/id, type, read_at, dedupe key, created_at |
| audit_event | actor, resource type/id, action, allowlisted before/after values, timestamp, request id; append-only |

Optimistic concurrency (version numbers) on review, assignment and action transitions; conflicts return 409. Passwords, session tokens and attachment contents are never logged. Safety records are never hard-deleted through the UI (void/archive with reason); demo workspace cleanup is the exception.

## 7. API contract

`/api/v1`, JSON, snake_case fields, typed schemas, UTC ISO timestamps, date-only due dates, server-calculated derived fields. Lists accept `site_id`, `status`, `q`, `from`, `to`, `page`, `page_size` (max 100) with stable sorting and return `items`, `total`, `page`, `page_size`. Status codes: 201 create, 200 transition, 401, 403/404 (out-of-scope objects are 404), 409 invalid or conflicting transition, 422 invalid input, 429 rate limited. Errors: `code`, `message`, `field_errors`, `request_id`. State changes go through explicit transition endpoints, never a generic status patch.

- Session: `POST /demo/sessions`, `GET /me`, `POST /demo/persona`, `POST /demo/reset`, `POST /logout`.
- Sites: `GET/POST /sites`, `GET/PATCH /sites/{id}` (admin for changes).
- Hazards/incidents: `GET/POST /hazards`, `/incidents`; `GET/PATCH /{resource}/{id}`; `POST /{resource}/{id}/transitions`; `GET/POST /{resource}/{id}/assessments`.
- Inspections: `GET/POST /inspection-templates`, `POST /inspection-templates/{id}/versions`, `GET/POST /inspections`, `GET /inspections/{id}`, `PUT /inspections/{id}/answers/{item_id}`, `POST /inspections/{id}/transitions`.
- Actions: `GET/POST /actions`, `GET/PATCH /actions/{id}`, `POST /actions/{id}/transitions` (command, reason, expected version).
- `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all`; `GET /audit/{resource_type}/{id}`; `GET /dashboard`, `GET /reports/{key}`, `GET /exports/{key}`; `GET /health/live`, `GET /health/ready`.

The frontend never treats an optimistic update as a verified completion before server success; it invalidates related queries after mutations and shows validation and conflict errors with retry options.

## 8. Demo data and design

Deterministic fictional seed with dates relative to seed/reset in workspace time: sites Riverstone Office Build, Northpoint Warehouse, Cedar Junction Renovation; 8 users across roles; 24 hazards; 12 incidents including near misses; 6 inspections; 30 actions including overdue ones; 3 templates; linked audit and notification events. Edge cases: an unassessed hazard, a critical report awaiting review, a failed inspection, an action awaiting independent verification, and closed examples. Test fixtures are separate from the public seed.

Design: professional construction-safety SaaS; risk colours always paired with text and icons; clean tables; readable charts with data-table alternatives; keyboard navigation, visible focus, labelled inputs, accessible modals, sufficient contrast; responsive at mobile, tablet and desktop with compact cards instead of cramped tables on phones. Toasts only for confirmed success; inline errors. No dead links or icon-only actions without labels.

## 9. Security and operations

- HTTPS, same-origin, security headers, CSRF protection, server-side role/site checks, parameterized ORM queries, rate limits, payload and response caps, enum and free-text validation, XSS and injection protection. Secrets in the environment only; `.env.example` holds placeholders and production refuses default secrets.
- Transactional state transitions with audit events; independent verification and closure gates; database constraints; no stack traces shown to visitors. The audit trail is application-level, not a tamper-proof compliance certification.
- Typical seeded dashboard and list requests under 1 second when warm (measured, not promised). Pagination, indexes, no N+1 queries, export cap of 5,000 rows.
- Structured request logs with correlation IDs, readiness and liveness checks, restart policy, session cleanup and reminder job scheduling. Honest "waking up" messaging if the host cold-starts. Demo sessions expire automatically. No SLA or compliance claims.

## 10. Testing and acceptance

- **Backend (PostgreSQL):** role/site permissions, cross-workspace IDs including exports, matrix boundaries and invalid scores, draft validation, incident closure gate, inspection fail/N/A rules, immutable template versions, verification independence, cancelled-action disposition, overdue calculation and timezone, concurrency conflict, audit creation, CSV injection, session expiry and reset isolation, rate limits, reminder dedupe, seed and reset determinism. At least one negative test per business gate.
- **Frontend:** form validation, accessible risk labels, filter state, error/empty/loading states, charts and permission display.
- **Browser:** fresh demo; worker submits hazard; supervisor triages and assigns; HSE verifies independent completion and closes; failed inspection creates a linked action; incident workflow; dashboard drill-through and export; a second browser session cannot see the first session's record; mobile layout; keyboard navigation; automated accessibility scan.
- **CI:** locked installs; frontend typecheck, lint, tests, build; backend lint, types, tests on PostgreSQL; migration from an empty database; Docker build; browser smoke suite; dependency audit. No deployment secrets.

## 11. Delivery phases

1. Foundation and vertical slice: monorepo, Compose, migrations, demo workspace isolation, authorization, landing page, app shell, hazard register, risk assessment, corrective actions with independent verification.
2. Complete product: incidents, inspections, notifications and reminders, documents, dashboards and reports, exports, audit history, accessibility and mobile polish, full seed data.
3. Release readiness: production image, health checks, structured logs, migration and seed release steps, scheduling, deployment runbook, screenshots and final documentation.

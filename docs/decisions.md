# Architecture decision records

Short records of choices that are not obvious from the code. Each lists the decision, why,
and what it costs.

## ADR-001 One deployable, same origin

**Decision.** FastAPI serves the built SPA and `/api/v1` from one container and one origin,
with an SPA fallback for client routes.

**Why.** No CORS, cookies stay first-party (`SameSite=Lax` works), CSP can be `'self'`
everywhere, and free hosting allows one web service. Unknown `/api/*` paths still return
JSON 404s, never the SPA.

**Cost.** Frontend and backend deploy together. Acceptable at this size.

## ADR-002 Visitor workspaces instead of accounts

**Decision.** *Try the demo* creates a private workspace cloned from a deterministic seed.
There is no registration and no personal data entry. Persona switching is a demo-only
endpoint that changes the acting user within the visitor's own workspace.

**Why.** Visitors can exercise every role and every gate without seeing or changing anyone
else's data. Deterministic seeding (dates relative to "now" in workspace time) makes every
fresh workspace show the same edge cases: an overdue action, an unassessed hazard, a
critical report awaiting review, an action awaiting independent verification.

**Cost.** Every visit writes about 600 rows (measured: 69,165 rows across 116 workspaces). Quotas (100 new records, 10 exports per hour),
rate limits and the 2 h idle / 24 h maximum lifetime bound the storage; cleanup deletes
expired workspaces.

## ADR-003 Composite foreign keys, no ORM relationships

**Decision.** Every business table has `workspace_id`, and every foreign key is composite
`(workspace_id, id)`. SQLAlchemy models declare no `relationship()`; services write explicit
queries.

**Why.** Cross-workspace references become impossible at the database level, not just
unlikely in application code. Explicit queries make N+1 patterns visible in review and keep
the scoping filter in plain sight.

**Cost.** More verbose joins. Bulk inserts in the seed must follow `sorted_tables` order.

## ADR-004 Append-only history enforced by the database

**Decision.** Triggers reject every `UPDATE` on `audit_events`, `risk_assessments`,
template versions and template items. The application never deletes those rows; they are
removed only when an expired visitor workspace is purged as a whole (cascading delete).

**Why.** "Earlier ratings are kept, never replaced" and "inspections keep the template they
were run against" should hold even if application code is wrong.

**Cost.** This is application-level integrity, not a tamper-proof compliance store. A
database superuser can still change rows. The product says so.

## ADR-005 Rate limits in PostgreSQL

**Decision.** Fixed-window counters in a `rate_limits` table, keyed by a keyed hash of the
client address (session creation) or by workspace (writes, exports).

**Why.** The spec rules out Redis, and the free host runs one instance. An upsert per
limited request is cheap at demo traffic. Raw IP addresses are never stored.
`X-Forwarded-For` is honoured only for the configured number of trusted proxy hops, so
clients cannot spoof their way past the limit.

**Cost.** One extra write per limited request. Not suited to high traffic.

## ADR-006 Maintenance runs inside the web process

**Decision.** Reminders and cleanup run after a normal API response, at most every
`MAINTENANCE_INTERVAL_SECONDS` (default 300), guarded by a transaction-scoped advisory lock
and recorded in `job_runs`. `python -m app.jobs` runs the same code on demand.

**Why.** Free hosting has no background worker or cron. Reminders only matter when someone
is using the app, and expired workspaces can wait until the next visit. Deduplication
(one reminder per action, due date and kind) makes repeated runs harmless.

**Cost.** While the service sleeps, nothing runs. Expired data is removed on the first
request after waking, not on the minute.

## ADR-007 Release step on container start

**Decision.** The container runs `python -m app.release` before Uvicorn: `alembic upgrade
head` under a session advisory lock, then the baseline seed if it is missing.

**Why.** The free web plan has no pre-deploy hook. The lock makes concurrent starts safe;
idempotence makes restarts cheap.

**Cost.** Cold starts include a migration check (well under a second when there is nothing
to do). Use a direct, non-pooled database URL so the session lock is held on one connection.

## ADR-008 Risk matrix is illustrative

**Decision.** A 5×5 likelihood × severity matrix scored on the server: low 1–4, moderate
5–9, high 10–16, critical 20–25. Supervisors propose, HSE coordinators review. A new rating
is a new row; the latest one is "current", and a proposed high or critical rating is
flagged "needs review" until an HSE coordinator reviews it.

**Why.** Matches common construction practice and is easy to read. Computing the score on
the server keeps clients from submitting inconsistent bands.

**Cost.** Bands are a convention, not a standard. The UI labels the matrix "illustrative",
and the README lists its limitations.

## ADR-009 TypeScript 6.0 rather than 7

**Decision.** Pin TypeScript 6.0.x.

**Why.** At the time of writing, `typescript-eslint` 8 supports TypeScript up to 6.0. Type-aware
lint rules matter more than the new compiler. Dependabot ignores TypeScript minor and major
bumps, so the upgrade is a deliberate change.

## ADR-010 Runtime versions

**Decision.** Python 3.14, PostgreSQL 17, Node 24 LTS for the build stage only.

**Why.** All are current, supported releases with official slim or alpine images, and every
pinned dependency supports them. Dependabot ignores major (and, for Python, minor) runtime
bumps; those upgrades happen on purpose with a full CI run.

## ADR-011 No fast-refresh lint plugin

**Decision.** The ESLint config uses the core, TypeScript and React Hooks rules only.

**Why.** The fast-refresh plugin flagged deliberate patterns (modules exporting a component
plus helpers) without catching bugs. Hooks rules, including the React Compiler checks,
stay on with zero warnings allowed.

## ADR-012 Chart colours and table alternatives

**Decision.** Two series colours, blue `#257de0` and aqua `#00b894`, checked with a
colour-vision-deficiency validator. Single-measure charts use blue only. Risk bands use
the status colours plus a shape icon and a text label. Every chart has a *Table* toggle that
shows the same numbers, and the chart itself is hidden from assistive technology.

**Why.** The pair passes CVD separation. Aqua has low contrast against white, which the
validator flags, so identity never relies on colour alone: legends, labels and the table
carry it.

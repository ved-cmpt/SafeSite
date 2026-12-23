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

## ADR-013 Public statistics: published Alberta aggregates, committed as snapshots

**Decision.** The Research view uses one source family: Government of Alberta publications of
WCB-Alberta claims data for construction and construction trade services (the 2006–2010
report and the 2022, 2023 and 2024 sector overviews), under the Open Government Licence –
Alberta. A developer-run importer downloads the publisher PDFs from fixed URLs, checks their
SHA-256 hashes, parses the tables, checks every row against the published totals and writes
`snapshot.csv` plus `provenance.json`. The app reads only those committed files.

**Why.** The question (which type of fatality merits a closer review) needs counts that are
public, citable and stable. Fetching at request time would make the live site depend on
another server and its uptime. Snapshots with hashes make every number reproducible, and a
source version lets a saved finding notice when its data changed.

**Cost.** No exposure data exists by type of fatality, so the app shows counts and shares,
never rates. The publisher counts by a different year in each series and warns that annual
reports are not comparable, so the series are shown separately and never subtracted. Claims
cover only WCB-Alberta-insured work. Each of these limits is stated next to the answer and in
every exported file. Demo records and public statistics are never mixed in one aggregate.

## ADR-014 Office files generated per request with pure-Python libraries

**Decision.** The workbook (openpyxl), the Word report (python-docx), the PDF (fpdf2) and the
chart image (Pillow) are built in memory for each request from the same service functions the
screens use (`research.summary`, `dashboard.build`, `hazards.list_hazards`). Nothing is
stored, so nothing needs cleaning up. LibreOffice is used only in tests: in the
`office-files` CI job and the `infra/office` dev container.

**Why.** The free instance has 512 MB and one container. These libraries add no native
office suite; the API stayed under 210 MiB after 42 downloads in the production image. Sharing the metric functions
means a chart, its records, the workbook and the report cannot disagree, and tests check
exactly that, including after a filter change. Each workbook formula sits next to the
server's value with an OK/Check column, so a reader can see that the spreadsheet agrees with
the app.

**Cost.** openpyxl does not calculate formulas, so a file opened in a viewer that skips
recalculation shows the server value columns but blank formula cells until it recalculates.
The workbook asks for full recalculation on load, and CI recalculates it in LibreOffice and
fails on any error. Microsoft Excel itself has not been tested.

## ADR-015 PDF drawn directly, not converted from Word

**Decision.** The PDF report is laid out with fpdf2 from the same content model as the Word
report, not produced by converting the `.docx`.

**Why.** Conversion needs LibreOffice or Word on the server, which does not fit the free
instance. Building both formats from one `content()` function keeps the wording and numbers
identical, and tests compare them.

**Cost.** The two formats differ slightly in typography: the PDF uses the built-in Helvetica
font with Latin-1 text, so characters outside Latin-1 are replaced with close equivalents
(for example an en dash becomes a hyphen). Both formats are checked to be exactly two pages,
and the Word version is rendered in LibreOffice in CI to check that.

## ADR-016 Analysis export routes registered before the CSV route

**Decision.** `/exports/analysis-workbook` and `/exports/findings-report` are registered
before the existing `/exports/{report_key}` CSV route. Each requires an explicit `source`
(`research` or `demo`) or a saved `finding_id`, rejects filters that belong to the other
source (422), checks the role (403) and workspace (404), counts toward the per-workspace
export limit and is audited.

**Why.** FastAPI matches routes in order, so the generic CSV route would otherwise capture
the new paths. Requiring a source keeps the two populations apart by construction.

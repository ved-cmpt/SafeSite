# Progress

Status of the first release against the [product specification](PROJECT_SPEC.md).

## Phase 1: Foundation and vertical slice (done)

- [x] Monorepo: `frontend/`, `backend/`, `e2e/`, Docker Compose, Alembic migrations
- [x] Deterministic demo seed; isolated per-visitor workspaces; hashed opaque session tokens,
      HttpOnly/SameSite cookies, CSRF, rate limits, quotas, 2 h idle / 24 h maximum lifetime, cleanup
- [x] Server-side role and site authorization on every request, including object IDs and exports
- [x] Demo-only persona switching; landing page; app shell (sidebar, phone bottom bar and drawer)
- [x] Hazard register; 5×5 risk assessment scored on the server with kept history
- [x] Corrective actions with independent verification; audited, transactional, gated closure;
      optimistic concurrency (409 on stale versions)

## Phase 2: Complete product (done)

- [x] FR-01 Landing and navigation, guided demo
- [x] FR-02 Sites and hazard register (filters in the URL, archived sites keep history)
- [x] FR-03 Risk assessment (proposal and HSE review, initial and residual)
- [x] FR-04 Incidents and near misses with investigation and closure gate
- [x] FR-05 Versioned inspection templates, immutable snapshots, fail/N/A notes, finding dispositions
- [x] FR-06 Corrective and preventive actions (start, submit, verify, reject, cancel with disposition, reopen)
- [x] FR-07 Notification inbox; reminder job with dedupe; documents page; print views
- [x] FR-08 Overview dashboard and reports with the specified metric definitions; CSV exports
      with formula neutralisation, filter metadata and row cap
- [x] Audit history on every record
- [x] Full seed: 8 users, 4 sites, 24 hazards, 12 incidents, 6 inspections, 30 actions, 3 templates, edge cases
- [x] Accessibility (axe: 0 serious/critical), phone layouts, security limits
- [x] All three demo journeys end to end in the browser

## Phase 3: Release readiness (done)

- [x] Multi-stage, non-root production image serving the SPA and `/api/v1` with SPA fallback
- [x] Liveness (no database) and readiness checks; JSON logs with request IDs
- [x] Release step: migrations under an advisory lock, idempotent baseline seed
- [x] Reminders and cleanup without a paid worker (in-process, rate-limited, locked)
- [x] `.env.example`; production refuses default secrets without echoing values
- [x] Render blueprint and [$0 deployment guide](DEPLOYMENT.md) with database comparison
- [x] Real screenshots in the README and on the landing page
- [x] Landing page redesign: fixed nav with a phone drawer, framed product screenshots
      (2x AVIF/WebP with explicit sizes), problem/solution, four feature rows, five-step
      timeline, dashboard metric definitions, role cards, FAQ, closing band; Lighthouse
      performance 99 and 100 for accessibility, best practices and SEO, mobile and desktop
- [x] CI: frontend, backend on PostgreSQL, migrations from empty, image + browser suite,
      dependency audit, aggregate `ci-ok`; quiet Dependabot
- [x] Public deployment: [safesite-nxsc.onrender.com](https://safesite-nxsc.onrender.com)
      (Render free web service, Neon free Postgres; [runbook](DEPLOYMENT.md))

## Phase 4: Analysis, public statistics and Office files (done)

- [x] Entry points on the overview and the landing page for two guided paths: *Analyze
      trends* and *Review an inspection*
- [x] Drill-through from every chart segment and table row to exactly the records counted;
      incidents filterable by occurred or reported date; unavailable metrics shown as such
- [x] Initial and residual ratings side by side; explicit *Unassessed* state
- [x] Inspection finding trail (failed item → action → returns → verification) with a seeded
      worked example
- [x] Research view on published Alberta construction fatality claims: provenance, licence,
      hashed snapshots, data checks, counts with denominators, no rates
- [x] Versioned findings with stale-source warnings and refresh
- [x] Seven-sheet analysis workbook, two-page Word and PDF report, downloadable from Research,
      findings and the overview; example set in [`portfolio/SafeSite/`](../portfolio/SafeSite/)
- [x] Migration is additive; CI upgrades a database created and seeded by the previous
      release and checks every existing row is kept
- [x] Files recalculated and rendered in LibreOffice in CI

## Measured results

See [qa.md](qa.md): 176 backend tests, 42 frontend unit tests, 28 browser tests, Office
files recalculated and rendered in LibreOffice for 5 selections, axe 0 serious/critical
violations on 33 page states, Lighthouse 99/100/100/100 on the landing page (measured before
this release's entry links), 0 known vulnerable dependencies (one unreachable, unfixed Pillow
advisory ignored with a reason).

## Known limitations

- Evidence is metadata only; no files are stored.
- In-app notifications only; no email.
- Browser tests run in Chromium only.
- The risk matrix is illustrative (see the README).
- Free hosting sleeps when idle: the first visit after a quiet period takes up to a minute.
- Public statistics are counts, not rates (no exposure data), and cover WCB-Alberta claims only.
- The Office files were recalculated and rendered in LibreOffice; Microsoft Excel and Word
  were not available for testing.

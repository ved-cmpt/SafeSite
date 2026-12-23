# Quality assurance

Results below were **measured**, not estimated: locally on Windows 11 with Docker Desktop
(PostgreSQL 17 container, production image), and in GitHub Actions on `ubuntu-latest`.
Every command is the one CI runs, so the same results can be reproduced.

## Summary

| Area | Command | Result |
| --- | --- | --- |
| Backend lint | `ruff check .` · `ruff format --check .` | clean · 63 files formatted |
| Backend types | `mypy app` (strict) | no issues in 48 source files |
| Backend tests | `pytest` (PostgreSQL 17) | **135 passed** (53 s locally, 24 s in CI) |
| Frontend types | `npm run typecheck` | clean |
| Frontend lint | `npm run lint` (`--max-warnings 0`) | clean |
| Frontend tests | `npm test` (Vitest + Testing Library, jsdom) | **36 passed** in 4 files |
| Frontend build | `npm run build` | OK; entry chunk 146 kB gzip (the app shell, 25 kB, and every page load on demand); largest lazy chunk 123 kB gzip (dashboard charts) |
| Migrations | `alembic upgrade head` → `alembic check` → `downgrade base` → `upgrade head` on an empty database | OK, no model drift |
| Seed | `python -m app.seed` twice | identical counts both times: users 8, hazards 24, incidents 12, inspections 6, actions 30 |
| Image | `docker compose up --build --wait` | healthy; runs as uid 10001; refuses default secrets in production |
| Browser | `npx playwright test --project=desktop` against the production image | **22 passed** (66 s locally) |
| Accessibility | axe-core inside the browser suite, WCAG 2.0/2.1/2.2 A and AA tags | **0 serious, 0 critical** on 26 page states |
| Landing page | Lighthouse 13.9 against the production image, median of 3 runs | mobile: performance 99, accessibility 100, best practices 100, SEO 100 · desktop: 99, 100, 100, 100 |
| Dependencies | `npm audit --omit=dev --audit-level=high` · `pip-audit -r requirements.txt --strict` | 0 known vulnerabilities |
| CI | GitHub Actions, first run on `main` | all 6 jobs green: frontend 0.7 min, backend 1.1 min, migrations 0.5 min, image + browser 2.4 min, audit 0.2 min, `ci-ok` |

## Backend tests (135)

Run against a real PostgreSQL database (`TEST_DATABASE_URL`), because the constraints,
triggers, advisory locks and timezone arithmetic are part of what is being tested.

| File | What it proves |
| --- | --- |
| `test_health_and_security.py` | Liveness needs no DB; readiness checks it without leaking details; security headers and request IDs (malformed IDs replaced); standard JSON error for unknown API paths; payload cap; `field_errors` on validation; production refuses unsafe settings, accepts real ones and normalises `postgres://` URLs, and never echoes secret values; forwarded addresses trusted only for configured proxy hops |
| `test_sessions.py` | Token stored only as a hash; HttpOnly cookie; custom header required to create a session; missing or forged CSRF rejected; persona switch changes the role on the server, roles in request bodies are ignored, personas from another workspace are not found; idle and absolute expiry; foreign-key-safe purge; reset and logout affect only this visitor; session, write and record limits |
| `test_isolation.py` | A second visitor cannot read, change or link to the first visitor's records by ID (404); exports and reports are workspace-scoped; site IDs from another workspace are rejected; notifications are private to their recipient |
| `test_permissions.py` | Workers see only their own reports and cannot report on other sites; archived sites reject new records but keep history; supervisors are site-scoped; workers cannot triage, assess, export or see analytics; admins make no safety decisions; only admins manage sites and people; templates are HSE/admin; audit history needs access to the record; `/me` permissions per role |
| `test_risk.py` | Band boundaries; out-of-range values rejected by the API and the database; score derived on the server and history kept; residual needs an initial rating; triage needs a rating; high ratings need HSE review and notify; HSE ratings are reviewed on save |
| `test_hazards_and_actions.py` | Drafts vs. submission validation; no future observation times; sequential references; no edits after submission (amendments audited); void and reopen; the full hazard-to-closure flow with each gate; action owner must belong to the site; exactly one source (API and DB); only the owner submits; supervisors and completers cannot verify (API and DB); rejection and cancel rules; stale version → 409; reassignment history; overdue in workspace-local time |
| `test_incidents_and_inspections.py` | Submission lock; investigation summary required; closure gate; HSE-only "no action required"; fail/N/A notes; required-items gate; review needs dispositions; immutable template versions (DB trigger) |
| `test_notifications_and_audit.py` | Reminder dedupe (first run creates 2, second creates 0); a changed due date creates a new reminder; inbox read/read-all; audit rows carry request ID, before/after; audit is append-only; a failed transition writes nothing |
| `test_reports.py` | Spreadsheet-formula neutralisation; inclusive/exclusive local date boundaries; each FR-08 metric definition on hand-built data; pass rate excludes N/A; export metadata, synthetic label, row cap; export rate limit |
| `test_seed.py` | Deterministic content for a fixed "now"; required counts and edge cases; every seeded record satisfies its own gates; reset reproduces the same shape |
| `test_release.py` | Release step migrates and seeds once, is idempotent across restarts, and can skip seeding |

## Frontend tests (36)

| File | Covers |
| --- | --- |
| `lib/lib.test.ts` | Risk band boundaries, label fallbacks, calendar dates never shift across timezones, "today" in workspace time, query building, CSRF header on writes only, error envelope, network failures |
| `components/components.test.tsx` | Risk chip always has text; "needs review" flag; 25-cell matrix of labelled buttons; field hint/error wiring with `aria-invalid`; status wording; confirm dialog validates minimum reason length and keeps the server's error |
| `features/features.test.tsx` | Transition bar shows only allowed commands, sends `expected_version`, shows success only after the server confirms, explains a 409; hazard form validation, active-site filtering, submit payload, admin message |
| `features/lists.test.tsx` | Loading → empty state, error with retry, filters read from the URL and sent to the API, export link only for roles allowed to export, chart ↔ table toggle |

## Browser tests (22)

Playwright (Chromium) against the production Docker image with relaxed rate limits.

| Spec | Scenario |
| --- | --- |
| `hazard-journey` | Worker reports → supervisor reviews, rates, requires action, assigns; closure refused while unverified → worker completes → HSE verifies → supervisor requests closure (no Close button for them) → HSE closes; history lists every step |
| `hazard-journey` | The HSE coordinator who completed an action has no Verify button and sees why |
| `inspection-journey` | Schedule → fail an item (note required) → submit → review refused until the failure has a disposition → linked action → review → close refused → action completed and verified → inspection closes |
| `incident-journey` | Incident → review → investigation summary → action → require action → completed → verified → sent to verification → closed |
| `incident-journey` | Near miss → supervisor cannot choose "no action"; HSE must give a 20+ character reason → closed |
| `dashboard-and-export` | New hazard increments *Open hazards*; *Overdue actions* drills through to the same count; CSV has the synthetic label, filters and exact row count, and no formula-leading cells |
| `isolation` | Two browser contexts: a record created in one is absent from the other's list and shows *Page not found* by URL |
| `mobile` (375 and 768 px) | Bottom-bar report flow; lists render as cards; drawer navigation; no horizontal overflow at any tested width |
| `keyboard` | Start the demo, focus search with `/`, pick a result with the arrow keys and open it using only the keyboard; dialogs trap focus and close with Escape |
| `landing` | Nav links reach their sections and the bar turns solid on scroll; the phone drawer traps focus, closes with Escape and moves focus to the chosen section; FAQ answers open and close by mouse and keyboard; the hero button opens a demo workspace and the page then offers to continue it |
| `landing` (375, 768, 1280, 1440 px) | No horizontal overflow; every visible image loads at its own aspect ratio; the hero phone overlaps only the dashboard screenshot's gutter; axe clean |
| `accessibility` | axe scans (below) |

### Accessibility scans

`@axe-core/playwright` with tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`.
A serious or critical violation fails the test. **Result: 0 serious, 0 critical.**

Page states scanned (26): landing (default, and at 375, 768, 1280 and 1440 px), landing nav
drawer open, landing with an FAQ answer open; overview; hazard register; report-hazard form; incidents;
inspections; actions; reports; notifications; templates; documents; sites; hazard detail;
risk-rating dialog with the matrix open; action detail; incident detail; inspection detail;
people (as admin); phone overview; phone report form.

Issues found and fixed along the way: chart SVGs exposing focusable unlabelled elements
(charts now hidden from assistive technology, with table views); a persona button whose
accessible name did not start with its visible text; low-contrast score text; a scrollable
report region that was not keyboard-focusable; a chart toggle whose accessible name ran two
words together.

Manual checks: every flow above was also used at 375, 768 and 1280 px wide; focus is always
visible; no information is conveyed by colour alone.

## Landing page (Lighthouse)

Lighthouse 13.9.1 (Chromium 1259, headless) against `http://localhost:8000/` served by the
production image. Three runs per mode; median shown. Mobile uses Lighthouse's default
simulated slow 4G and 4× CPU slowdown; desktop uses `--preset=desktop`.

| Mode | Performance | Accessibility | Best practices | SEO | FCP | LCP | TBT | CLS | Speed Index |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Mobile | **99** (99, 99, 100) | **100** | **100** | **100** | 1.1 s | 1.1 s | 100 ms | 0.001 | 1.4 s |
| Desktop | **99** (99, 99, 99) | **100** | **100** | **100** | 0.3 s | 0.9 s | 0 ms | 0 | 0.5 s |

What made the difference: the app shell loads only when a visitor opens `/app`; screenshots
are AVIF with WebP fallbacks, sized per viewport with `srcset` and given explicit dimensions;
everything below the hero is lazy; a first-time visitor sends no `/me` request (it used to
log a 401); `/robots.txt` is a real file instead of the app's HTML.

## Performance (warm, local Docker)

Median of 7 requests against a seeded visitor workspace, `127.0.0.1`, production image:

| Request | Median | Max |
| --- | --- | --- |
| `POST /demo/sessions` (creates and seeds a workspace) | 203 ms | n/a |
| `GET /me` | 12 ms | 12 ms |
| `GET /dashboard` (90-day range) | 38 ms | 40 ms |
| `GET /hazards?status=open` | 17 ms | 18 ms |
| `GET /actions?status=open` | 17 ms | 18 ms |
| `GET /incidents` · `GET /inspections` | 16 · 17 ms | 18 · 19 ms |
| `GET /exports/hazards` (CSV) | 22 ms | 24 ms |

Storage: about 0.25 MB per visitor workspace (35 MB for 116 workspaces including fixed overhead).
Free-tier cold starts are dominated by the host waking the container, not by the app.

## Known gaps

- Browser tests run in Chromium only. Firefox and WebKit were not part of this run.
- The entry JavaScript chunk is 458 kB before compression (146 kB gzip), mostly React, the
  router and TanStack Query; the app shell and every page are loaded on demand. The dashboard
  chunk (charts) is 123 kB gzip. Vendor splitting is a possible follow-up.
- Evidence is metadata only: the demo stores no uploaded files by design.
- No load testing beyond the warm-request measurements above.

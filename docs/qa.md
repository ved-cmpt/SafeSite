# Quality assurance

Results below were **measured**, not estimated: locally on Windows 11 with Docker Desktop
(PostgreSQL 17 container, production image), and in GitHub Actions on `ubuntu-latest`.
Every command is the one CI runs, so the same results can be reproduced.

## Summary

| Area | Command | Result |
| --- | --- | --- |
| Backend lint | `ruff check .` · `ruff format --check .` | clean · 91 files formatted |
| Backend types | `mypy app` (strict) | no issues in 68 source files |
| Backend tests | `pytest` (PostgreSQL 17) | **176 passed** (109 s locally) |
| Frontend types | `npm run typecheck` | clean |
| Frontend lint | `npm run lint` (`--max-warnings 0`) | clean |
| Frontend tests | `npm test` (Vitest + Testing Library, jsdom) | **42 passed** in 5 files |
| Frontend build | `npm run build` | OK; entry chunk 146 kB gzip (the app shell, 25 kB, and every page load on demand); largest lazy chunk 123 kB gzip (dashboard charts); Research 5.2 kB gzip |
| Migrations | `alembic upgrade head` → `alembic check` → `downgrade base` → `upgrade head` on an empty database | OK, no model drift |
| Upgrade from the previous release | CI: create and seed a database with `main`, fingerprint every table (`tests/migration_upgrade.py snapshot`), upgrade with this branch, run the release step, `verify` | every existing row kept (locally: 20 tables, 604 rows unchanged; the new `finding` table empty) |
| Seed | `python -m app.seed` twice | identical counts both times: users 8, hazards 24, incidents 12, inspections 6, actions 30 |
| Image | `docker compose up --build --wait` | healthy; runs as uid 10001; refuses default secrets in production |
| Browser | `npx playwright test --project=desktop` against the production image | **28 passed** (1.6 min locally) |
| Office files | `python tests/office_check.py --work .office-work` in the `infra/office` container (LibreOffice 26.8 + poppler), and the `office-files` CI job | **passed, 5 variants**: every workbook recalculated with 0 formula errors and every check OK; Word and PDF reports exactly 2 pages each |
| Accessibility | axe-core inside the browser suite, WCAG 2.0/2.1/2.2 A and AA tags | **0 serious, 0 critical** on 33 page states |
| Landing page (before the guided-path links) | Lighthouse 13.9 against the production image, median of 3 runs | mobile: performance 99, accessibility 100, best practices 100, SEO 100 · desktop: 99, 100, 100, 100 |
| Dependencies | `npm audit --omit=dev --audit-level=high` · `pip-audit -r requirements.txt --strict` | 0 known vulnerabilities, 1 advisory ignored with a reason (below) |
| CI | GitHub Actions, first run on `main` | all 6 jobs green: frontend 0.7 min, backend 1.1 min, migrations 0.5 min, image + browser 2.4 min, audit 0.2 min, `ci-ok` |

## Backend tests (176)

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
| `test_research.py` | Subtotals not double counted; a suppressed value stays unknown, never zero; incomparable periods show no percentage change; validation logs duplicates, units, periods and bad values; snapshots follow the data contract; empty and invalid selections; the bundled Alberta data reconcile with the published totals; the answer from the real numbers; series with different counting bases cannot be mixed; the API and its role check |
| `test_findings.py` | Numbers computed on the server (93 / 137 / 67.9 %); validation; operational findings; edit with revision check; refresh as a new version when the source changes; role 403; workspace isolation; walkthrough records in `/me` |
| `test_drillthrough.py` | Every chart segment's count equals the list it opens (site and narrow period too); research does not change metrics; incidents by occurred or reported date |
| `test_walkthrough.py` | The worked example shows a return and independent verification; the starting record moves through its gate; trails are private to the workspace; workers see trails only for their own inspections |
| `test_exports.py` | Seven sheets in order, tables, frozen headers, typed numbers, visible formulas, no macros; server values equal `/research/summary` and `/dashboard`; after a filter change every file has the new numbers and none of the old; incomparable series show no change; empty selection gives no table, no chart and an explanation; long category names and unknown values; formula-looking text stored as text; a saved finding's files; another visitor gets 404, a worker 403, mixed sources 422, the hourly limit 429; 2 PDF pages; neutral metadata in all three formats; the app never decodes images |

## Frontend tests (42)

| File | Covers |
| --- | --- |
| `lib/lib.test.ts` | Risk band boundaries, label fallbacks, calendar dates never shift across timezones, "today" in workspace time, query building, CSRF header on writes only, error envelope, network failures |
| `components/components.test.tsx` | Risk chip always has text; "needs review" flag; 25-cell matrix of labelled buttons; field hint/error wiring with `aria-invalid`; status wording; confirm dialog validates minimum reason length and keeps the server's error |
| `features/features.test.tsx` | Transition bar shows only allowed commands, sends `expected_version`, shows success only after the server confirms, explains a 409; hazard form validation, active-site filtering, submit payload, admin message |
| `features/lists.test.tsx` | Loading → empty state, error with retry, filters read from the URL and sent to the API, export link only for roles allowed to export, chart ↔ table toggle |
| `features/analysis.test.tsx` | Initial and residual ratings side by side, unassessed never shown as low; finding evidence links and share text; export links carry exactly the selection, including an explicitly empty one |

## Browser tests (28)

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
| `analysis` | A chart segment opens exactly the records it counts, with the same filters |
| `analysis` | Analyze trends through the guide: research answer, 55 of 75 after unticking 2024, the 2006–2010 series (131 of 254), saved finding, reopened evidence |
| `analysis` | Review an inspection through the guide with persona switches: complete, return, fix, verify independently, close, read the finding trail |
| `analysis` | Research and Findings are hidden from workers and the API refuses them |
| `analysis` | The landing page opens a guided path directly |
| `analysis` | Excel, Word and PDF download from Research after a filter change; an explicitly empty selection reaches the server as empty |
| `accessibility` | axe scans (below) |

### Accessibility scans

`@axe-core/playwright` with tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`.
A serious or critical violation fails the test. **Result: 0 serious, 0 critical.**

Page states scanned (33): landing (default, and at 375, 768, 1280 and 1440 px), landing nav
drawer open, landing with an FAQ answer open; overview; hazard register; report-hazard form; incidents;
inspections; actions; reports; research; findings; notifications; templates; documents; sites;
hazard detail; risk-rating dialog with the matrix open; action detail; incident detail;
inspection detail; people (as admin); phone overview; phone report form; phone research;
research after a filter change; finding detail; findings list with a saved finding; inspection
with its finding trail.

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

## Office files

The workbook and both report formats are checked three ways.

1. **Structure and numbers** (`backend/tests/test_exports.py`, part of `pytest`). openpyxl,
   pypdf and python-docx read the files back. Tests compare the server value columns with
   `/research/summary` and `/dashboard` for the same filters, change the filters and check
   that the new numbers appear and the old ones do not, and check the edge cases listed
   above.
2. **A real spreadsheet engine** (`backend/tests/office_check.py`). It downloads the files
   through the API for five selections (research default, 2006–2010, 2022–2023, an empty
   selection and the demo records), recalculates each workbook with LibreOffice
   (`soffice --headless --convert-to xlsx`), then fails on any `#REF!`, `#NAME?`, `#VALUE!`,
   `#DIV/0!` or similar error and on any check cell that is not OK. It renders the Word report
   to PDF with LibreOffice and requires exactly two pages for both report formats.

   ```bash
   docker build -f infra/office/Dockerfile -t safesite-office .
   docker run --rm --network safesite_default \
     -e DATABASE_URL=postgresql+psycopg://safesite:safesite@db:5432/safesite_office \
     -v "$PWD:/work" safesite-office \
     sh -c "alembic upgrade head && python tests/office_check.py --work /work/.office-work --portfolio /work/portfolio/SafeSite"
   ```

   Result (local and in the `office-files` CI job):

   ```
   research-default     pages docx=2 pdf=2 problems=0
   research-2006-2010   pages docx=2 pdf=2 problems=0
   research-filtered    pages docx=2 pdf=2 problems=0
   research-empty       pages docx=2 pdf=2 problems=0
   demo                 pages docx=2 pdf=2 problems=0
   office check: passed (5 variants)
   ```
3. **By eye.** The page images and the Dashboard screenshot in
   [`portfolio/SafeSite/`](../portfolio/SafeSite/) were produced by that run (pdftoppm) and
   reviewed for overlap, truncation and readability.

Metadata: in all three formats the author or creator and the application are "SafeSite" and
the company is empty. Every file was searched for library names and for private or
attribution terms: none found.

**Not tested: Microsoft Excel and Word.** They were not available. The workbook uses only
SUMIFS, COUNTIFS, SUMPRODUCT, COUNTA and IF, Excel tables and bar charts, and asks for full
recalculation on load. Behaviour in Excel itself (the look of charts, column widths, and
Protected View, which shows the server values until editing is enabled) is unverified.

### Export latency (warm, local Docker, production image)

Median of 7 requests, one visitor per file type:

| Request | Median | Max | Size |
| --- | --- | --- | --- |
| `analysis-workbook?source=research` | 105 ms | 183 ms | 29 kB |
| `findings-report?source=research&format=docx` | 202 ms | 214 ms | 77 kB |
| `findings-report?source=research&format=pdf` | 231 ms | 296 ms | 47 kB |
| `analysis-workbook?source=demo` | 234 ms | 358 ms | 31 kB |
| `findings-report?source=demo&format=docx` | 314 ms | 381 ms | 88 kB |
| `findings-report?source=demo&format=pdf` | 321 ms | 373 ms | 63 kB |

API memory after these 42 downloads: 205 MiB (idle after start: 88 MiB). The free instance
has 512 MB. An eleventh download within an hour from the same visitor returns 429, as
configured (`DEMO_MAX_EXPORTS_PER_HOUR=10`).

### Dependency audit exception

`pip-audit` reports CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9) in Pillow: ImageMath integer
divide and modulo can crash on a crafted TIFF. Every Pillow release is affected and none has
a fix. SafeSite only draws a chart onto a new blank image. It never opens an image and never
calls ImageMath, and `test_the_app_never_decodes_images_or_uses_image_math` fails if that
changes. CI ignores this one advisory by ID (`--ignore-vuln`); remove the exception when
Pillow ships a fix.

## Known gaps

- Browser tests run in Chromium only. Firefox and WebKit were not part of this run.
- The entry JavaScript chunk is 458 kB before compression (146 kB gzip), mostly React, the
  router and TanStack Query; the app shell and every page are loaded on demand. The dashboard
  chunk (charts) is 123 kB gzip. Vendor splitting is a possible follow-up.
- Evidence is metadata only: the demo stores no uploaded files by design.
- The Office files were checked in LibreOffice, not in Microsoft Excel or Word.
- No load testing beyond the warm-request measurements above.

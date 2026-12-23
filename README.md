# SafeSite

[![CI](https://github.com/ved-cmpt/SafeSite/actions/workflows/ci.yml/badge.svg)](https://github.com/ved-cmpt/SafeSite/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Construction safety findings, followed through to verified closure.** SafeSite brings hazard
reports, incidents and near misses, template-based inspections and corrective actions into one
place. Every finding gets an owner, a due date, an independent check and a history nobody can
quietly rewrite.

**Live demo:** [safesite-nxsc.onrender.com](https://safesite-nxsc.onrender.com). The free host sleeps when idle, so the first visit
can take about 50 seconds to wake up. You can also run it locally in two commands (below).

> All data in SafeSite is fictional and generated. It is a demonstration product, not a
> compliance system. In a real emergency, follow your site's emergency procedures.

![Overview dashboard for an HSE coordinator: open hazards, overdue actions, verified closure rate, inspection pass rate and charts with table views](docs/screenshots/overview-desktop.png)

## The problem

On many construction sites, hazards live on paper cards, inspections in one spreadsheet and
incidents in another. Findings get written down, then lost between shifts. Nobody can say which
fixes were actually checked, and closing a record is a matter of editing a cell.

SafeSite makes the follow-through the product:

- **One register per record type**, scoped to the sites each person works on.
- **Risk is rated on a 5×5 matrix** on the server; every rating is kept, never overwritten.
- **Corrective actions have a lifecycle** (assigned → in progress → submitted → verified).
  Verification must come from an HSE coordinator who neither owns nor completed the work.
- **Closure is gated.** A hazard, incident or inspection cannot close while a required action
  is unverified, and closure is an HSE decision.
- **Every change is audited** with who, when, before/after and a request ID.

## 60-second walkthrough

1. Open the [live demo](https://safesite-nxsc.onrender.com) and press **Try the demo**. You
   get a private, fictional workspace as Priya Raman, HSE coordinator.
2. On **Overview**, click a segment of any chart (or a link under it). The list that opens
   has the same filters and exactly the count the chart showed.
3. Open **Research**. The answer reads *Occupational disease or illness: 93 of 137 (67.9%)
   in 2022–2024*, with the source, the data checks and what could change the answer. Untick
   2024 and it becomes 55 of 75.
4. Press **Save as finding**. The finding keeps its filters and source version, and
   **Reopen evidence** brings the same selection back.
5. Press **Excel**, **Word** or **PDF** to download the analysis workbook or the two-page
   report for the current selection.
6. Back on **Overview**, choose **Review an inspection** to follow a failed item through a
   corrective action, a returned submission and independent verification.

The [example files](portfolio/SafeSite/) show the workbook and the report without running
anything.

## Analysis, public statistics and Office files

**Two journeys** start from the overview (and from the landing page): *Analyze trends*, from
a chart to the records behind it and then to public statistics and a saved finding; and
*Review an inspection*, from a failed checklist item to a verified corrective action.

**Drill-through.** Every chart segment and table row links to the list it counts, with the
same site, dates, category and status scope. Incidents can be filtered by the date they
occurred or the date they were reported. A metric with nothing to measure shows
*Unavailable*, not 0 %. Initial and residual risk ratings sit side by side, and a hazard
without a rating says *Unassessed*, never *Low*.

**Research** shows published aggregate counts kept apart from the demo workspace:

| | |
| --- | --- |
| Datasets | *Construction fatality claims by type, Alberta* (2006–2010 and 2022–2024) and *by sub-sector* (2006–2010) |
| Publisher | Government of Alberta, from WCB-Alberta claims data |
| Licence | [Open Government Licence – Alberta](https://open.alberta.ca/licence) |
| Unit | Fatality claims accepted by WCB-Alberta |
| Question | Which type of fatality merits a closer review first? |
| Answer (default selection) | Occupational disease or illness: 93 of 137 claims (67.9%) in 2022–2024. In the separate 2006–2010 report it was 131 of 254 (51.6%). |

Limits, stated in the app, the workbook and the report:

- **Counts, not rates.** No exposure data (hours worked) by type, so nothing here is a risk
  level or a rate.
- **Accepted claims only.** Employers and workers outside WCB-Alberta coverage are missing,
  and claims are counted by the year the publisher used: the year the claim was accepted in
  2006–2010 and the year of the fatality in 2022–2024. The two series are never added
  together or compared as a percentage change.
- **The publisher's industry grouping** ("construction and construction trade services"),
  not NAICS.
- **Each annual overview is its own series.** The publisher notes that counts change as
  claims are processed.

**Data refresh.** The snapshots in `backend/app/research/data/` are rebuilt by a developer,
never by the web app:

```bash
cd backend && python -m app.research.importers.alberta --raw-dir ../.research-raw --download
```

The importer downloads four publisher PDFs from fixed URLs, checks their SHA-256 hashes
against `provenance.json`, parses the tables and checks every row against the published
totals. If a file has changed upstream it stops, so the definitions can be re-read before the
snapshot is replaced. A saved finding notices when its source version changes and offers
**Refresh as new version**. Old versions are kept.

**Findings** are versioned proposals for a qualified person to review: question, evidence
(numerator, denominator, source version, filters), uncertainty, proposed follow-up and how it
would be verified. They never create hazards, actions or ratings.

**Office files.** On Research, on a saved finding and on the overview, supervisors, HSE
coordinators and the demo administrator can download:

| File | Contents |
| --- | --- |
| `SafeSite_Analysis.xlsx` | Start Here, Source Data, Clean Data, Quality Checks, Dashboard, Risk Review, Follow-up. Excel tables with filters and frozen headers; counts and shares are visible formulas over Clean Data, with the server's values and an OK/Check column next to them; no macros |
| `SafeSite_Findings.docx` / `.pdf` | Two pages. Page 1: question, strongest supported finding, labelled chart, source. Page 2: limitations, then prioritized actions with owner role, rationale and follow-up measure. Every number cites its sheet and table |

To export: choose the selection (Research filters, or sites and dates on the overview), then
press **Excel**, **Word** or **PDF**. Each file is built from the same functions as the screen,
for one source at a time: public statistics and demo records are never combined. Files are
generated per request and not stored. When a selection has nothing to show, the report says
so instead of drawing an empty chart.

## Screenshots

| Hazard with risk rating, actions and history | Action awaiting independent verification |
| --- | --- |
| ![Hazard detail: High 16 risk chip with shape icon, two corrective actions, evidence and an audit history](docs/screenshots/hazard-detail-desktop.png) | ![Action detail: progress steps, completion note and Verify / Reject buttons](docs/screenshots/action-detail-desktop.png) |
| **Inspection with failed items needing a disposition** | **Reports with filters and CSV export** |
| ![Inspection: failed items with notes, a linked action, and the review gate message](docs/screenshots/inspection-desktop.png) | ![Reports: hazard register preview with readable labels and a synthetic-data notice](docs/screenshots/reports-desktop.png) |

<p>
  <img src="docs/screenshots/report-hazard-phone.png" width="240" alt="Reporting a hazard on a phone: large fields and a sticky Submit report button">
  <img src="docs/screenshots/worker-home-phone.png" width="240" alt="Worker home on a phone: my open actions and my recent reports">
  <img src="docs/screenshots/actions-phone.png" width="240" alt="Corrective actions on a phone as cards with overdue labels and status badges">
</p>

The public landing page explains the product with these same screens
([full page](docs/screenshots/landing-desktop-full.png) ·
[phone](docs/screenshots/landing-mobile.png)):

![Landing page: the tagline "Every safety finding, followed through to verified closure.", Try the demo and See how it works buttons, and the overview dashboard in a browser frame with the phone report form beside it](docs/screenshots/landing-desktop.png)

More: [hazard register](docs/screenshots/hazard-register-desktop.png).

| Research: answer, source and data checks | Saved finding with its evidence and downloads |
| --- | --- |
| ![Research page: dataset and filters, the answer 93 of 137 (67.9%) with limits and next data checks, the source panel, and Excel, Word and PDF download buttons](docs/screenshots/research-desktop.png) | ![Finding FND-0001: 93 of 137 (67.9%), proposed review, source version and filters, versions, and download buttons](docs/screenshots/finding-desktop.png) |
| **Inspection finding trail** | **Two-page report (page 1)** |
| ![Inspection with a failed electrical item, its corrective action returned once by the verifier and then independently verified](docs/screenshots/inspection-trail-desktop.png) | ![Findings report page 1: question, strongest finding, labelled bar chart and source](portfolio/SafeSite/findings-pdf-page-1.png) |

## Run it locally

Requirements: Docker with Compose.

```bash
docker compose up --build                            # PostgreSQL + the production image on http://localhost:8000
docker compose run --rm api alembic upgrade head     # apply migrations (the container also does this on start)
docker compose run --rm api python -m app.seed       # (re)create the baseline reference workspace
```

Open <http://localhost:8000> and press **Try the demo**. Each visitor gets a private workspace
cloned from the deterministic seed.

### Development mode

```bash
# database only
docker compose up -d db

# API (Python 3.14)
cd backend
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload                        # API docs: http://127.0.0.1:8000/api/docs

# web (Node 24), in another terminal
cd frontend
npm ci
npm run dev                                          # http://localhost:5173, proxies /api to :8000
```

### Checks

```bash
cd backend  && ruff check . && ruff format --check . && mypy app && pytest     # needs the db service
cd frontend && npm run typecheck && npm run lint && npm test && npm run build
cd e2e      && npm ci && npx playwright install chromium && npx playwright test --project=desktop
```

The browser suite runs against a live instance (default `http://localhost:8000`, override with
`E2E_BASE_URL`). It opens many demo sessions, so start the stack with relaxed limits:
`RATE_LIMIT_SESSIONS_PER_HOUR=1000 RATE_LIMIT_WRITES_PER_MINUTE=1000 docker compose up --build`.
`npx playwright test --project=screenshots` regenerates the images in this README.

## Architecture

```mermaid
flowchart LR
    B["Browser<br/>React + TypeScript SPA"] -- "same origin · cookie session · CSRF header" --> W
    subgraph W["One container"]
        direction TB
        F["FastAPI /api/v1<br/>Pydantic schemas"] --> S["Services<br/>rules · permissions · audit"]
        X["Static SPA + fallback"]
        M["Maintenance runner<br/>reminders · cleanup"]
    end
    S --> P[("PostgreSQL 17<br/>composite FKs · triggers")]
    M --> P
```

- **Frontend:** React 19, TypeScript (strict), Vite, React Router, TanStack Query, React Hook
  Form + Zod, Tailwind CSS 4, Radix primitives, Lucide icons, Recharts.
- **Backend:** Python 3.14, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic, psycopg 3, Uvicorn.
- **Database:** PostgreSQL. Every business row carries `workspace_id` and every foreign key is
  composite, so records cannot reference another workspace even by mistake. Triggers stop
  audit events, risk ratings and template versions from being edited.
- **Delivery:** one multi-stage, non-root Docker image; Docker Compose locally; GitHub Actions
  CI; a Render blueprint for free hosting.

Details: [architecture](docs/architecture.md) · [decisions (ADRs)](docs/decisions.md) ·
[design notes](docs/design.md) · [product spec](docs/PROJECT_SPEC.md).

## Roles

Checked on the server on every request, including object IDs and exports. Records outside your
sites return 404; actions your role cannot take return 403. Hidden buttons are a convenience,
not the security boundary.

| Capability | Worker | Supervisor | HSE coordinator | Demo admin |
| --- | :-: | :-: | :-: | :-: |
| Report hazards, incidents, near misses | ✓ | ✓ | ✓ | — |
| See records | own reports + own actions | assigned sites | assigned sites | all sites |
| Triage, investigate, require action | — | ✓ | ✓ | — |
| Propose a risk rating | — | ✓ | ✓ (reviewed on save) | — |
| Review a high/critical rating | — | — | ✓ | — |
| Assign and edit corrective actions | — | ✓ | ✓ | — |
| Work on an action assigned to you | ✓ | ✓ | ✓ | — |
| Verify an action | — | — | ✓ if not owner or completer | — |
| Close records, decide "no action required" | — | — | ✓ | — |
| Schedule and run inspections | — | ✓ | ✓ | view |
| Manage inspection templates | — | — | ✓ | ✓ |
| Dashboard, reports, CSV export | — | ✓ | ✓ | ✓ |
| Research, findings, workbook and report downloads | — | ✓ | ✓ | ✓ (cannot save findings) |
| Manage sites and people | — | — | — | ✓ |

## Demo in five minutes

Personas switch from the profile button at the bottom left (phone: **More**).

1. **Jamie Okafor (worker)** → **Report hazard** → fill four fields → **Submit report**.
2. **Elena Sorensen (supervisor)** → open it → **Start review** → **Rate risk** (pick a matrix
   cell) → **Require action** → **Add action** for Jamie. *Ready for closure* is refused: the
   action isn't verified.
3. **Jamie** → open the action → **Start work** → **Submit for verification**.
4. **Priya Raman (HSE)** → **Verify**. (Switch to **Marcus Hale** and open *Paint pedestrian
   walkway…* to see that the person who completed an action cannot verify it.)
5. **Elena** → **Ready for closure**. **Priya** → **Close**. The history shows every step.
6. **Overview** reflects it; **Actions → Export CSV** downloads the filtered list.

The full script, including the inspection and incident journeys:
[docs/demo-script.md](docs/demo-script.md).

## Risk matrix: what it is and isn't

Likelihood (1–5) × severity (1–5), scored on the server: **Low** 1–4, **Moderate** 5–9,
**High** 10–16, **Critical** 20–25. Bands always show as text with a shape icon, never colour
alone.

Limitations, stated plainly:

- The matrix is **illustrative**. Bands are a common convention, not a standard, and are not
  calibrated to any organisation's risk appetite.
- Multiplying two ordinal scales is a simplification: a 4 is not "twice" a 2, and very
  different hazards can share a score.
- One rating describes one scenario. It does not capture exposure frequency, number of people
  affected or the reliability of controls.
- Ratings are judgements. SafeSite records who made them, why and who reviewed them, but cannot
  make them correct.
- The audit trail is application-level integrity, not a tamper-proof compliance record.

## Configuration

All settings are environment variables; [`.env.example`](.env.example) lists them with safe
placeholders. The important ones:

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_ENV` | `development` | `production` enables secure cookies and refuses unsafe settings |
| `DATABASE_URL` | local Compose database | PostgreSQL URL (`postgres://` is accepted) |
| `SESSION_SECRET` | development placeholder | 32+ random characters in production; keys token and IP hashes |
| `PUBLIC_BASE_URL` | `http://localhost:8000` | Must be HTTPS in production |
| `DEMO_SESSION_TTL` / `DEMO_SESSION_MAX_AGE` | `7200` / `86400` | Idle and absolute demo lifetime (seconds) |
| `DEMO_MAX_RECORDS` / `DEMO_MAX_EXPORTS_PER_HOUR` | `100` / `10` | Per-workspace quotas |
| `RATE_LIMIT_SESSIONS_PER_HOUR` / `RATE_LIMIT_WRITES_PER_MINUTE` | `20` / `60` | Abuse limits |
| `EXPORT_ROW_CAP` | `5000` | Maximum rows in a CSV export or a workbook's record sheets |
| `TRUSTED_PROXY_HOPS` | `0` | Proxies whose `X-Forwarded-For` entries are trusted (Render: 1) |
| `MAINTENANCE_INTERVAL_SECONDS` | `300` | Minimum gap between reminder/cleanup runs |

In production the app refuses to start with a short or placeholder secret, a local database
URL or a non-HTTPS base URL, and the error never echoes the values.

## Security and privacy

- Opaque 256-bit session tokens, stored only as keyed hashes; HttpOnly, SameSite cookies
  (Secure in production); CSRF header on every state change.
- Per-visitor workspaces; sessions expire after 2 hours idle or 24 hours; expired workspaces
  are purged.
- Rate limits on session creation, writes and exports; request size cap; strict CSP and
  security headers; no stack traces to visitors; structured logs without bodies or tokens.
- CSV cells that could run as spreadsheet formulas are neutralised; exports state their
  filters, generation time, row count and a synthetic-data label.
- Workbook text that looks like a formula is stored as text; the workbook has no macros and
  no links to other workbooks (only the publisher's https source links). Files carry neutral properties (author "SafeSite", no company) and are
  generated per request, never stored. Exports never fetch anything named by the visitor.

## Quality

Measured on the final commit; commands and details in [docs/qa.md](docs/qa.md).

| Suite | Result |
| --- | --- |
| Backend: pytest on PostgreSQL 17 | **176 passed** (permissions, cross-workspace isolation incl. exports, every business gate with a negative test, concurrency, CSV and spreadsheet formula injection, sessions, rate limits, reminders, seed determinism, release step, research validation, drill-through counts, findings, and workbook/report numbers after filter changes) |
| Backend: Ruff, mypy (strict) | clean, 68 source files |
| Frontend: Vitest + Testing Library | **42 passed** |
| Frontend: typecheck, ESLint (0 warnings), build | clean |
| Browser: Playwright (Chromium) against the production image | **28 passed**: all three journeys end to end, both guided paths, chart-to-records counts, file downloads after a filter change, two-session isolation, phone layout, keyboard-only use, and the landing page (nav, drawer, FAQ, demo button, layout at 375–1440 px) |
| Office files: LibreOffice 26.8 (CI and dev container) | **5 selections**: every workbook recalculated with 0 formula errors and every check OK; Word and PDF reports exactly 2 pages |
| Accessibility: axe-core, WCAG 2.2 A/AA rules | **0 serious or critical violations** on 33 page states (desktop, phone, open dialogs, research and findings, the landing page at four widths) |
| Landing page: Lighthouse (median of 3) | mobile 99 / 100 / 100 / 100, desktop 99 / 100 / 100 / 100 (performance / accessibility / best practices / SEO), measured before the two guided-path links were added; not re-measured |
| Dependency audit | 0 known vulnerabilities (npm, pip-audit), with one unfixed Pillow advisory ignored because the code it affects is never called ([why](docs/qa.md#dependency-audit-exception)) |
| Warm API latency (local Docker) | median 12–38 ms for lists and the dashboard |

## Project documents

- [docs/demo-script.md](docs/demo-script.md): click-through for the three journeys
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md): $0 hosting plan, database comparison, runbook
- [docs/architecture.md](docs/architecture.md) · [docs/decisions.md](docs/decisions.md) ·
  [docs/design.md](docs/design.md)
- [docs/qa.md](docs/qa.md): test commands and results
- [docs/case-study.md](docs/case-study.md): how the product was shaped and what was learned
- [portfolio/SafeSite/](portfolio/SafeSite/): example workbook, Word and PDF report, page images
- [docs/progress.md](docs/progress.md): what's done and what's next

## License

[MIT](LICENSE) © ved-cmpt

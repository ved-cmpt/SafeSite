# Case study: building SafeSite

## The question

Construction sites rarely lack safety *records*. They lack *follow-through*. A hazard card
gets filled in, an inspection finds a missing guardrail, a near miss is noted, and then each
finding waits for someone to own it. When an auditor later asks "was that fixed, and who
checked?", the honest answer is often "probably".

SafeSite starts from that gap. The goal was not a bigger form but a system where:

1. reporting takes under a minute on a phone,
2. every finding that needs work becomes a corrective action with one owner and a due date,
3. completed work is checked by someone independent before it counts, and
4. nothing can be closed while required work is unverified.

## Shaping the product

### One lifecycle pattern, applied four times

Hazards, incidents, inspections and corrective actions each got an explicit state machine with
named commands (`start_review`, `require_action`, `request_closure`, `close`, …) instead of a
free-form status field. That choice did most of the design work:

- The API has one transition endpoint per record type that takes a command, a reason and the
  version the client saw. There is no generic "set status".
- The UI asks the server which commands are allowed and renders only those as buttons, so the
  screen and the rules cannot drift apart.
- Each transition writes exactly one audit event inside the same transaction, so the history
  is complete by construction.

### Gates where mistakes are expensive

The rules that matter most are the ones that stop a record moving on:

- **Independent verification.** The person who owns an action, and the person who completed
  it, cannot verify it. This is checked in the service and again by a database constraint.
- **Closure gates.** A record cannot close while a required action is open. A cancelled
  action needs a replacement or a written justification.
- **Inspection dispositions.** Every failed item needs a linked action, a raised hazard or an
  HSE note before the inspection can be reviewed.
- **"No action required"** is an HSE decision with a written reason of at least 20 characters.

Each gate has a test that proves it refuses the wrong case, not just that the happy path works.

### Risk ratings as history, not a field

Supervisors propose ratings; HSE coordinators review high and critical ones. A new rating is a
new row, so the register shows how a hazard's risk changed after controls were added. The
5×5 matrix is labelled "illustrative" in the product, and the README lists its limits: ordinal
scales multiplied together are a convention, not a measurement.

## Making a public demo safe

A demo that lets strangers create and close safety records has two risks: visitors seeing each
other's data, and visitors filling the database.

- **A workspace per visitor.** *Try the demo* clones a deterministic seed into a private
  workspace. Every table carries `workspace_id` and every foreign key includes it, so a row in
  one workspace cannot point into another even if a query forgot a filter.
- **No accounts.** Opaque session tokens are stored only as keyed hashes. Personas are switched
  through a demo-only endpoint; a role is never read from a request body.
- **Bounded cost.** 100 new records per workspace and 10 exports per hour, rate limits on
  session creation and writes, 2-hour idle expiry and a purge job. A workspace is about 0.25 MB.

The deterministic seed turned out to be valuable beyond the demo: every fresh workspace shows
the same edge cases (an overdue action, an unrated hazard, a critical report awaiting review, an
action its own completer is trying to verify), so the demo script and the browser tests can
rely on them.

## Designing for the people who use it

- **Workers** mostly report and fix. Their home screen shows only their open actions and recent
  reports, and the phone layout puts *Report a hazard* in the middle of the bottom bar.
- **Supervisors** triage. Lists are dense tables on desktop with filters in the URL, so a
  filtered view can be bookmarked or shared.
- **HSE coordinators** decide. The overview's figures follow written definitions (for example,
  *verified closure rate = verified actions ÷ non-cancelled actions created in the period*)
  and every chart has a table view with the same numbers.

Risk is never shown by colour alone: each band has a text label and a distinct shape. Toasts
appear only after the server confirms, and a conflicting edit explains itself instead of
silently overwriting.

## Running it for $0

The live demo runs at [safesite-nxsc.onrender.com](https://safesite-nxsc.onrender.com) on a Render free web service and a Neon Free
database. Free hosting shaped several decisions. There is no background worker, so reminders and cleanup
run inside the web process after normal requests, under an advisory lock, and are safe to
repeat. There is no pre-deploy hook, so the container migrates on start. Free web services
sleep, so the liveness check needs no database and the *Try the demo* button says honestly that
the server is waking up. The database comparison in [DEPLOYMENT.md](DEPLOYMENT.md) favours a
plan that never expires and never needs a manual un-pause over one with more storage.

## From records to an answer someone can check

The second release asked a harder question of the product: can a safety lead go from a number
on the overview to a defensible proposal, and hand it to someone else as a file?

**Every number opens its records.** A chart segment, a table row and a KPI each link to the
list they count, with the same sites, dates, category and status scope. The browser suite
clicks a bar and checks that the list total equals it. A rate with nothing to measure says
*Unavailable* rather than 0 %, and a hazard without a rating says *Unassessed*, never *Low*.

**Public statistics, kept apart.** Research adds published Alberta counts of accepted
construction fatality claims. Choosing the source took more time than the code: it had to
publish counts by type with totals to check against, under an open licence, for the
construction industry specifically. The Alberta publications do. Their limits shaped the
screen: no exposure data, so counts and shares rather
than rates; a different counting year in each series, so the series are shown separately;
claims only from insured work. The answer, *occupational disease or illness: 93 of 137 claims
(67.9%) in 2022–2024*, sits next to those limits and the checks that produced it.

**A finding is a proposal with its evidence.** Saving keeps the numerator, denominator,
filters and source version. If the data changes, the finding says so and can be refreshed as
a new version without losing the old one. It never creates hazards or actions: deciding what
to do stays with a qualified person.

**Files that agree with the screen.** The workbook and the two-page report come from the same
functions as the screens, for one source at a time. The workbook does its own arithmetic in
visible formulas next to the server's values, so a reviewer can see the agreement instead of
trusting it. CI opens every file in LibreOffice, recalculates it and fails on any mismatch or
a third page. Text a visitor typed, such as a hazard titled `=HYPERLINK(...)`, is stored as
text, never as a formula, and a test proves it.

What testing caught here:

- A fully unticked selection was sent as "no filter" and silently showed everything; an
  explicit empty selection now reaches the server and the report explains the gap.
- Lower-casing a unit at the start of a phrase turned *WCB-Alberta* into *wcb-alberta*.
- Floating-point shares such as 0.23399999 failed a naive equality check between the
  workbook and the API; the workbook now stores rounded shares, compared with a tolerance.
- Office libraries wrote their own name into the files' properties; the files now say
  "SafeSite" with an empty company.

## What testing caught

The test suites found real problems, not just regressions:

- A strict content security policy blocked fonts the bundler had inlined as `data:` URIs.
- A card grid on the worker's phone home grew wider than the screen because of a long title.
- A fast double action could send a stale version number while a record was refetching; record
  actions are now disabled during refetch.
- Charts exposed focusable, unlabelled SVG elements to screen readers; they are now hidden from
  assistive technology, with a table view instead.
- The rate limiter trusted the first `X-Forwarded-For` entry, which any client can forge; it now
  trusts only the entries added by known proxies.
- A configuration error would have printed the database URL, password included. Errors now
  name the setting, never its value.

## What comes next

- Real file storage for evidence (photos), with size limits and malware scanning.
- Offline capture for sites with poor signal, syncing when back online.
- Email or push notifications alongside the in-app inbox.
- Cross-browser runs (Firefox, WebKit) in CI and a small load test.
- Organisation-specific risk matrices and action templates.
- Exposure data (hours worked by trade) so public counts could become rates, and a test in
  Microsoft Excel itself alongside LibreOffice.

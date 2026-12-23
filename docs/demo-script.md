# Demo script

A 10-minute walk through the three core journeys, then the two guided paths: *Analyze
trends* and *Review an inspection*. Every step below is also an automated browser test in
`e2e/tests/`, so the script stays true.

**Setup.** Open the app and press **Try the demo**. You get a private workspace with
fictional data, signed in as **Priya Raman, HSE coordinator**. Switch personas from the
profile button at the bottom left (on a phone: **More** → profile). **Guided demo** in the
same corner walks through these steps in the app.

| Persona | Role | Sites |
| --- | --- | --- |
| Jamie Okafor | Worker (carpenter) | Riverstone |
| Lee Moreau | Worker (electrician) | Northpoint |
| Sam Kowalski | Worker (equipment operator) | Cedar Junction, Northpoint |
| Elena Sorensen | Supervisor | Riverstone, Harbour Lane (archived) |
| Tomas Varga | Supervisor | Northpoint, Cedar Junction |
| Priya Raman | HSE coordinator | all four sites |
| Marcus Hale | HSE coordinator | Riverstone, Northpoint |
| Dana Whitlock | Demo administrator | all (administration only) |

## 1. Hazard → risk → action → independent verification → closure

1. **Overview.** Note *Open hazards*, *Overdue actions* and *Verified closure rate*. Each card
   links to the matching filtered list. *Table* on any chart shows its numbers.
2. **Switch to Jamie Okafor (worker).** Press **Report hazard**. Fill *What did you see?*,
   *Site* = Riverstone Office Build, *Category* = Fall, *Describe the problem*, and
   optionally *What was done right away*. **Submit report** → the record is `HAZ-00xx`,
   status *Submitted*.
3. **Switch to Elena Sorensen (supervisor)** and open the same hazard
   (search box, or *Hazards*).
   - **Start review**.
   - **Rate risk**: pick *Likelihood 3 × Severity 3* in the matrix (score 9, *Moderate*),
     choose a control type, give a rationale, **Save rating**. The rating is a new row;
     earlier ratings are never overwritten.
   - **Require action**, then **Add action**: owner Jamie Okafor, control type Engineering,
     **Assign action**.
   - Try **Ready for closure**: it is refused because the action is not verified yet.
4. **Switch to Jamie.** Open the action from the hazard (or *Actions*). **Start work**, then
   **Submit for verification** with a note of what was done.
5. **Switch to Priya Raman (HSE).** Open the action → **Verify**.
   *Try it the other way:* switch to **Marcus Hale**, open *Actions → To verify →
   "Paint pedestrian walkway…"*. Marcus owns and completed that one, so there is no Verify
   button, and the note explains that another HSE coordinator must verify it.
6. **Switch to Elena.** Open the hazard → **Ready for closure**. Elena has no *Close* button:
   closure is an HSE decision.
7. **Switch to Priya.** **Close**. The *History* panel shows the full chain: reported, review,
   risk rated, action required, action added, ready for closure, closed. Each entry names
   who did it and when.
8. **Overview** again: the figures reflect the change. **Actions → Export CSV** downloads
   the filtered list with a header block (synthetic-data label, filters, generation time,
   row count). Cells that start with `=`, `+`, `-` or `@` are neutralised.

## 2. Inspection failure → action → verification → inspection closure

1. **As Elena.** *Inspections* → **Schedule**: Riverstone, a template, an area → **Schedule**.
   The inspection pins the template version it was created from.
2. **Start.** Mark the first item **Fail**: a note is required (*What's wrong*). Pass the rest,
   then **Submit**.
3. **As Priya.** **Mark reviewed** is refused: each failed item needs a disposition. On the
   failed item choose **Action** (owner Elena) and **Assign action**. Now **Mark reviewed**
   works. **Close** is refused until that action is verified.
4. **As Elena.** Open the action → **Start work** → **Submit for verification**.
5. **As Priya.** **Verify** the action, return to the inspection, **Close**.

Other dispositions on a failed item: **Raise hazard** (creates a linked hazard on the same
site) or an HSE **Disposition** note explaining why no action is needed.

## 3. Incident → investigation → action → verified closure

1. **As Jamie.** *Incidents* → **Report incident**: Type, Short title, Site, What happened →
   **Submit report**.
2. **As Elena.** **Start review** → **Start investigation** → **Edit**: add an *Investigation
   summary* → **Save**. **Add action** (owner Elena) → **Require action**.
3. Open the action → **Start work** → **Submit for verification**.
4. **As Priya.** **Verify** the action. On the incident: **Send to verification** → **Close**.

*Variant:* for a near miss that needs no action, only an HSE coordinator can choose
**No action required**, and must give a reason of at least 20 characters. That reason is
shown on the record and in its history.

## 4. Analyze trends: chart → records → public statistics → finding → files

Start from **Overview → Analyze trends** (or the *Analyze trends* link on the landing page).
The guide panel follows each step.

1. **Overview.** Pick dates and a site. A rate with nothing to measure shows *Unavailable*,
   not 0 %.
2. **Drill through.** Click a bar in *Hazards by category* (or a row in its table view, or a
   link under a chart). The hazard list opens with the same dates, site and scope, and its
   total equals the bar.
3. **Research.** Read the source panel (publisher, licence, version, files) and the data
   checks before the numbers. The answer: *Occupational disease or illness, 93 of 137
   (67.9%) in 2022–2024.* Untick **2024**: 55 of 75. Switch the series to 2006–2010: 131 of
   254 (51.6%), shown as a separate count and never as a change.
4. **Save as finding.** The finding keeps the numbers, filters and source version.
   **Reopen evidence** restores the selection. **Edit** changes the wording;
   **Refresh as new version** re-runs it and keeps the old version.
5. **Download.** **Excel**, **Word** or **PDF** on Research (the current selection), on the
   finding (its saved filters) or on the overview (the demo records for those sites and
   dates). Open the workbook's *Quality Checks* and *Dashboard* sheets: each formula sits next
   to the server's value with an OK/Check result.

Workers do not see Research or Findings, and the server refuses their requests (403).

## 5. Review an inspection: failed item → action → return → verification

Start from **Overview → Review an inspection**.

1. **INS-0008** has a failed item (an unmarked floor opening cover) whose action is still
   open, so the inspection cannot close.
2. **As Jamie Okafor (the owner),** start the action and submit it with a completion note and an
   evidence reference.
3. **As Marcus Hale (HSE, did not do the work),** return it with a reason, or verify it.
4. With the action verified, **close** the inspection. The **Finding trail** lists the failed
   item, the action, each return and who verified it.
5. Compare with **INS-0007**, a worked example whose action was returned once, fixed and
   verified.

## Also worth showing

- **Two browsers:** start a demo in a normal window and in a private window. Records created
  in one never appear in the other; opening one window's record URL in the other returns
  *Page not found*.
- **Phone:** the bottom bar has a central **Report a hazard** button; lists become cards;
  filters fold behind **Filters**.
- **Keyboard:** `/` focuses search; every control is reachable with Tab and shows a focus ring.
- **Print:** the printer icon on a record opens a clean print view.
- **Notifications:** the bell shows assignments, verification requests and due/overdue
  reminders. Reminders are generated once per action, due date and kind.
- **Reset:** profile menu → *Reset demo data* gives you a fresh copy of the seed.
- **Admin (Dana Whitlock):** manage sites, people and templates, but has no verify or
  close buttons anywhere.

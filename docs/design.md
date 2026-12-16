# Design notes

**Direction:** industrial safety signage, done with the restraint of a modern product tool.
A navy frame, calm neutral surfaces, and one safety-yellow accent saved for the primary
action and the brand mark. Status and risk carry meaning through text and shape first,
colour second.

## Tokens

Defined once in `frontend/src/styles/index.css` (Tailwind v4 `@theme`).

| Token | Value | Use |
| --- | --- | --- |
| `navy-900` | `#0F1B2D` | Sidebar, landing hero |
| `ink` | `#1E2A3B` | Body text |
| `muted` | `#566275` | Secondary text (4.5:1+ on white and canvas) |
| `canvas` | `#F6F7F9` | App background |
| `surface` | `#FFFFFF` | Cards, tables |
| `signal` | `#F2B705` | Primary buttons (navy text, 9.5:1), logo, hazard stripe. Never text on white |
| `focus` | `#1D4ED8` | 2 px focus ring, offset |
| `link` | `#1D4FBF` | Inline links, reference IDs that navigate |

Type: **Public Sans** for UI text and **JetBrains Mono** for reference IDs (`HAZ-0012`),
scores and figures, both self-hosted through `@fontsource` (no third-party requests, CSP
`font-src 'self'`). Base size 14 px in the app, 15–16 px on the landing page and on phone
forms.

## Risk and status

Risk bands always render as a chip with **shape + label + score**:

| Band | Score | Shape | Text colour on tint |
| --- | --- | --- | --- |
| Low | 1–4 | ○ circle | `#1B6E46` on `#E5F3EB` |
| Moderate | 5–9 | △ outline triangle | `#855D00` on `#FDF3D3` |
| High | 10–16 | ▲ filled triangle with "!" | `#B04506` on `#FDEBDC` |
| Critical | 20–25 | filled octagon with a bar (stop sign) | `#B42318` on `#FDE7E5` |
| Not rated | — | dashed circle | muted |

Measured contrast of each pair: 5.45, 5.31, 4.89 and 5.55 to 1, all above the WCAG AA
4.5:1 threshold for small text. A proposed high or critical rating adds
"· needs review" until an HSE coordinator reviews it. The 5×5 matrix is a grid of real
buttons; each cell's accessible name states likelihood, severity, score and band.

Record status badges use words that describe what happens next ("Awaiting verification",
"Ready for closure") rather than internal state names.

## Charts

- Series colours: blue `#257DE0`, then aqua `#00B894`, in that fixed order. The pair was
  run through a colour-vision-deficiency validator: it passes separation, with a contrast
  warning on aqua, so every multi-series chart has a legend and a table view.
- Single-measure charts use blue only. Risk distribution uses the band colours with the
  shape icons and labels beside each bar.
- Thin bars with rounded data ends, recessive grid, no dual axes.
- Every chart card has a **Table** toggle with the same numbers. The SVG itself is hidden
  from assistive technology, so screen readers get the table instead of unlabelled shapes.

## Layout

- **Desktop (≥ 1024 px):** collapsible left sidebar; profile, persona switcher and
  *Guided demo* pinned at the bottom left; top bar with site filter, search (`/` to focus),
  notifications and *Report hazard*.
- **Tablet (768–1023 px):** same shell, denser tables, filters wrap.
- **Phone (< 768 px):** top bar with search and inbox; bottom bar with Overview, Hazards, a
  central *Report a hazard* button, Actions and More (drawer). Tables become cards, secondary
  filters fold behind a *Filters* toggle, and form buttons stick to the bottom.
- Every grid sets `grid-cols-1` as its base so truncated text cannot push a phone layout
  wider than the screen.

## Interaction rules

- Toasts appear only after the server confirms success. Failures show inline next to the
  control, keeping the server's message and offering retry.
- Record actions are disabled while the record is refetching, so a stale version is never
  sent. A 409 conflict reloads the record and explains what happened.
- Dialogs (Radix) trap focus, restore it on close, and are labelled by their title.
- Every icon-only control has a text label (visible or screen-reader-only); visible label
  text is always the start of the accessible name.

## Brand

The logo is an original mark: a rounded safety-yellow warning triangle with a navy check
mark, meaning "hazard, followed through". The favicon is the same mark. The landing page
uses a thin diagonal hazard stripe along its top edge, and nowhere else.

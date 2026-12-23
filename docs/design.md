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
| `signal` | `#F2B705` | Primary buttons (navy text, 9.5:1), logo, the one hazard-stripe swatch, dashboard markers. Never text on white |
| `focus` | `#1D4ED8` | 2 px focus ring, offset |
| `link` | `#1D4FBF` | Inline links, reference IDs that navigate |

Type: **Public Sans** for UI text and **JetBrains Mono** for reference IDs (`HAZ-0012`),
scores and figures, both self-hosted through `@fontsource` (no third-party requests, CSP
`font-src 'self'`). Base size 14 px in the app, 16 px on the landing page (see its type scale below) and
on phone forms.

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
mark, meaning "hazard, followed through". The favicon is the same mark. The diagonal
hazard stripe appears once: as a small swatch in the hero badge on the landing page.

## Landing page

The public page at `/` is a product site, built from real screens. Its classes are prefixed
`lp-` in `frontend/src/styles/index.css`, so nothing in `/app` changes with them. Components
live in `frontend/src/pages/landing/`.

### Section order and backgrounds

| # | Section | Background | Job |
| --- | --- | --- | --- |
| 1 | Nav (fixed) | transparent over the hero, then `navy-900` + `white/10` hairline after 8 px of scroll | Get to a section, the code or the demo |
| 2 | Hero | `navy-900`, ending in white behind the lower part of the product frame | Say what it is; start the demo |
| 3 | Built for | white, hairline below | Who it is for (text chips only, no logos) |
| 4 | Problem → solution | `canvas` | Why it exists |
| 5 | Product (`#product`) | white | Four feature rows, alternating sides |
| 6 | How it works (`#how-it-works`) | `canvas` | The five-step loop |
| 7 | Dashboard | white | What the three headline metrics mean |
| 8 | Roles (`#roles`) | `canvas` | Who does what |
| 9 | FAQ (`#faq`) | white | Plain answers, including what SafeSite is not |
| 10 | Closing band | `navy-900` | Tagline again; demo and GitHub |
| 11 | Footer | white, hairline above | Two link groups and the synthetic-data/emergency notice |

### Type scale

| Class | Phone | ≥ 640 px | ≥ 1024 px | Weight | Use |
| --- | --- | --- | --- | --- | --- |
| `lp-display` | 40/44 | 48/53 | 56/59 | 700, −0.025em | The one `h1` |
| `lp-h2` | 28/34 | 32/38 | 36/41 | 700, −0.02em | Section headings |
| `lp-h3` | 18/27 | 18/27 | 20/28 | 600 | Cards, features, steps |
| `lp-lead` | 18/29 | | | 400 | Section intros |
| `lp-body` | 16/24 | | | 400 | Running text, lists |
| `lp-small` | 14/21 | | | 400 | Captions, card text, footer |
| `lp-label` | 12/16 mono, uppercase, +0.06em | | | 600 | Section labels, "Can do", "Built for" |

Headings use `text-wrap: balance`; paragraphs `pretty`. Numbers in labels and markers are
mono with tabular figures.

### Layout rules

- **Container** `lp-container`: max 1200 px, gutters 16 / 24 / 32 px (phone / ≥ 640 / ≥ 1024),
  so content is 1136 px wide at most.
- **Grid**: one column on phones; 12 columns from 1024 px (gap 32 px). Feature rows split 5 + 7,
  the FAQ 4 + 8, problem/solution 6 + 6.
- **Spacing**: an 8 px scale (8, 16, 24, 32, 48, 64, 96), with 4 px only for inline details.
  Sections have 64 px of vertical padding on phones and 96 px from 1024 px; an intro sits 48 / 64 px
  above its content; cards pad 24 / 32 px.
- **Intros** are left-aligned: label, then `h2` 16 px below, then the lead 16 px below that,
  capped at 720 px wide. No centred text blocks.
- **Cards**: white, 1 px `line` border, 12 px radius, no shadow; screenshots get the
  `shadow-card` and a 10 px radius. Equal heights come from the grid, not fixed sizes.
- **Hero frame**: the browser frame takes the container width minus the phone column
  (146 px at ≥ 640, 204 px at ≥ 1024). The phone (152 / 216 px wide) hangs off the frame's
  bottom-right corner and overlaps it by at most the screenshot's own 24 px page gutter
  (scaled), so it never covers a KPI card or chart. Below 640 px the phone is hidden.
- **Steps**: nodes are 32 px. Each step except the last draws the connector to the next
  node's centre, so the line starts and ends exactly on the first and last nodes; it is
  horizontal from 1024 px and a vertical timeline below.
- **Motion**: colour transitions of 150 ms on the nav and links, the FAQ chevron, and smooth
  anchor scrolling, all off under `prefers-reduced-motion`.

### Screenshots

Every image on the page is a real screen from the seeded demo, captured by
`npx playwright test --project=screenshots` (HSE coordinator unless the step needs a
worker) at device scale 2. `sharp` encodes AVIF (quality 64, 4:4:4) and WebP (quality 86);
images 1600 px or wider also get a half-size pair for `srcset`. Pixel sizes go to
`pages/landing/shots.json`, and every `<img>` carries them as `width`/`height`, so nothing
shifts while images load. The hero image is eager with `fetchpriority="high"`; the rest are
lazy.

### Accessibility

One `h1`; every section is labelled by its `h2`. The nav drawer is a Radix dialog: focus is
trapped, Escape closes it, and choosing a section moves focus to that section rather than
back to the menu button. FAQ questions are buttons with `aria-expanded` and
`aria-controls`; each answer is a `region` labelled by its question. Decorative frames and
markers are `aria-hidden`; screenshot `alt` text describes what the screen shows, not the
seeded numbers, which change with the date.

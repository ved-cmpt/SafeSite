# SafeSite example files

Files produced by the running app for the default **Research** selection, using the
*Construction fatality claims by type, Alberta* dataset, periods 2022–2024 and all three
types of fatality. They are the same files a visitor downloads from the Research page.

| File | What it is |
|---|---|
| `SafeSite_Analysis.xlsx` | Seven sheets: Start Here, Source Data, Clean Data, Quality Checks, Dashboard, Risk Review, Follow-up. Counts and shares are visible formulas over Clean Data, with the server's values and an OK/Check column next to them. No macros. |
| `SafeSite_Findings.docx` | Two-page report. Page 1: question, strongest supported finding, labelled chart, source. Page 2: limitations and prioritized actions with owner roles, rationale and follow-up measures. |
| `SafeSite_Findings.pdf` | The same report as PDF, drawn directly (not converted from Word). |
| `findings-docx-page-*.png` | The Word report rendered by LibreOffice, one image per page. |
| `findings-pdf-page-*.png` | The PDF report, one image per page. |
| `workbook-dashboard.png` | The Dashboard sheet after LibreOffice recalculated every formula. |

Every number in the report names the sheet and table it comes from, for example
`[Dashboard, table tblCategories]`.

## How these were made

`backend/tests/office_check.py` downloads the files through the API, recalculates the workbook
in LibreOffice, fails on any formula error or any check that is not OK, checks that both
report formats have exactly two pages and then writes this folder:

```
python tests/office_check.py --work .office-work --portfolio ../portfolio/SafeSite
```

See [docs/qa.md](../../docs/qa.md) for the container command and the latest result. The
generation date and the source version printed in the files change when the files are
regenerated; the numbers do not, unless the dataset snapshot changes.

## What these files are not

- The data are published aggregate counts of accepted workers' compensation claims. They are
  counts, not rates: there is no exposure (hours worked) by type of fatality.
- The actions are proposals for a qualified person to review, not decisions.
- The workbook was opened and recalculated in LibreOffice Calc. Microsoft Excel itself was not
  available for testing; the files use only standard functions (SUMIFS, COUNTIFS, SUMPRODUCT,
  COUNTA, IF) and Excel tables.

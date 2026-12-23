"""SafeSite_Analysis.xlsx: seven sheets, real tables, visible formulas next to server values.

Formulas are written as text for Excel or LibreOffice to calculate when the file opens
(`fullCalcOnLoad`); this module never calculates a figure itself. Every check compares a
formula with the value the server computed, so a broken range shows up as "Differs".
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter, quote_sheetname
from openpyxl.workbook.properties import CalcProperties
from openpyxl.worksheet.table import Table as XlTable
from openpyxl.worksheet.table import TableStyleInfo
from openpyxl.worksheet.worksheet import Worksheet

from app.exports.model import CLEAN_COLUMNS, Analysis, Table
from app.exports.safe import clean_text, looks_like_formula, neutral_app_props

NAVY = "13233A"
MUTED = "566275"
TITLE = Font(name="Calibri", size=16, bold=True, color=NAVY)
HEADING = Font(name="Calibri", size=12, bold=True, color=NAVY)
NOTE = Font(name="Calibri", size=10, italic=True, color=MUTED)
BANNER_FILL = {
    "research": PatternFill("solid", fgColor="E6EEFB"),
    "demo": PatternFill("solid", fgColor="FFF3CD"),
}
WRAP = Alignment(wrap_text=True, vertical="top")
STYLE = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
SHEETS = [
    ("Start Here", "Source, coverage, filters, definitions, citations and refresh steps"),
    ("Source Data", "Rows as received, with units (tblSource)"),
    ("Clean Data", "Standard categories, period keys, counts and quality flags (tblClean)"),
    ("Quality Checks", "Checks, reconciliation, exclusion log and unknown values"),
    ("Dashboard", "Category and period tables with formulas, server values and charts"),
    ("Risk Review", "Evidence, consequence, assumptions, open questions and proposed review"),
    ("Follow-up", "Proposals and, for demo data, corrective actions with verification"),
]


@dataclass
class Placed:
    """Where a table landed, so formulas elsewhere can refer to its columns."""

    sheet: str
    header_row: int
    first: int
    last: int  # equals first when the table is empty (an empty one-row range)
    cols: dict[str, str]

    def rng(self, column: str) -> str:
        col = self.cols[column]
        return f"{quote_sheetname(self.sheet)}!${col}${self.first}:${col}${self.last}"


def put(ws: Worksheet, row: int, col: int, value: Any, fmt: str | None = None) -> None:
    """Write one typed value; text that looks like a formula stays text."""
    cell = ws.cell(row=row, column=col)
    if value is None:
        return
    if isinstance(value, str):
        text = clean_text(value)
        cell.value = text
        if looks_like_formula(text):
            cell.data_type = "s"
            cell.quotePrefix = True
    else:
        cell.value = value
    if fmt:
        cell.number_format = fmt
    elif isinstance(value, datetime):
        cell.number_format = "yyyy-mm-dd hh:mm"
    elif isinstance(value, date):
        cell.number_format = "yyyy-mm-dd"


def formula(ws: Worksheet, row: int, col: int, text: str, fmt: str | None = None) -> None:
    cell = ws.cell(row=row, column=col, value=text)
    if fmt:
        cell.number_format = fmt


def header_name(text: str, seen: set[str]) -> str:
    """Excel table headers must be unique, non-empty text."""
    base = clean_text(text, 250) or "Column"
    name, n = base, 2
    while name.lower() in seen:
        name, n = f"{base} ({n})", n + 1
    seen.add(name.lower())
    return name


def write_table(
    ws: Worksheet,
    top: int,
    table: Table,
    *,
    col: int = 1,
    note: str | None = None,
    freeze: bool = False,
) -> Placed:
    ws.cell(row=top, column=col, value=clean_text(table.title)).font = HEADING
    row = top + 1
    if note:
        ws.cell(row=row, column=col, value=clean_text(note)).font = NOTE
        row += 1
    header_row = row
    seen: set[str] = set()
    names = [header_name(c, seen) for c in table.columns]
    for i, name in enumerate(names):
        put(ws, header_row, col + i, name)
        ws.cell(row=header_row, column=col + i).font = Font(bold=True)
        ws.cell(row=header_row, column=col + i).alignment = Alignment(
            wrap_text=True, vertical="bottom"
        )
    for r, values in enumerate(table.rows, start=header_row + 1):
        for i, (cname, value) in enumerate(zip(table.columns, values, strict=True)):
            put(ws, r, col + i, value, table.formats.get(cname))
            if cname in table.widths:
                ws.cell(row=r, column=col + i).alignment = WRAP
    first = header_row + 1
    last = header_row + max(len(table.rows), 1)
    letters = {c: get_column_letter(col + i) for i, c in enumerate(table.columns)}
    if table.rows:
        ref = (
            f"{get_column_letter(col)}{header_row}:{get_column_letter(col + len(names) - 1)}{last}"
        )
        xl = XlTable(displayName=table.name, ref=ref)
        xl.tableStyleInfo = STYLE
        ws.add_table(xl)
    else:
        ws.cell(row=header_row + 2, column=col, value="None recorded.").font = NOTE
    if freeze:
        ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
    return Placed(ws.title, header_row, first, last, letters)


def size_columns(ws: Worksheet, table: Table, col: int = 1, minimum: int = 10) -> None:
    for i, name in enumerate(table.columns):
        letter = get_column_letter(col + i)
        if name in table.widths:
            width = table.widths[name]
        else:
            longest = max(
                [len(str(name))] + [len(str(r[i])) for r in table.rows if r[i] is not None]
            )
            width = min(max(minimum, longest + 2), 40)
        current = ws.column_dimensions[letter].width or 0
        ws.column_dimensions[letter].width = max(current, width)


def kv_table(
    ws: Worksheet,
    top: int,
    name: str,
    title: str,
    rows: list[tuple[str, str]],
    widths: tuple[int, int] = (28, 100),
) -> int:
    t = Table(
        name=name,
        title=title,
        columns=["Item", "Detail"],
        rows=[[k, v] for k, v in rows],
        widths={"Detail": widths[1]},
    )
    placed = write_table(ws, top, t)
    ws.column_dimensions["A"].width = max(ws.column_dimensions["A"].width or 0, widths[0])
    ws.column_dimensions["B"].width = max(ws.column_dimensions["B"].width or 0, widths[1])
    return placed.last + 2


def span(periods: list[str]) -> str:
    if not periods:
        return "no period selected"
    return periods[0] if len(periods) == 1 else f"{periods[0]}–{periods[-1]}"


# --------------------------------------------------------------------------------- sheets


def start_here(ws: Worksheet, a: Analysis) -> None:
    ws["A1"] = "SafeSite analysis workbook"
    ws["A1"].font = TITLE
    put(ws, 2, 1, a.title)
    ws["A2"].font = HEADING
    banner = (
        "SYNTHETIC DEMO DATA: fictional records from a SafeSite demo workspace."
        if a.source == "demo"
        else "PUBLIC STATISTICS: published aggregate counts, kept separate from any demo records."
    )
    ws["A3"] = banner
    ws["A3"].font = Font(bold=True, color=NAVY)
    ws["A3"].fill = BANNER_FILL[a.source]
    ws.merge_cells("A3:B3")
    about = [
        ("Question", a.question),
        ("Source", a.source_label),
        ("Classification", a.classification),
        ("Source version", a.source_version),
        ("As of", a.as_of.isoformat()),
        ("Generated (UTC)", a.generated_at.strftime("%Y-%m-%d %H:%M")),
        ("Reporting timezone", a.timezone),
        *a.coverage,
        *[(f"Filter: {k}", v) for k, v in a.filters],
    ]
    if a.finding:
        about.append(("Saved finding", f"{a.finding['reference']}: {a.finding['title']}"))
    row = kv_table(ws, 5, "tblAbout", "About this workbook", about)
    row = kv_table(ws, row, "tblDefinitions", "Metric definitions", a.definitions)
    row = kv_table(ws, row, "tblSheets", "Sheets", SHEETS)
    cites = Table(
        name="tblCitations",
        title="Citations",
        columns=["Citation", "Link"],
        rows=[[t, u] for t, u in a.citations],
        widths={"Citation": 28, "Link": 100},
    )
    placed = write_table(ws, row, cites)
    for i, (_, url) in enumerate(a.citations):
        if url.startswith("https://"):
            cell = ws.cell(row=placed.first + i, column=2)
            cell.hyperlink = url
            cell.font = Font(color="1F5FBF", underline="single")
    row = placed.last + 2
    row = kv_table(
        ws,
        row,
        "tblRefresh",
        "Refresh and recalculation",
        [
            *[(f"Step {i}", s) for i, s in enumerate(a.refresh, start=1)],
            (
                "Formulas",
                "Formulas recalculate when the file opens. Server values sit next to them; "
                "check columns show OK when both agree.",
            ),
            ("Macros", "None. Tables, filters and charts are standard Excel features."),
        ],
    )
    kv_table(
        ws,
        row,
        "tblLimits",
        "Limits and what is not measured",
        [(f"Limit {i}", c) for i, c in enumerate(a.caveats, start=1)],
    )
    for r in ws.iter_rows(min_row=5, max_col=2):
        for c in r:
            c.alignment = WRAP
    ws.freeze_panes = "A5"


def data_sheet(ws: Worksheet, a: Analysis, table: Table, intro: str) -> Placed:
    ws["A1"] = ws.title
    ws["A1"].font = TITLE
    put(ws, 2, 1, intro)
    ws["A2"].font = NOTE
    placed = write_table(ws, 4, table, freeze=True)
    size_columns(ws, table)
    return placed


def quality_sheet(ws: Worksheet, a: Analysis, src: Placed, clean: Placed) -> None:
    ws["A1"] = "Quality Checks"
    ws["A1"].font = TITLE
    ws["A2"] = (
        "Workbook formulas next to the values the server calculated. Result shows OK when they agree."
    )
    ws["A2"].font = NOTE
    checks = Table(
        name="tblChecks",
        title="Checks",
        columns=["What is checked", "Workbook value", "Server value", "Result", "Note"],
        rows=[[c.label, None, c.server, None, c.note] for c in a.checks],
        formats={"Server value": "#,##0", "Workbook value": "#,##0"},
        widths={"What is checked": 52, "Note": 48},
    )
    placed_checks = write_table(ws, 4, checks)

    recon = Table(
        name="tblReconciliation",
        title="Reconciliation by period (sum of counted rows against an independent total)",
        columns=[
            "Period",
            "Sum in Clean Data",
            "Reference total",
            "Reference",
            "Difference",
            "Result",
        ],
        rows=[
            [r["period"], None, r["reference_total"], r["reference_label"], None, None]
            for r in a.reconciliation
        ],
        formats={"Sum in Clean Data": "#,##0", "Reference total": "#,##0", "Difference": "#,##0"},
    )
    placed_recon = write_table(ws, placed_checks.last + 3, recon)
    for i, r in enumerate(a.reconciliation):
        row = placed_recon.first + i
        formula(ws, row, 2, f"=SUMIFS({clean.rng('Value')},{clean.rng('Period')},A{row})", "#,##0")
        formula(ws, row, 5, f'=IF(ISNUMBER(C{row}),B{row}-C{row},"")', "#,##0")
        unknown = r["status"] == "incomplete"
        formula(
            ws,
            row,
            6,
            f'=IF(ISNUMBER(C{row}),IF(E{row}=0,"OK",{'"Unknown values"' if unknown else '"Differs"'}),"No total")',
        )

    excl = write_table(ws, placed_recon.last + 3, a.exclusions)
    unk = write_table(ws, excl.last + 3, a.unknown_cells)

    exprs = {
        "source_rows": f"=COUNTA({src.rng(next(iter(src.cols)))})",
        "clean_rows": f"=COUNTA({clean.rng('Period')})",
        "excluded_rows": f"=COUNTA({excl.rng(next(iter(excl.cols)))})",
        "unknown_cells": f'=COUNTIFS({clean.rng("Period")},"<>",{clean.rng("Value")},"")',
        "duplicate_keys": f'=SUMPRODUCT(({clean.rng("Key")}<>"")*(COUNTIF({clean.rng("Key")},{clean.rng("Key")})>1))',
        "selected_total": f'=SUMIFS({clean.rng("Value")},{clean.rng("In selection")},"Yes")',
    }
    for i, c in enumerate(a.checks):
        row = placed_checks.first + i
        formula(ws, row, 2, exprs[c.key], "#,##0")
        formula(ws, row, 4, f'=IF(B{row}=C{row},"OK","Differs")')
    for t in (checks, recon, a.exclusions, a.unknown_cells):
        size_columns(ws, t)
    ws.freeze_panes = "A4"
    del unk


def dashboard_sheet(ws: Worksheet, a: Analysis, clean: Placed) -> None:
    ws["A1"] = "Dashboard"
    ws["A1"].font = TITLE
    put(
        ws,
        2,
        1,
        f"{a.unit} by {a.dimension.lower()} · {span(a.periods)} · {'; '.join(f'{k}: {v}' for k, v in a.filters)}",
    )
    ws["A2"].font = NOTE
    ws["A3"] = (
        "Counts and shares use formulas over Clean Data; server values and checks sit alongside. Counts are not rates."
    )
    ws["A3"].font = NOTE

    cats = Table(
        name="tblCategories",
        title=f"{a.dimension}: recorded counts and shares",
        columns=[
            "Category key",
            "Category",
            "Count",
            "Share",
            "Server count",
            "Server share",
            "Count check",
            "Share check",
        ],
        rows=[
            [
                c.key,
                c.label,
                None,
                None,
                c.count if c.count is not None else "Unknown",
                round(c.share / 100, 4) if c.share is not None else "Unavailable",
                None,
                None,
            ]
            for c in a.categories
        ],
        formats={
            "Count": "#,##0",
            "Share": "0.0%",
            "Server count": "#,##0",
            "Server share": "0.0%",
        },
        widths={"Category": 34},
    )
    placed = write_table(ws, 5, cats)
    total_row = placed.last + 1
    first, last = placed.first, placed.last
    crit = clean.rng("Category key")
    for i in range(len(a.categories)):
        r = first + i
        formula(
            ws,
            r,
            3,
            f'=SUMIFS({clean.rng("Value")},{crit},$A{r},{clean.rng("In selection")},"Yes")',
            "#,##0",
        )
        formula(ws, r, 4, f'=IF($C${total_row}=0,"Unavailable",C{r}/$C${total_row})', "0.0%")
        formula(ws, r, 7, f'=IF(ISNUMBER(E{r}),IF(C{r}=E{r},"OK","Differs"),"Unknown")')
        formula(
            ws,
            r,
            8,
            f'=IF(ISNUMBER(F{r}),IF(ABS(D{r}-F{r})<0.0006,"OK","Differs"),IF(D{r}="Unavailable","OK","Unknown"))',
        )
    ws.cell(row=total_row, column=2, value="Observations (total)").font = Font(bold=True)
    if a.categories:
        formula(ws, total_row, 3, f"=SUM(C{first}:C{last})", "#,##0")
    else:
        put(ws, total_row, 3, 0, "#,##0")
    put(ws, total_row, 5, a.observations, "#,##0")
    formula(ws, total_row, 7, f'=IF(C{total_row}=E{total_row},"OK","Differs")')
    for col, width in zip("ABCDEFGH", (30, 34, 14, 14, 15, 15, 14, 14), strict=True):
        ws.column_dimensions[col].width = width

    if a.categories:
        chart = BarChart()
        chart.type = "bar"
        chart.style = 10
        chart.title = clean_text(f"{a.unit} by {a.dimension.lower()}, {span(a.periods)}", 250)
        chart.y_axis.title = clean_text(a.unit, 120)
        chart.y_axis.majorGridlines = None
        chart.legend = None
        data = Reference(ws, min_col=3, min_row=placed.header_row, max_row=last)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(Reference(ws, min_col=2, min_row=first, max_row=last))
        chart.dataLabels = DataLabelList()
        chart.dataLabels.showVal = True
        chart.dataLabels.showCatName = False
        chart.dataLabels.showSerName = False
        chart.dataLabels.showLegendKey = False
        chart.dataLabels.showPercent = False
        chart.width, chart.height = 18, max(6, 1.6 * len(a.categories) + 3)
        ws.add_chart(chart, "J5")
    else:
        ws.cell(
            row=total_row + 1,
            column=1,
            value="No categories selected, so there is nothing to chart.",
        ).font = NOTE

    # Periods: one row per selected period, one formula column per selected category.
    top = total_row + 3
    labels = [c.label for c in a.categories]
    periods = Table(
        name="tblPeriods",
        title="By period (same selection)",
        columns=["Period", *labels, "Total", "Server total", "Check"],
        rows=[
            [
                p,
                *([None] * len(labels)),
                None,
                sum(v for v in a.period_values.get(p, {}).values() if v is not None),
                None,
            ]
            for p in a.periods
        ],
        formats={**dict.fromkeys(labels, "#,##0"), "Total": "#,##0", "Server total": "#,##0"},
    )
    pp = write_table(ws, top, periods)
    n = len(labels)
    for i in range(len(a.periods)):
        r = pp.first + i
        for j, c in enumerate(a.categories):
            formula(
                ws,
                r,
                2 + j,
                f'=SUMIFS({clean.rng("Value")},{clean.rng("Period")},$A{r},{crit},"{c.key}",{clean.rng("In selection")},"Yes")',
                "#,##0",
            )
        tot_col = get_column_letter(2 + n)
        formula(ws, r, 2 + n, f"=SUM(B{r}:{get_column_letter(1 + n)}{r})" if n else "=0", "#,##0")
        formula(ws, r, 4 + n, f'=IF({tot_col}{r}={get_column_letter(3 + n)}{r},"OK","Differs")')
    if a.periods and n and len(a.periods) > 1:
        chart2 = BarChart()
        chart2.type = "col"
        chart2.grouping = "clustered"
        chart2.title = clean_text(f"{a.unit} by period, {span(a.periods)}", 250)
        chart2.y_axis.title = clean_text(a.unit, 120)
        chart2.add_data(
            Reference(ws, min_col=2, max_col=1 + n, min_row=pp.header_row, max_row=pp.last),
            titles_from_data=True,
        )
        chart2.set_categories(Reference(ws, min_col=1, min_row=pp.first, max_row=pp.last))
        chart2.width, chart2.height = 18, 8
        ws.add_chart(chart2, f"J{max(top, 5 + int(2 * len(a.categories)) + 14)}")

    # Change between the first and last period, only when the publisher says they compare.
    cmp = a.comparison
    if cmp and a.categories and len(a.periods) > 1:
        top = pp.last + 3
        first_row, last_row = pp.first, pp.last
        change = Table(
            name="tblChange",
            title=f"Change {cmp['from']} to {cmp['to']}"
            + ("" if cmp["comparable"] else f" (no % change: {cmp['reason'].lower()})"),
            columns=["Category", cmp["from"], cmp["to"], "Change"],
            rows=[
                [c.label, None, None, None if cmp["comparable"] else "Not comparable"]
                for c in a.categories
            ],
            formats={cmp["from"]: "#,##0", cmp["to"]: "#,##0"},
        )
        ch = write_table(ws, top, change)
        for j in range(n):
            r = ch.first + j
            colx = get_column_letter(2 + j)
            formula(ws, r, 2, f"={colx}{first_row}", "#,##0")
            formula(ws, r, 3, f"={colx}{last_row}", "#,##0")
            if cmp["comparable"]:
                formula(ws, r, 4, f'=IF(B{r}=0,"n/a",(C{r}-B{r})/B{r})', "0.0%")
    ws.freeze_panes = "A5"


def risk_sheet(ws: Worksheet, a: Analysis) -> None:
    ws["A1"] = "Risk Review"
    ws["A1"].font = TITLE
    ws["A2"] = (
        "A proposed review for a qualified person. Order follows recorded counts, which is not a risk ranking; "
        "no rating is implied where none was assessed."
    )
    ws["A2"].font = NOTE
    placed = write_table(ws, 4, a.risk_review, freeze=True)
    size_columns(ws, a.risk_review)
    if a.ratings is not None:
        write_table(ws, placed.last + 3, a.ratings)
        size_columns(ws, a.ratings)
    put(ws, 3, 1, f"Question: {a.question}")
    ws["A3"].font = Font(bold=True, color=NAVY)
    ws["A3"].alignment = Alignment(wrap_text=False)


def follow_sheet(ws: Worksheet, a: Analysis) -> None:
    ws["A1"] = "Follow-up"
    ws["A1"].font = TITLE
    ws["A2"] = (
        "Proposals are not actions. Demo corrective actions are fictional; 'Verified demo action' means an HSE "
        "coordinator who did not do the work verified it in the demo."
    )
    ws["A2"].font = NOTE
    write_table(ws, 4, a.follow_up, freeze=True)
    size_columns(ws, a.follow_up)


def render(a: Analysis) -> bytes:
    wb = Workbook()
    names = [s for s, _ in SHEETS]
    ws0 = wb.active
    assert ws0 is not None
    ws0.title = names[0]
    sheets = {names[0]: ws0, **{n: wb.create_sheet(n) for n in names[1:]}}
    start_here(sheets["Start Here"], a)
    src = data_sheet(
        sheets["Source Data"],
        a,
        a.source_rows,
        "Rows as received. Totals and subtotals stay here for reconciliation and are never counted.",
    )
    clean = data_sheet(
        sheets["Clean Data"],
        a,
        a.clean_rows,
        f"Columns {', '.join(CLEAN_COLUMNS)} feed every formula. 'In selection' marks rows in the chosen filters.",
    )
    quality_sheet(sheets["Quality Checks"], a, src, clean)
    dashboard_sheet(sheets["Dashboard"], a, clean)
    risk_sheet(sheets["Risk Review"], a)
    follow_sheet(sheets["Follow-up"], a)
    for ws in sheets.values():
        ws.sheet_view.zoomScale = 100
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    wb.active = 4  # open on the Dashboard
    wb.calculation = CalcProperties(fullCalcOnLoad=True)
    stamp = a.generated_at.replace(tzinfo=None)
    props = wb.properties
    props.creator = "SafeSite"
    props.lastModifiedBy = "SafeSite"
    props.title = clean_text(f"SafeSite analysis: {a.title}", 200)
    props.subject = "Analysis workbook"
    props.description = ""
    props.keywords = ""
    props.category = ""
    props.created = stamp
    props.modified = stamp
    buf = io.BytesIO()
    wb.save(buf)
    return neutral_app_props(buf.getvalue())

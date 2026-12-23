"""SafeSite_Findings.docx and .pdf: the same two-page decision report in two formats.

Page one: the question, the strongest supported finding, a labelled chart and the source.
Page two: limitations and a short prioritized action table. Every number names the sheet and
table of SafeSite_Analysis.xlsx it comes from. With too little data the report says so
instead of reusing an earlier conclusion.
"""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass

from app.exports.chart import category_chart
from app.exports.model import Analysis
from app.exports.safe import clean_text, latin1, neutral_app_props

CATEGORY_REF = "Dashboard, table tblCategories"
PERIOD_REF = "Dashboard, table tblPeriods"
CHECK_REF = "Quality Checks, tables tblChecks and tblReconciliation"
SOURCE_REF = "Start Here, table tblCitations"
MAX_LIMITS = 5
MAX_ACTIONS = 4


@dataclass
class Action:
    action: str
    role: str
    rationale: str
    measure: str


@dataclass
class Content:
    title: str
    meta: str
    banner: str
    question: str
    headline: str
    points: list[str]
    chart: bytes | None
    chart_caption: str
    source: str
    citations: list[str]
    limitations: list[str]
    actions: list[Action]
    footer: str


def _lower_first(text: str) -> str:
    """'Fatality claims accepted by WCB-Alberta' -> 'fatality claims accepted by WCB-Alberta'."""
    return text[:1].lower() + text[1:]


def _short(text: str, limit: int) -> str:
    text = " ".join(clean_text(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def content(a: Analysis) -> Content:
    top = a.top
    span = next((v for k, v in a.filters if k == "Periods"), "")
    if a.source == "demo":
        span = f"{dict(a.filters).get('From', '')} to {dict(a.filters).get('To', '')}"
    points: list[str] = []
    if a.supported and top is not None:
        points.append(
            f"{top.label}: {top.count} of {a.observations} ({top.share}%) {_lower_first(a.unit)}, {span} "
            f"[{CATEGORY_REF}]."
        )
        others = sorted(
            (c for c in a.categories if c is not top and c.count), key=lambda c: -(c.count or 0)
        )
        if others:
            o = others[0]
            points.append(
                f"Next: {o.label}, {o.count} of {a.observations} ({o.share}%) [{CATEGORY_REF}]."
            )
        if len(a.periods) > 1:
            led = [p for p in a.periods if a.period_values.get(p, {}).get(top.key) is not None]
            values = ", ".join(f"{p}: {a.period_values[p][top.key]}" for p in led[:6])
            points.append(f"{top.label} by period: {values} [{PERIOD_REF}].")
        if a.comparison and not a.comparison["comparable"]:
            points.append(f"No percentage change is shown: {a.comparison['reason'].lower()}.")
    else:
        points.append("Nothing was recorded in this selection, so no category can be singled out.")
    checks_ok = all(c.server is not None for c in a.checks)
    if checks_ok:
        points.append(
            f"Data checks: {a.checks[0].server} source rows, {a.checks[1].server} counted, "
            f"{a.checks[2].server} excluded and listed, {a.checks[3].server} unknown [{CHECK_REF}]."
        )
    if a.finding:
        f = a.finding
        share = (
            f"{f['numerator']} of {f['denominator']} ({f['share']}%)"
            if f["share"] is not None
            else "unavailable"
        )
        changed = (
            " The source has changed since it was saved; figures above are current."
            if f["source_changed"]
            else ""
        )
        points.append(f"Saved finding {f['reference']}: {share}, {f['period']}.{changed}")

    actions: list[Action] = []
    if a.finding and a.finding["proposed_follow_up"]:
        f = a.finding
        actions.append(
            Action(
                f["proposed_follow_up"],
                f["reviewer_role"],
                f"Saved as {f['reference']} [Follow-up, table tblFollowUp]",
                f["verification_method"] or "Reviewer records the outcome on the finding",
            )
        )
    roles = (
        ["HSE coordinator", "HSE coordinator", "HSE advisor"]
        if a.source == "research"
        else ["Site supervisor", "HSE coordinator", "HSE coordinator"]
    )
    for i, check in enumerate(a.answer.get("next_checks", [])):
        rationale = (
            f"{top.label} is the largest recorded share [{CATEGORY_REF}]"
            if i == 0 and top is not None and a.supported
            else "Needed before the counts can support a stronger conclusion"
        )
        measure = (
            "Answer recorded in a saved finding; source version noted"
            if a.source == "research"
            else "Controls confirmed on site; action verified by an independent HSE coordinator"
        )
        actions.append(Action(check, roles[min(i, len(roles) - 1)], rationale, measure))
    if a.source == "demo":
        open_actions = [
            r for r in a.follow_up.rows if r[1] == "Demo action (fictional)" and r[5] != "Canceled"
        ]
        if open_actions:
            actions.append(
                Action(
                    f"Verify or chase the {len(open_actions)} open demo corrective action(s)",
                    "HSE coordinator",
                    f"{len(open_actions)} not yet verified [Follow-up, table tblFollowUp]",
                    "Each action verified by someone who did not do the work",
                )
            )
    limits = [*a.caveats]
    limits.append(
        "This report proposes reviews; it does not record or change any hazard, action or rating."
    )
    caption = (
        f"Figure 1. {a.unit} by {a.dimension.lower()}, {span}; n = {a.observations}. "
        f"Labels show count and share [{CATEGORY_REF}]."
    )
    return Content(
        title="SafeSite findings report",
        meta=f"{a.title} · {a.classification} · as of {a.as_of.isoformat()} · generated {a.generated_at:%Y-%m-%d %H:%M} UTC",
        banner=(
            "Synthetic demo data: fictional people, sites and events."
            if a.source == "demo"
            else "Public statistics. Counts, not rates; no exposure data."
        ),
        question=a.question,
        headline=a.answer.get("headline", ""),
        points=[_short(p, 320) for p in points],
        chart=category_chart(a),
        chart_caption=caption,
        source=f"Source: {a.source_label}. Version {a.source_version}. Filters: "
        + "; ".join(f"{k}: {v}" for k, v in a.filters)
        + f" [{SOURCE_REF}].",
        citations=[_short(t, 300) for t, _ in a.citations][:5],
        limitations=[_short(x, 260) for x in limits][:MAX_LIMITS],
        actions=[
            Action(
                _short(x.action, 320),
                _short(x.role, 40),
                _short(x.rationale, 150),
                _short(x.measure, 130),
            )
            for x in actions[:MAX_ACTIONS]
        ],
        footer="Workbook: SafeSite_Analysis.xlsx with the same filters. Generated by SafeSite.",
    )


# ------------------------------------------------------------------------------------- docx


def render_docx(a: Analysis) -> bytes:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.shared import Inches, Pt, RGBColor

    c = content(a)
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    for side in ("left_margin", "right_margin"):
        setattr(sec, side, Inches(0.8))
    sec.top_margin, sec.bottom_margin = Inches(0.7), Inches(0.7)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    navy = RGBColor(0x13, 0x23, 0x3A)
    muted = RGBColor(0x56, 0x62, 0x75)

    def para(
        text: str,
        *,
        size: float | None = None,
        bold: bool = False,
        color: RGBColor | None = None,
        style: str | None = None,
        after: float = 4,
    ) -> None:
        p = doc.add_paragraph(style=style)
        run = p.add_run(clean_text(text))
        run.bold = bold
        if size:
            run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = color
        p.paragraph_format.space_after = Pt(after)

    def heading(text: str) -> None:
        para(text, size=13, bold=True, color=navy, after=3)

    para(c.title, size=20, bold=True, color=navy, after=2)
    para(c.meta, size=9, color=muted, after=2)
    para(c.banner, size=9.5, bold=True, color=navy, after=8)
    heading("Question")
    para(c.question, after=6)
    heading("Strongest supported finding")
    para(c.headline, bold=True, after=4)
    for p in c.points:
        para(p, style="List Bullet", after=2)
    if c.chart:
        doc.add_picture(io.BytesIO(c.chart), width=Inches(6.6))
        para(c.chart_caption, size=8.5, color=muted, after=6)
    else:
        para(
            "No chart: nothing was recorded in this selection, so a chart would be empty.",
            color=muted,
            after=6,
        )
    heading("Source")
    para(c.source, size=9, after=2)
    for cite in c.citations:
        para(cite, size=8.5, color=muted, after=1)
    doc.add_page_break()  # type: ignore[no-untyped-call]

    heading("Limitations")
    for lim in c.limitations:
        para(lim, style="List Bullet", after=2)
    heading("Prioritized actions")
    if c.actions:
        table = doc.add_table(rows=1, cols=5)
        table.style = "Light Grid Accent 1"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        for cell, text in zip(
            table.rows[0].cells,
            ("#", "Action", "Owner role", "Rationale", "Follow-up measure"),
            strict=True,
        ):
            cell.text = text
        for i, act in enumerate(c.actions, start=1):
            cells = table.add_row().cells
            for cell, text in zip(
                cells, (str(i), act.action, act.role, act.rationale, act.measure), strict=True
            ):
                cell.text = clean_text(text)
        widths = (Inches(0.3), Inches(2.6), Inches(1.0), Inches(1.5), Inches(1.5))
        table.autofit = False
        for col, w in zip(table.columns, widths, strict=True):
            col.width = w
        for row in table.rows:
            for cell, w in zip(row.cells, widths, strict=True):
                cell.width = w
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.font.size = Pt(9)
    else:
        para("No action is proposed: there is not enough data for one.", color=muted)
    para("", after=2)
    para(
        "Numbers in brackets point to SafeSite_Analysis.xlsx, built from the same filters. "
        "These are proposals for a qualified person to review.",
        size=9,
        color=muted,
    )
    para(c.footer, size=8.5, color=muted)

    stamp = a.generated_at.replace(tzinfo=None)
    core = doc.core_properties
    core.author = "SafeSite"
    core.last_modified_by = "SafeSite"
    core.title = clean_text(f"SafeSite findings: {a.title}", 200)
    core.subject = "Findings report"
    core.comments = ""
    core.keywords = ""
    core.category = ""
    core.created = stamp
    core.modified = stamp
    core.revision = 1
    buf = io.BytesIO()
    doc.save(buf)
    return neutral_app_props(buf.getvalue())


# -------------------------------------------------------------------------------------- pdf


def render_pdf(a: Analysis) -> bytes:
    from fpdf import FPDF
    from fpdf.fonts import FontFace

    c = content(a)
    pdf = FPDF(format="Letter", unit="mm")
    pdf.set_margins(20, 18, 20)
    pdf.set_auto_page_break(True, margin=16)
    navy, muted, ink = (19, 35, 58), (86, 98, 117), (30, 42, 59)
    width = pdf.w - pdf.l_margin - pdf.r_margin

    def text(
        value: str,
        size: float = 10,
        style: str = "",
        color: tuple[int, int, int] = ink,
        gap: float = 1.5,
        h: float = 4.8,
    ) -> None:
        pdf.set_font("Helvetica", style, size)
        pdf.set_text_color(*color)
        pdf.multi_cell(width, h * size / 10, latin1(value), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(gap)

    def heading(value: str) -> None:
        text(value, 12.5, "B", navy, gap=0.5)

    def bullet(value: str, size: float = 10) -> None:
        pdf.set_font("Helvetica", "", size)
        pdf.set_text_color(*ink)
        pdf.cell(4, 4.8 * size / 10, "-")
        pdf.multi_cell(width - 4, 4.8 * size / 10, latin1(value), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(0.6)

    pdf.add_page()
    text(c.title, 19, "B", navy, gap=0.5, h=5.6)
    text(c.meta, 8.5, "", muted, gap=0.5)
    text(c.banner, 9.5, "B", navy, gap=3)
    heading("Question")
    text(c.question, gap=2.5)
    heading("Strongest supported finding")
    text(c.headline, 10, "B", gap=1)
    for p in c.points:
        bullet(p)
    pdf.ln(1.5)
    if c.chart:
        pdf.image(io.BytesIO(c.chart), x=pdf.l_margin, w=width)
        text(c.chart_caption, 8, "", muted, gap=2.5)
    else:
        text(
            "No chart: nothing was recorded in this selection, so a chart would be empty.",
            10,
            "",
            muted,
            gap=2.5,
        )
    heading("Source")
    text(c.source, 8.5, gap=0.8)
    for cite in c.citations:
        text(cite, 8, "", muted, gap=0.3)

    pdf.add_page()
    heading("Limitations")
    for lim in c.limitations:
        bullet(lim)
    pdf.ln(2)
    heading("Prioritized actions")
    if c.actions:
        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(*ink)
        head = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=navy)
        with pdf.table(
            col_widths=(6, 50, 22, 40, 40),
            headings_style=head,
            line_height=4.2,
            text_align="LEFT",
            borders_layout="HORIZONTAL_LINES",
        ) as table:
            row = table.row()
            for h in ("#", "Action", "Owner role", "Rationale", "Follow-up measure"):
                row.cell(h)
            for i, act in enumerate(c.actions, start=1):
                row = table.row()
                for value in (str(i), act.action, act.role, act.rationale, act.measure):
                    row.cell(latin1(value))
    else:
        text("No action is proposed: there is not enough data for one.", 10, "", muted)
    pdf.ln(3)
    text(
        "Numbers in brackets point to SafeSite_Analysis.xlsx, built from the same filters. "
        "These are proposals for a qualified person to review.",
        8.5,
        "",
        muted,
    )
    text(c.footer, 8, "", muted)

    pdf.set_title(latin1(f"SafeSite findings: {a.title}"))
    pdf.set_author("SafeSite")
    pdf.set_creator("SafeSite")
    pdf.set_producer("SafeSite")
    pdf.set_subject("Findings report")
    pdf.set_keywords("")
    pdf.set_creation_date(a.generated_at)
    return bytes(pdf.output())


def text_of_docx(data: bytes) -> str:
    """Plain text of a generated .docx (tests and checks)."""
    xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()
    return re.sub(r"<[^>]+>", " ", xml)

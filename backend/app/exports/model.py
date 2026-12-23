"""One analysis, from exactly one source, ready to render as a workbook or a report.

Numbers come from the functions the app itself uses: `research.summary.summarize` for public
statistics, and `dashboard.build` plus the hazard list (the drill-through scope) for demo
records. Renderers never compute a figure of their own except visible Excel formulas, which
are checked against the server values written next to them.
"""

from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.core.config import get_settings
from app.core.errors import ApiError, invalid
from app.exports.safe import lower_first
from app.models import CorrectiveAction, RiskAssessment
from app.research import catalog
from app.research import summary as research_summary
from app.services import dashboard, hazards
from app.services import findings as findings_svc
from app.services.common import ADMIN, REVIEWERS, Ctx
from app.services.lookup import Names
from app.services.paging import ListParams

Source = Literal["research", "demo"]
BAND_LABELS = {"low": "Low", "moderate": "Moderate", "high": "High", "critical": "Critical"}
BAND_ORDER = {"low": 1, "moderate": 2, "high": 3, "critical": 4}
ACTION_STATUS = {
    "open": "Open",
    "in_progress": "In progress",
    "submitted": "Awaiting verification",
    "verified": "Verified",
    "canceled": "Canceled",
}


@dataclass
class Table:
    """A rectangular block written as one Excel table and cited by name in the report."""

    name: str
    title: str
    columns: list[str]
    rows: list[list[Any]]
    formats: dict[str, str] = field(default_factory=dict)  # column -> Excel number format
    widths: dict[str, int] = field(default_factory=dict)


@dataclass
class CategoryStat:
    key: str
    label: str
    count: int | None  # None: every cell suppressed, so unknown
    share: float | None  # percent, one decimal, as the API returns it
    denominator: int


@dataclass
class Check:
    key: str  # renderer maps the key to a visible formula
    label: str
    server: int
    note: str = ""


@dataclass
class Analysis:
    source: Source
    title: str
    question: str
    classification: str
    source_label: str
    source_version: str
    unit: str
    dimension: str
    as_of: date
    generated_at: datetime
    timezone: str
    coverage: list[tuple[str, str]]
    filters: list[tuple[str, str]]
    definitions: list[tuple[str, str]]
    citations: list[tuple[str, str]]  # (text, url or "")
    refresh: list[str]
    caveats: list[str]
    source_rows: Table
    clean_rows: Table  # fixed columns: see CLEAN_COLUMNS
    exclusions: Table
    unknown_cells: Table
    checks: list[Check]
    reconciliation: list[dict[str, Any]]  # period, server_sum, reference_total, reference_label
    categories: list[CategoryStat]
    observations: int
    periods: list[str]
    period_values: dict[str, dict[str, int | None]]
    comparison: dict[str, Any] | None
    answer: dict[str, Any]
    risk_review: Table
    ratings: Table | None
    follow_up: Table
    finding: dict[str, Any] | None = None

    @property
    def top(self) -> CategoryStat | None:
        known = [c for c in self.categories if c.count]
        return (
            max(known, key=lambda c: (c.count or 0, -self.categories.index(c))) if known else None
        )

    @property
    def supported(self) -> bool:
        return self.answer.get("status") == "supported"


# Clean Data columns, in this order; workbook formulas refer to them by position.
CLEAN_COLUMNS = ["Period", "Category key", "Category", "Value", "Flags", "In selection", "Key"]


def _pct(n: int | None, d: int) -> float | None:
    return research_summary.share(n, d)


def _span(periods: list[str]) -> str:
    if not periods:
        return "no period"
    return periods[0] if len(periods) == 1 else f"{periods[0]}–{periods[-1]}"


def _finding_rows(
    ctx: Ctx, source_type: str, match: dict[str, Any] | None = None
) -> list[list[Any]]:
    """Saved findings for this source as proposals (never mixed with the other source)."""
    if ctx.role not in (*REVIEWERS, ADMIN):
        return []
    out: list[list[Any]] = []
    for f in findings_svc.list_findings(ctx, include_superseded=False):
        if f.source_type != source_type:
            continue
        if match and any(f.filters.get(k) != v for k, v in match.items()):
            continue
        out.append(
            [
                f"{f.reference} v{f.version}",
                "Proposed review (saved finding)",
                f.proposed_follow_up or f.title,
                f.reviewer_role,
                None,
                "Proposed" + (" · source changed since saved" if f.source_changed else ""),
                f.verification_method or "Not recorded",
                None,
            ]
        )
    return out


FOLLOW_UP_COLUMNS = [
    "ID",
    "Type",
    "Proposed action",
    "Role",
    "Target date",
    "Status",
    "Verification method",
    "Verified on",
]


# --------------------------------------------------------------------------------- research


def research(
    ctx: Ctx,
    dataset: str | None,
    periods: list[str] | None,
    categories: list[str] | None,
) -> Analysis:
    dashboard.require_analytics(ctx)
    ds = catalog.get(dataset)
    try:
        sel = research_summary.select(ds, periods, categories)
    except research_summary.SelectionError as exc:
        raise invalid("periods", str(exc)) from exc
    s = research_summary.summarize(ds, sel)
    meta = ds.meta
    labels = dict(ds.categories)
    unit = str(meta["unit"])

    source_rows = Table(
        name="tblSource",
        title="Snapshot rows as imported (published totals and subtotals included)",
        columns=[
            "Line",
            "Period",
            "Category key",
            "Label as published",
            "Row type",
            "Value as published",
            "Unit",
        ],
        rows=[
            [r.line, r.period, r.category_code, r.category_label, r.row_type, r.value, r.unit]
            for r in ds.source_rows
        ],
        formats={"Line": "0"},
        widths={"Label as published": 44, "Unit": 40},
    )
    chosen_p, chosen_c = set(sel.periods), set(sel.categories)
    clean_rows = Table(
        name="tblClean",
        title="Counted rows: standard categories and period keys (blank value = unknown)",
        columns=[*CLEAN_COLUMNS, "Line", "Label as published"],
        rows=[
            [
                r.period,
                r.category_code,
                r.display_label,
                r.value,
                ", ".join(r.flags),
                "Yes" if r.period in chosen_p and r.category_code in chosen_c else "No",
                f"{r.period}|{r.category_code}",
                r.line,
                r.original_label,
            ]
            for r in ds.rows
        ],
        formats={"Value": "#,##0", "Line": "0"},
        widths={"Category": 34, "Label as published": 34, "Key": 36},
    )
    exclusions = Table(
        name="tblExclusions",
        title="Exclusion log: rows kept in Source Data but not counted",
        columns=["Line", "Period", "Category key", "Row type", "Reason"],
        rows=[
            [e.line, e.period, e.category_code, e.row_type, e.reason] for e in ds.quality.excluded
        ],
        formats={"Line": "0"},
        widths={"Reason": 60},
    )
    unknown = Table(
        name="tblUnknown",
        title="Suppressed or missing values (kept as unknown, never zero)",
        columns=["Line", "Period", "Category"],
        rows=[[r.line, r.period, r.display_label] for r in ds.quality.suppressed],
        formats={"Line": "0"},
    )
    q = ds.quality
    duplicates = len(q.duplicates)
    checks = [
        Check("source_rows", "Rows in Source Data", q.raw_rows),
        Check("clean_rows", "Rows in Clean Data", q.retained_rows),
        Check(
            "excluded_rows",
            "Rows in the exclusion log",
            len(q.excluded),
            "Totals, subtotals and invalid rows",
        ),
        Check("unknown_cells", "Unknown (suppressed) values in Clean Data", len(q.suppressed)),
        Check(
            "duplicate_keys",
            "Duplicate period and category keys left in Clean Data",
            0,
            f"{duplicates} duplicate source row(s) were excluded",
        ),
        Check("selected_total", "Recorded count in the selection", s["observations"]),
    ]
    recon = [
        {
            "period": r.period,
            "server_sum": r.components_known,
            "reference_total": r.published_total,
            "reference_label": "Published total",
            "status": r.status,
        }
        for r in q.reconciliation
    ]
    cats = [
        CategoryStat(c["code"], c["label"], c["count"], c["share"], c["denominator"])
        for c in s["categories"]
    ]
    period_values = {p["period"]: dict(p["values"]) for p in s["by_period"]}
    comparison = None
    if s["comparisons"]:
        first = s["comparisons"][0]
        comparison = {
            "from": first["from_period"],
            "to": first["to_period"],
            "comparable": any(c["comparable"] for c in s["comparisons"]),
            "reason": first["reason"],
            "changes": {c["code"]: c["change_pct"] for c in s["comparisons"]},
        }
    span = _span(list(sel.periods))
    series = s["series"] or {}
    ans = s["answer"]
    obs = s["observations"]

    risk_rows: list[list[Any]] = []
    ordered = sorted(cats, key=lambda c: (c.count is None, -(c.count or 0)))
    for i, c in enumerate(ordered):
        first_in_order = i == 0 and ans["status"] == "supported"
        risk_rows.append(
            [
                c.label,
                c.count,
                round(c.share / 100, 4) if c.share is not None else None,
                f"{c.count if c.count is not None else 'Unknown'} of {obs} in {span} "
                "(Dashboard, tblCategories)",
                f"Recorded outcome: {lower_first(unit)} (every record is a fatality claim)",
                "Counts of accepted claims; no exposure data, so not a rate or a risk level",
                meta.get("category_notes", {}).get(c.key, "")
                or "Trade, sub-sector and year of exposure are not in this table",
                (
                    ans["next_checks"][0]
                    if first_in_order and ans["next_checks"]
                    else "Review after the first item; compare with site records"
                ),
            ]
        )
    risk_review = Table(
        name="tblRiskReview",
        title="Proposed review, listed by recorded count (a count is not a risk ranking)",
        columns=[
            "Category",
            "Recorded count",
            "Share of selection",
            "Evidence",
            "Potential consequence",
            "Assumptions",
            "Unresolved questions",
            "Proposed review",
        ],
        rows=risk_rows,
        formats={"Recorded count": "#,##0", "Share of selection": "0.0%"},
        widths={
            "Evidence": 40,
            "Potential consequence": 36,
            "Assumptions": 40,
            "Unresolved questions": 44,
            "Proposed review": 50,
        },
    )
    match = {"dataset": ds.key}
    follow = _finding_rows(ctx, "research", match)
    if not follow:
        follow = [
            [
                "Not saved",
                "Proposed data check (from the answer)",
                text,
                "HSE coordinator",
                None,
                "Proposed",
                "Reviewer records the outcome in a saved finding",
                None,
            ]
            for text in ans["next_checks"]
        ]
    follow_up = Table(
        name="tblFollowUp",
        title="Follow-up: proposals only (public research never creates hazards or actions)",
        columns=FOLLOW_UP_COLUMNS,
        rows=follow,
        formats={"Target date": "yyyy-mm-dd", "Verified on": "yyyy-mm-dd"},
        widths={"Proposed action": 60, "Verification method": 44, "Type": 34},
    )
    retrieved = str(meta.get("retrieved", ""))
    return Analysis(
        source="research",
        title=str(meta["title"]),
        question=f"Which {ds.meta.get('dimension', 'category').lower()} merits a closer review first?",
        classification="Public statistics (published aggregate counts)",
        source_label=f"{meta['publisher']}",
        source_version=ds.version,
        unit=unit,
        dimension=str(meta.get("dimension", "Category")),
        as_of=date.fromisoformat(retrieved) if retrieved else ctx.today,
        generated_at=ctx.now,
        timezone=ctx.tz,
        coverage=[
            ("Geography", str(meta["geography"])),
            ("Industry", str(meta["industry"])),
            ("Periods in dataset", ", ".join(ds.periods)),
            ("Series", str(series.get("label", ""))),
            ("Counting basis", str(series.get("basis", ""))),
            ("Included", str(meta.get("inclusion_criteria", ""))),
        ],
        filters=[
            ("Dataset", ds.key),
            ("Periods", ", ".join(sel.periods) or "none"),
            ("Categories", ", ".join(labels[c] for c in sel.categories) or "none"),
        ],
        definitions=[
            (
                "Recorded count",
                "Sum of the category's counted rows in Clean Data that are in the selection.",
            ),
            (
                "Observations",
                "Sum of all known counts in the selection. Published totals and subtotals are never added.",
            ),
            (
                "Share",
                "Recorded count divided by observations. Shown as unavailable when observations are zero.",
            ),
            (
                "Unknown",
                "A suppressed or missing value. Excluded from counts and listed in Quality Checks; never zero.",
            ),
            (
                "Change %",
                "Only between periods of one comparable series; otherwise counts are shown without a change.",
            ),
            (
                "Not measured",
                "No exposure data (hours or workers), so no rates, causes or risk levels.",
            ),
        ],
        citations=[
            (f"{f['title']} ({f['tables']})", f["landing_url"])
            for f in meta.get("source_files", [])
        ]
        + [(meta["licence"]["attribution"], meta["licence"]["url"])],
        refresh=[
            "Re-import: python -m app.research.importers.alberta --raw-dir ../.research-raw --download "
            "(checks fixed URLs and SHA-256; stops if a file changed).",
            "Then download this workbook again from Research in the app. It does not refresh itself.",
            "If the source version changes, saved findings show a warning and can be refreshed as a new version.",
        ],
        caveats=[*ans["uncertainty"]],
        source_rows=source_rows,
        clean_rows=clean_rows,
        exclusions=exclusions,
        unknown_cells=unknown,
        checks=checks,
        reconciliation=recon,
        categories=cats,
        observations=obs,
        periods=list(sel.periods),
        period_values=period_values,
        comparison=comparison,
        answer=ans,
        risk_review=risk_review,
        ratings=None,
        follow_up=follow_up,
    )


# ------------------------------------------------------------------------------------- demo


def _month(value: datetime, tz: str) -> str:
    return value.astimezone(ZoneInfo(tz)).strftime("%Y-%m")


def _months(start: date, end: date) -> list[str]:
    out: list[str] = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def demo(ctx: Ctx, site_id: uuid.UUID | None, from_: date | None, to: date | None) -> Analysis:
    d = dashboard.build(ctx, site_id, from_, to, None)
    fd = d["filters"]
    start, end = fd["from"], fd["to"]
    cap = get_settings().export_row_cap
    p = ListParams(
        site_id=site_id, status="", from_=start, to=end, page=1, page_size=cap, internal_limit=cap
    )
    page = hazards.list_hazards(ctx, p)
    if page.total > cap:
        raise ApiError(
            422, "too_many_rows", f"More than {cap} hazards in scope; narrow the dates or site."
        )
    names = Names(ctx)
    labels = findings_svc.HAZARD_LABELS
    reported = [h for h in page.items if h.status in hazards.STATUS_GROUPS["reported"]]
    drafts = [h for h in page.items if h.status not in hazards.STATUS_GROUPS["reported"]]

    ids = [h.id for h in reported]
    assessments = (
        ctx.db.scalars(
            select(RiskAssessment)
            .where(RiskAssessment.workspace_id == ctx.ws_id, RiskAssessment.hazard_id.in_(ids))
            .order_by(RiskAssessment.created_at.desc())
        ).all()
        if ids
        else []
    )
    latest: dict[tuple[uuid.UUID, str], RiskAssessment] = {}
    for a in assessments:
        if a.hazard_id is not None:
            latest.setdefault((a.hazard_id, a.kind), a)

    def band(h_id: uuid.UUID, kind: str) -> str:
        a = latest.get((h_id, kind))
        return BAND_LABELS[a.band] if a else "Unassessed"

    source_rows = Table(
        name="tblSource",
        title="Demo hazard records observed in the period (fictional; drafts included here, excluded from counts)",
        columns=[
            "Reference",
            "Site",
            "Title",
            "Category key",
            "Status",
            "Observed (local)",
            "Current rating",
            "Initial rating",
            "Residual rating",
        ],
        rows=[
            [
                h.reference,
                h.site.name,
                h.title,
                h.category,
                h.status,
                h.observed_at.astimezone(ZoneInfo(ctx.tz)).replace(tzinfo=None),
                BAND_LABELS[h.risk.band] if h.risk else "Unassessed",
                band(h.id, "initial"),
                band(h.id, "residual"),
            ]
            for h in page.items
        ],
        formats={"Observed (local)": "yyyy-mm-dd hh:mm"},
        widths={"Title": 48, "Site": 26},
    )
    clean_rows = Table(
        name="tblClean",
        title="Counted hazards: one row each, monthly period key (drafts excluded)",
        columns=[*CLEAN_COLUMNS, "Current rating"],
        rows=[
            [
                _month(h.observed_at, ctx.tz),
                h.category,
                labels.get(h.category, h.category),
                1,
                ", ".join(
                    x
                    for x in (
                        "unassessed" if h.risk is None else "",
                        "voided" if h.status == "voided" else "",
                    )
                    if x
                ),
                "Yes",
                h.reference,
                BAND_LABELS[h.risk.band] if h.risk else "Unassessed",
            ]
            for h in reported
        ],
        formats={"Value": "0"},
        widths={"Category": 18},
    )
    exclusions = Table(
        name="tblExclusions",
        title="Exclusion log: records in Source Data that are not counted",
        columns=["Reference", "Status", "Reason"],
        rows=[
            [h.reference, h.status, "Draft: not yet reported, so not counted on the overview"]
            for h in drafts
        ],
        widths={"Reason": 60},
    )
    unknown = Table(
        name="tblUnknown", title="Missing values", columns=["Reference", "Field"], rows=[]
    )
    totals = {c["category"]: c["count"] for c in d["hazard_category_totals"]}
    obs = int(d["period"]["hazards_reported"])
    cats = [CategoryStat(k, labels.get(k, k), n, _pct(n, obs), obs) for k, n in totals.items()]
    months = _months(start, end)
    by_month: Counter[tuple[str, str]] = Counter(
        (_month(h.observed_at, ctx.tz), str(h.category)) for h in reported
    )
    period_values: dict[str, dict[str, int | None]] = {
        m: {c.key: by_month.get((m, c.key), 0) for c in cats} for m in months
    }
    checks = [
        Check("source_rows", "Rows in Source Data", len(page.items)),
        Check("clean_rows", "Rows in Clean Data", len(reported)),
        Check("excluded_rows", "Rows in the exclusion log", len(drafts), "Drafts"),
        Check("unknown_cells", "Missing counts in Clean Data", 0),
        Check("duplicate_keys", "Duplicate references in Clean Data", 0),
        Check("selected_total", "Hazards reported in the period (overview)", obs),
    ]
    recon = [
        {
            "period": m,
            "server_sum": sum(period_values[m].values()),  # type: ignore[arg-type]
            "reference_total": sum(1 for h in reported if _month(h.observed_at, ctx.tz) == m),
            "reference_label": "Hazard list total",
            "status": "matches",
        }
        for m in months
    ]
    evidence = findings_svc.operational_evidence(
        ctx,
        {
            "site_id": str(site_id) if site_id else None,
            "from": start.isoformat(),
            "to": end.isoformat(),
        },
    )
    top = max(cats, key=lambda c: c.count or 0) if cats and any(c.count for c in cats) else None
    answer = {
        "status": "supported" if top else "insufficient",
        "headline": evidence["answer"]["headline"],
        "evidence": (
            [
                f"{c.label}: {c.count} of {obs} ({c.share}%)"
                for c in sorted(cats, key=lambda c: -(c.count or 0))
                if c.count
            ][:4]
        ),
        "uncertainty": evidence["answer"]["uncertainty"],
        "next_checks": evidence["answer"]["next_checks"],
        "caution": "Fictional demo records. Counts of reports, not rates, causes or risk levels.",
    }

    risk_rows: list[list[Any]] = []
    for c in sorted(cats, key=lambda c: -(c.count or 0)):
        in_cat = [h for h in reported if h.category == c.key]
        rated = [h for h in in_cat if h.risk is not None]
        worst = max(rated, key=lambda h: BAND_ORDER[h.risk.band], default=None)  # type: ignore[union-attr]
        risk_rows.append(
            [
                c.label,
                c.count,
                round(c.share / 100, 4) if c.share is not None else None,
                f"{c.count} of {obs} hazards reported (Dashboard, tblCategories)",
                (
                    f"Highest illustrative current rating: {BAND_LABELS[worst.risk.band]} ({worst.reference})"  # type: ignore[union-attr]
                    if worst
                    else "No illustrative rating yet"
                ),
                "Ratings are illustrative and fictional; counts are reports, not a risk ranking",
                f"{len(in_cat) - len(rated)} of {len(in_cat)} unassessed",
                f"Supervisor reviews the {c.label.lower()} hazards on site and confirms controls"
                if c is top
                else "Review after the first item",
            ]
        )
    risk_review = Table(
        name="tblRiskReview",
        title="Proposed review, listed by number of reports (a count is not a risk ranking)",
        columns=risk_review_columns(),
        rows=risk_rows,
        formats={"Recorded count": "#,##0", "Share of selection": "0.0%"},
        widths={
            "Evidence": 40,
            "Potential consequence": 40,
            "Assumptions": 44,
            "Unresolved questions": 24,
            "Proposed review": 50,
        },
    )
    rating_rows: list[list[Any]] = []
    for h in reported:
        ini, res = latest.get((h.id, "initial")), latest.get((h.id, "residual"))
        if not ini and not res:
            continue
        last = max((a for a in (ini, res) if a), key=lambda a: a.created_at)
        rating_rows.append(
            [
                h.reference,
                labels.get(h.category, h.category),
                BAND_LABELS[ini.band] if ini else "Unassessed",
                ini.score if ini else None,
                BAND_LABELS[res.band] if res else "Unassessed",
                res.score if res else None,
                last.rationale,
                last.control_type,
                last.control_description,
                names.user(last.assessor_id).name,
                last.created_at.astimezone(ZoneInfo(ctx.tz)).date(),
            ]
        )
    ratings = Table(
        name="tblRatings",
        title="Illustrative ratings where assessed in the demo (fictional; unassessed hazards are not listed)",
        columns=[
            "Reference",
            "Category",
            "Initial",
            "Initial score",
            "Residual",
            "Residual score",
            "Rationale",
            "Control type",
            "Control",
            "Assessor",
            "Assessed on",
        ],
        rows=rating_rows,
        formats={"Initial score": "0", "Residual score": "0", "Assessed on": "yyyy-mm-dd"},
        widths={"Rationale": 48, "Control": 40},
    )
    actions = (
        ctx.db.scalars(
            select(CorrectiveAction)
            .where(CorrectiveAction.workspace_id == ctx.ws_id, CorrectiveAction.hazard_id.in_(ids))
            .order_by(CorrectiveAction.reference)
        ).all()
        if ids
        else []
    )
    follow = _finding_rows(ctx, "operational")
    for act in actions:
        owner = names.users.get(act.owner_id)
        follow.append(
            [
                act.reference,
                "Verified demo action" if act.status == "verified" else "Demo action (fictional)",
                act.title,
                owner.job_title if owner else "",
                act.due_date,
                ACTION_STATUS.get(act.status, act.status),
                "Independent verification by an HSE coordinator who did not do the work",
                act.verified_at.astimezone(ZoneInfo(ctx.tz)).date() if act.verified_at else None,
            ]
        )
    follow_up = Table(
        name="tblFollowUp",
        title="Follow-up: saved proposals and demo corrective actions (verified ones marked)",
        columns=FOLLOW_UP_COLUMNS,
        rows=follow,
        formats={"Target date": "yyyy-mm-dd", "Verified on": "yyyy-mm-dd"},
        widths={"Proposed action": 50, "Verification method": 44, "Type": 30},
    )
    site_name = names.site(site_id).name if site_id else "All sites you can see"
    return Analysis(
        source="demo",
        title="Hazards reported in the demo workspace",
        question="Which hazard category was reported most often, and what review does it need?",
        classification="Synthetic demo records (fictional people, sites and events)",
        source_label="SafeSite demo workspace (fictional)",
        source_version=str(evidence["source_version"]),
        unit="Hazards reported",
        dimension="Hazard category",
        as_of=end,
        generated_at=ctx.now,
        timezone=ctx.tz,
        coverage=[
            ("Workspace", ctx.workspace.name),
            ("Site", site_name),
            ("Dates", f"{start.isoformat()} to {end.isoformat()} (date observed, {ctx.tz})"),
            (
                "Included",
                "Hazards observed in the period, drafts excluded (same scope as the overview)",
            ),
        ],
        filters=[("Site", site_name), ("From", start.isoformat()), ("To", end.isoformat())],
        definitions=[
            (
                "Hazards reported",
                "Hazards observed in the period, excluding drafts, as on the overview.",
            ),
            (
                "Share",
                "Category count divided by hazards reported; unavailable when none were reported.",
            ),
            (
                "Current rating",
                "The latest rating of any kind. Unassessed is shown as unassessed, never low.",
            ),
            (
                "Initial / residual",
                "Ratings before and after controls, where assessed. Illustrative only.",
            ),
            (
                "Verified action",
                "Completed by its owner and verified by an HSE coordinator who did not do the work.",
            ),
        ],
        citations=[
            ("Fictional demo workspace generated by SafeSite. No real people, sites or events.", "")
        ],
        refresh=[
            "Download the workbook again from the app after records change. It does not refresh itself."
        ],
        caveats=list(answer["uncertainty"]),  # already states how many are unassessed
        source_rows=source_rows,
        clean_rows=clean_rows,
        exclusions=exclusions,
        unknown_cells=unknown,
        checks=checks,
        reconciliation=recon,
        categories=cats,
        observations=obs,
        periods=months,
        period_values=period_values,
        comparison={
            "from": months[0],
            "to": months[-1],
            "comparable": False,
            "reason": "First and last months may be partial, so no % change is shown",
            "changes": {},
        }
        if len(months) > 1
        else None,
        answer=answer,
        risk_review=risk_review,
        ratings=ratings,
        follow_up=follow_up,
    )


def risk_review_columns() -> list[str]:
    return [
        "Category",
        "Recorded count",
        "Share of selection",
        "Evidence",
        "Potential consequence",
        "Assumptions",
        "Unresolved questions",
        "Proposed review",
    ]


# ---------------------------------------------------------------------------------- findings


def for_finding(ctx: Ctx, finding_id: uuid.UUID) -> Analysis:
    """The analysis behind a saved finding: its own filters, with the saved values attached."""
    f = findings_svc.detail(ctx, finding_id)
    filters = f.filters
    if f.source_type == "research":
        a = research(ctx, filters.get("dataset"), filters.get("periods"), filters.get("categories"))
    else:
        site = filters.get("site_id")
        a = demo(
            ctx,
            uuid.UUID(site) if site else None,
            date.fromisoformat(filters["from"]) if filters.get("from") else None,
            date.fromisoformat(filters["to"]) if filters.get("to") else None,
        )
    a.finding = {
        "reference": f"{f.reference} v{f.version}",
        "title": f.title,
        "numerator": f.numerator,
        "denominator": f.denominator,
        "share": f.share,
        "period": f.period_label,
        "saved_version": f.source_version,
        "source_changed": f.source_changed,
        "interpretation": f.interpretation,
        "proposed_follow_up": f.proposed_follow_up,
        "reviewer_role": f.reviewer_role,
        "verification_method": f.verification_method,
    }
    return a


def build(
    ctx: Ctx,
    source: str | None,
    *,
    dataset: str | None = None,
    periods: list[str] | None = None,
    categories: list[str] | None = None,
    site_id: uuid.UUID | None = None,
    from_: date | None = None,
    to: date | None = None,
    finding_id: uuid.UUID | None = None,
) -> Analysis:
    if finding_id is not None:
        return for_finding(ctx, finding_id)
    if source == "research":
        if site_id or from_ or to:
            raise invalid("source", "Site and dates apply to demo records, not research data")
        return research(ctx, dataset, periods, categories)
    if source == "demo":
        if dataset or periods is not None or categories is not None:
            raise invalid("source", "Dataset, periods and categories apply to research data")
        return demo(ctx, site_id, from_, to)
    raise invalid("source", "Choose a source: research or demo (they are never combined)")

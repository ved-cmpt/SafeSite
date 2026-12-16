"""Tabular registers and CSV exports with formula-injection protection."""

from __future__ import annotations

import csv
import io
import re
import uuid
from collections.abc import Callable
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.core.config import get_settings
from app.core.errors import ApiError, not_found
from app.core.ratelimit import hit
from app.services import actions, hazards, incidents, inspections
from app.services.common import Ctx, audit
from app.services.dashboard import require_analytics
from app.services.paging import ListParams

_NUMERIC = re.compile(r"^-?\d+(\.\d+)?$")
_RISKY_FIRST = ("=", "+", "-", "@", "\t", "\r", "\n")


def safe_cell(value: Any) -> str:
    """Neutralise spreadsheet formulas while keeping genuine numbers numeric."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    if _NUMERIC.match(text):
        return text
    stripped = text.lstrip("  \x0b\x0c")
    if text.startswith(_RISKY_FIRST) or (stripped != text and stripped.startswith(_RISKY_FIRST)):
        return "'" + text
    return text


Report = tuple[str, list[str], Callable[[Ctx, ListParams], tuple[list[list[Any]], int]]]


def _local(ctx: Ctx, value: datetime | None) -> str:
    if value is None:
        return ""
    return value.astimezone(ZoneInfo(ctx.tz)).strftime("%Y-%m-%d %H:%M")


def _hazard_rows(ctx: Ctx, p: ListParams, **kw: Any) -> tuple[list[list[Any]], int]:
    page = hazards.list_hazards(ctx, p, **kw)
    return [
        [
            h.reference,
            h.site.name,
            h.title,
            h.category,
            h.status,
            _local(ctx, h.observed_at),
            h.reporter.name,
            h.risk.band if h.risk else "unassessed",
            h.risk.score if h.risk else "",
            h.risk.review_status if h.risk else "",
            h.open_actions,
        ]
        for h in page.items
    ], page.total


def _incident_rows(ctx: Ctx, p: ListParams, **kw: Any) -> tuple[list[list[Any]], int]:
    page = incidents.list_incidents(ctx, p, **kw)
    return [
        [
            i.reference,
            i.site.name,
            i.kind,
            i.title,
            i.status,
            _local(ctx, i.occurred_at),
            i.reporter.name,
            i.risk.band if i.risk else "unassessed",
            i.open_actions,
        ]
        for i in page.items
    ], page.total


def _action_rows(ctx: Ctx, p: ListParams, **kw: Any) -> tuple[list[list[Any]], int]:
    page = actions.list_actions(ctx, p, **kw)
    return [
        [
            a.reference,
            a.site.name,
            a.source.reference,
            a.title,
            a.priority,
            a.owner.name,
            a.due_date.isoformat(),
            a.status,
            a.is_overdue,
            a.days_overdue,
            a.verifier.name if a.verifier else "",
            _local(ctx, a.verified_at),
            _local(ctx, a.created_at),
        ]
        for a in page.items
    ], page.total


def _inspection_rows(ctx: Ctx, p: ListParams, **kw: Any) -> tuple[list[list[Any]], int]:
    page = inspections.list_inspections(ctx, p, by_submitted=True)
    return [
        [
            i.reference,
            i.site.name,
            i.template.name,
            i.template_version,
            i.area,
            i.inspector.name,
            i.scheduled_for.isoformat(),
            i.status,
            _local(ctx, i.submitted_at),
            i.summary.passed,
            i.summary.failed,
            i.summary.not_applicable,
            "" if i.summary.pass_percentage is None else i.summary.pass_percentage,
        ]
        for i in page.items
    ], page.total


REPORTS: dict[str, tuple[str, str, list[str], Callable[..., tuple[list[list[Any]], int]]]] = {
    "hazards": (
        "Hazard register",
        "Observation date",
        [
            "Reference",
            "Site",
            "Title",
            "Category",
            "Status",
            "Observed (local)",
            "Reporter",
            "Latest risk band",
            "Latest risk score",
            "Rating review",
            "Open actions",
        ],
        _hazard_rows,
    ),
    "incidents": (
        "Incident and near-miss register",
        "Occurrence date",
        [
            "Reference",
            "Site",
            "Type",
            "Title",
            "Status",
            "Occurred (local)",
            "Reporter",
            "Latest risk band",
            "Open actions",
        ],
        _incident_rows,
    ),
    "actions": (
        "Corrective action register",
        "Created date",
        [
            "Reference",
            "Site",
            "Source",
            "Title",
            "Priority",
            "Owner",
            "Due date",
            "Status",
            "Overdue",
            "Days overdue",
            "Verifier",
            "Verified (local)",
            "Created (local)",
        ],
        _action_rows,
    ),
    "inspections": (
        "Inspection register",
        "Submitted date",
        [
            "Reference",
            "Site",
            "Template",
            "Version",
            "Area",
            "Inspector",
            "Scheduled",
            "Status",
            "Submitted (local)",
            "Pass",
            "Fail",
            "N/A",
            "Pass % (excl. N/A)",
        ],
        _inspection_rows,
    ),
}

EXTRA_FILTERS = {
    "hazards": ("category", "risk_band"),
    "incidents": ("kind", "risk_band"),
    "actions": ("overdue", "priority", "source_type", "owner_id"),
    "inspections": (),
}


def _spec(key: str) -> tuple[str, str, list[str], Callable[..., tuple[list[list[Any]], int]]]:
    if key not in REPORTS:
        raise not_found("Report")
    return REPORTS[key]


def _extras(key: str, extra: dict[str, Any]) -> dict[str, Any]:
    allowed = EXTRA_FILTERS[key]
    return {k: v for k, v in extra.items() if k in allowed and v not in (None, "", False)}


def report(ctx: Ctx, key: str, p: ListParams, extra: dict[str, Any]) -> dict[str, Any]:
    require_analytics(ctx)
    title, date_basis, columns, fn = _spec(key)
    rows, total = fn(ctx, p, **_extras(key, extra))
    return {
        "key": key,
        "title": title,
        "date_basis": date_basis,
        "columns": columns,
        "rows": rows,
        "total": total,
        "page": p.page,
        "page_size": p.page_size,
        "generated_at": ctx.now,
        "synthetic_data": True,
    }


def export_csv(ctx: Ctx, key: str, p: ListParams, extra: dict[str, Any]) -> tuple[str, str]:
    require_analytics(ctx)
    title, date_basis, columns, fn = _spec(key)
    settings = get_settings()
    hit(
        f"exports:{ctx.ws_id}",
        settings.demo_max_exports_per_hour,
        3600,
        f"Export limit reached ({settings.demo_max_exports_per_hour} per hour). Try later.",
    )
    cap = settings.export_row_cap
    p.page, p.page_size, p.internal_limit = 1, cap, cap
    filters = _extras(key, extra)
    rows, total = fn(ctx, p, **filters)
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    described = {
        "site_id": p.site_id,
        "status": p.status,
        "search": p.q,
        "from": p.from_,
        "to": p.to,
        **filters,
    }
    filter_text = "; ".join(f"{k}={v}" for k, v in described.items() if v not in (None, ""))
    meta = [
        ["SafeSite export", "SYNTHETIC DEMO DATA - fictional records only"],
        ["Report", title],
        ["Generated (UTC)", ctx.now.strftime("%Y-%m-%d %H:%M:%S")],
        ["Workspace timezone", ctx.tz],
        ["Date filter basis", date_basis + " (inclusive start, end of local day)"],
        ["Filters", filter_text or "none"],
        ["Rows", f"{len(rows)} of {total}" + (f" (capped at {cap})" if total > cap else "")],
        [],
    ]
    for line in meta:
        writer.writerow([safe_cell(c) for c in line])
    writer.writerow(columns)
    for row in rows:
        writer.writerow([safe_cell(c) for c in row])
    audit(ctx, "workspace", ctx.ws_id, "exported", after={"report": key, "rows": len(rows)})
    filename = f"safesite-{key}-{ctx.today.isoformat()}.csv"
    return buf.getvalue(), filename


def parse_extra(
    category: str | None,
    risk_band: str | None,
    kind: str | None,
    overdue: bool,
    priority: str | None,
    source_type: str | None,
    owner_id: uuid.UUID | None,
) -> dict[str, Any]:
    return {
        "category": category,
        "risk_band": risk_band,
        "kind": kind,
        "overdue": overdue,
        "priority": priority,
        "source_type": source_type,
        "owner_id": owner_id,
    }


def as_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ApiError(422, "validation_error", "Invalid date", {"date": value}) from exc

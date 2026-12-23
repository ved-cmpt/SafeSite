"""Dashboard metrics. Definitions follow the product specification (FR-08) exactly.

Report dates: hazards = observed_at, incidents = occurred_at, inspections = submitted_at,
actions = created_at. Periods are inclusive of the start date and end at the local midnight
after the end date (workspace timezone), converted to UTC. Backlog figures are as of now.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from sqlalchemy import Date, Select, and_, case, cast, func, literal, select

from app.core.errors import ApiError, invalid
from app.core.timeutil import local_range_utc
from app.models import (
    CorrectiveAction,
    Hazard,
    Incident,
    Inspection,
    InspectionAnswer,
    RiskAssessment,
    Site,
)
from app.services import actions as actions_svc
from app.services import hazards as hazards_svc
from app.services import incidents as incidents_svc
from app.services.common import ADMIN, REVIEWERS, Ctx
from app.services.lookup import latest_band_subquery

HAZARD_CATEGORIES = (
    "fall",
    "struck_by",
    "electrical",
    "equipment",
    "ergonomics",
    "environmental",
    "other",
)
INCIDENT_KINDS = ("near_miss", "injury_illness", "property_damage", "environmental", "other")
AGING_BUCKETS = (
    (0, 7, "0–7 days"),
    (8, 30, "8–30 days"),
    (31, 60, "31–60 days"),
    (61, 100000, "Over 60 days"),
)
DEFAULT_PERIOD_DAYS = 90


def percentage(numerator: int, denominator: int) -> float | None:
    """Share in percent, one decimal. None means unavailable (empty denominator), not zero."""
    return round(100 * numerator / denominator, 1) if denominator else None


def availability(denominator: int) -> str:
    return "ok" if denominator else "unavailable"


class Filters:
    def __init__(
        self,
        ctx: Ctx,
        site_id: uuid.UUID | None,
        from_: date | None,
        to: date | None,
        category: str | None,
    ) -> None:
        if site_id is not None and site_id not in ctx.site_ids:
            raise ApiError(404, "not_found", "Site not found")
        if category is not None and category not in HAZARD_CATEGORIES:
            raise invalid("category", "Unknown category")
        self.to = to or ctx.today
        self.from_ = from_ or (self.to - timedelta(days=DEFAULT_PERIOD_DAYS - 1))
        if self.from_ > self.to:
            raise invalid("to", "End date is before start date")
        if (self.to - self.from_).days > 731:
            raise invalid("from", "Choose a period of two years or less")
        self.site_ids = [site_id] if site_id else sorted(ctx.site_ids)
        self.site_id = site_id
        self.category = category
        self.start, self.end = local_range_utc(self.from_, self.to, ctx.tz)
        self.tz = ctx.tz

    def describe(self) -> dict[str, Any]:
        return {
            "site_id": self.site_id,
            "from": self.from_,
            "to": self.to,
            "category": self.category,
            "timezone": self.tz,
            "period_utc": {"start": self.start, "end_exclusive": self.end},
        }


def _hazards(ctx: Ctx, f: Filters) -> Select[Any]:
    q = hazards_svc.visible(ctx).where(Hazard.site_id.in_(f.site_ids), Hazard.status != "draft")
    if f.category:
        q = q.where(Hazard.category == f.category)
    return q


def _count(ctx: Ctx, q: Select[Any]) -> int:
    return int(ctx.db.scalar(select(func.count()).select_from(q.order_by(None).subquery())) or 0)


def _week(col: Any, tz: str) -> Any:
    return func.date_trunc("week", func.timezone(tz, col))


def require_analytics(ctx: Ctx) -> None:
    ctx.require_role(
        *REVIEWERS,
        ADMIN,
        message="Dashboards are available to supervisors, HSE coordinators and administrators",
    )


def build(
    ctx: Ctx, site_id: uuid.UUID | None, from_: date | None, to: date | None, category: str | None
) -> dict[str, Any]:
    require_analytics(ctx)
    f = Filters(ctx, site_id, from_, to, category)
    today = ctx.today

    # ---------------- backlog (as of now, selected sites)
    hz_all = _hazards(ctx, f)
    open_hazards = _count(ctx, hz_all.where(Hazard.status.in_(hazards_svc.OPEN_STATES)))
    inc_all = incidents_svc.visible(ctx).where(Incident.site_id.in_(f.site_ids))
    open_incidents = _count(ctx, inc_all.where(Incident.status.in_(incidents_svc.OPEN_STATES)))
    act_all = actions_svc.visible(ctx).where(CorrectiveAction.site_id.in_(f.site_ids))
    open_actions = act_all.where(CorrectiveAction.status.in_(actions_svc.NONTERMINAL))
    overdue = _count(ctx, open_actions.where(CorrectiveAction.due_date < today))
    awaiting_verification = _count(ctx, act_all.where(CorrectiveAction.status == "submitted"))
    band = latest_band_subquery("hazard_id")
    latest_status = (
        select(RiskAssessment.review_status)
        .where(RiskAssessment.hazard_id == Hazard.id)
        .order_by(RiskAssessment.created_at.desc(), RiskAssessment.id)
        .limit(1)
        .correlate(Hazard)
        .scalar_subquery()
    )
    awaiting_hse = _count(
        ctx,
        hz_all.where(
            Hazard.status.in_(hazards_svc.OPEN_STATES),
            band.in_(("high", "critical")),
            latest_status == "proposed",
        ),
    )

    # ---------------- period metrics
    hz_period = hz_all.where(Hazard.observed_at >= f.start, Hazard.observed_at < f.end)
    inc_period = inc_all.where(
        Incident.status != "draft", Incident.occurred_at >= f.start, Incident.occurred_at < f.end
    )
    incidents_by_kind = dict.fromkeys(INCIDENT_KINDS, 0)
    kind_sub = inc_period.subquery()
    for kind, n in ctx.db.execute(
        select(kind_sub.c.kind, func.count()).group_by(kind_sub.c.kind)
    ).all():
        incidents_by_kind[kind] = int(n)

    acts_created = act_all.where(
        CorrectiveAction.created_at >= f.start,
        CorrectiveAction.created_at < f.end,
        CorrectiveAction.status != "canceled",
    )
    denominator = _count(ctx, acts_created)
    verified = _count(ctx, acts_created.where(CorrectiveAction.status == "verified"))

    ins_scope = select(Inspection.id).where(
        Inspection.workspace_id == ctx.ws_id,
        Inspection.site_id.in_(f.site_ids),
        Inspection.submitted_at.is_not(None),
        Inspection.submitted_at >= f.start,
        Inspection.submitted_at < f.end,
    )
    answer_counts = dict(
        ctx.db.execute(
            select(InspectionAnswer.result, func.count())
            .where(InspectionAnswer.inspection_id.in_(ins_scope))
            .group_by(InspectionAnswer.result)
        ).all()
    )
    passed, failed, na = (int(answer_counts.get(k, 0)) for k in ("pass", "fail", "na"))

    # ---------------- risk distribution (hazards observed in period, latest rating)
    hz_sub = hz_period.where(Hazard.status != "voided").subquery()
    risk_rows: dict[str | None, int] = dict(
        ctx.db.execute(
            select(
                select(RiskAssessment.band)
                .where(RiskAssessment.hazard_id == hz_sub.c.id)
                .order_by(RiskAssessment.created_at.desc(), RiskAssessment.id)
                .limit(1)
                .scalar_subquery()
                .label("band"),
                func.count(),
            )
            .select_from(hz_sub)
            .group_by("band")
        ).all()
    )
    risk_distribution = [
        {"band": b, "count": int(risk_rows.get(b, 0))}
        for b in ("low", "moderate", "high", "critical")
    ]
    unassessed = int(risk_rows.get(None, 0))

    # ---------------- time series (weekly, local time)
    inc_sub = inc_period.subquery()
    weekly_inc: dict[str, dict[str, int]] = {}
    for week, kind, n in ctx.db.execute(
        select(_week(inc_sub.c.occurred_at, f.tz).label("w"), inc_sub.c.kind, func.count())
        .group_by("w", inc_sub.c.kind)
        .order_by("w")
    ).all():
        key = week.date().isoformat()
        weekly_inc.setdefault(key, dict.fromkeys(INCIDENT_KINDS, 0))[kind] = int(n)
    hz_sub2 = hz_period.subquery()
    weekly_hz: dict[str, dict[str, int]] = {}
    category_totals = dict.fromkeys(HAZARD_CATEGORIES, 0)
    for week, cat, n in ctx.db.execute(
        select(_week(hz_sub2.c.observed_at, f.tz).label("w"), hz_sub2.c.category, func.count())
        .group_by("w", hz_sub2.c.category)
        .order_by("w")
    ).all():
        key = week.date().isoformat()
        weekly_hz.setdefault(key, dict.fromkeys(HAZARD_CATEGORIES, 0))[cat] = int(n)
        category_totals[cat] += int(n)
    weeks = _week_keys(f.from_, f.to)

    # ---------------- inspection outcomes per inspection
    outcomes = []
    for ref, ins_id, res_pass, res_fail, res_na in ctx.db.execute(
        select(
            Inspection.reference,
            Inspection.id,
            func.count().filter(InspectionAnswer.result == "pass"),
            func.count().filter(InspectionAnswer.result == "fail"),
            func.count().filter(InspectionAnswer.result == "na"),
        )
        .join(InspectionAnswer, InspectionAnswer.inspection_id == Inspection.id)
        .where(Inspection.id.in_(ins_scope))
        .group_by(Inspection.reference, Inspection.id)
        .order_by(Inspection.reference)
    ).all():
        outcomes.append(
            {
                "reference": ref,
                "id": ins_id,
                "pass": int(res_pass),
                "fail": int(res_fail),
                "na": int(res_na),
            }
        )

    # ---------------- overdue by site, action aging (as of now)
    open_sub = open_actions.subquery()
    by_site = {sid: {"open": 0, "overdue": 0} for sid in f.site_ids}
    for sid, n_open, n_overdue in ctx.db.execute(
        select(
            open_sub.c.site_id, func.count(), func.count().filter(open_sub.c.due_date < today)
        ).group_by(open_sub.c.site_id)
    ).all():
        by_site[sid] = {"open": int(n_open), "overdue": int(n_overdue)}
    site_names = dict(
        ctx.db.execute(select(Site.id, Site.name).where(Site.id.in_(f.site_ids))).all()
    )
    ordered = sorted(by_site.items(), key=lambda kv: (-kv[1]["overdue"], site_names.get(kv[0], "")))
    overdue_by_site: list[dict[str, Any]] = [
        {"site_id": sid, "site": site_names.get(sid, "?"), **counts} for sid, counts in ordered
    ]

    # Age in whole local calendar days since the action was created (as of today).
    age_days = literal(today, Date) - cast(func.timezone(f.tz, open_sub.c.created_at), Date)
    aging_expr = case(
        *[(and_(age_days >= lo, age_days <= hi), label) for lo, hi, label in AGING_BUCKETS],
        else_="Over 60 days",
    )
    aging_counts: dict[str, int] = dict(
        ctx.db.execute(select(aging_expr.label("bucket"), func.count()).group_by("bucket")).all()
    )
    aging = [
        {"bucket": label, "count": int(aging_counts.get(label, 0))}
        for _lo, _hi, label in AGING_BUCKETS
    ]

    return {
        "filters": f.describe(),
        "as_of": ctx.now,
        "backlog": {
            "open_hazards": open_hazards,
            "open_incidents": open_incidents,
            "open_actions": _count(ctx, open_actions),
            "overdue_actions": overdue,
            "awaiting_verification": awaiting_verification,
            "awaiting_hse_review": awaiting_hse,
        },
        "period": {
            "hazards_reported": _count(ctx, hz_period),
            "incidents_reported": _count(ctx, inc_period),
            "near_misses": incidents_by_kind["near_miss"],
            "incidents_by_kind": incidents_by_kind,
            "verified_closure_rate": {
                "verified": verified,
                "denominator": denominator,
                "rate": percentage(verified, denominator),
                "status": availability(denominator),
            },
            "inspection_pass": {
                "pass": passed,
                "fail": failed,
                "not_applicable": na,
                "percentage": percentage(passed, passed + failed),
                "status": availability(passed + failed),
                "inspections": len(outcomes),
            },
        },
        "risk_distribution": {"bands": risk_distribution, "unassessed": unassessed},
        "incidents_over_time": [
            {"week": w, **weekly_inc.get(w, dict.fromkeys(INCIDENT_KINDS, 0))} for w in weeks
        ],
        "hazard_category_trend": [
            {"week": w, **weekly_hz.get(w, dict.fromkeys(HAZARD_CATEGORIES, 0))} for w in weeks
        ],
        "hazard_category_totals": [{"category": c, "count": n} for c, n in category_totals.items()],
        "inspection_outcomes": outcomes,
        "overdue_by_site": overdue_by_site,
        "action_aging": aging,
    }


def _week_keys(start: date, end: date) -> list[str]:
    first = start - timedelta(days=start.weekday())
    out = []
    while first <= end:
        out.append(first.isoformat())
        first += timedelta(days=7)
    return out

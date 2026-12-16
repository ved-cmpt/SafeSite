"""Batch lookups that keep list endpoints free of N+1 queries."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on

from app.models import CorrectiveAction, RiskAssessment, Site, User
from app.schemas.common import Ref
from app.schemas.records import RiskSummary
from app.services.common import Ctx
from app.services.gates import RESOLVED_ACTION_STATES


class Names:
    """Users and sites of one workspace (small, loaded once per request)."""

    def __init__(self, ctx: Ctx) -> None:
        self.users = {
            u.id: u for u in ctx.db.scalars(select(User).where(User.workspace_id == ctx.ws_id))
        }
        self.sites = {
            s.id: s for s in ctx.db.scalars(select(Site).where(Site.workspace_id == ctx.ws_id))
        }

    def user(self, user_id: uuid.UUID) -> Ref:
        u = self.users.get(user_id)
        return Ref(id=user_id, name=u.display_name if u else "Unknown")

    def user_opt(self, user_id: uuid.UUID | None) -> Ref | None:
        return self.user(user_id) if user_id else None

    def site(self, site_id: uuid.UUID) -> Ref:
        s = self.sites.get(site_id)
        return Ref(id=site_id, name=s.name if s else "Unknown site")


def latest_risks(ctx: Ctx, ids: Sequence[uuid.UUID], column: str) -> dict[uuid.UUID, RiskSummary]:
    if not ids:
        return {}
    col = getattr(RiskAssessment, column)
    rows = ctx.db.scalars(
        select(RiskAssessment)
        .where(RiskAssessment.workspace_id == ctx.ws_id, col.in_(list(ids)))
        .order_by(col, RiskAssessment.created_at.desc(), RiskAssessment.id)
        .ext(distinct_on(col))
    )
    out: dict[uuid.UUID, RiskSummary] = {}
    for r in rows:
        out[getattr(r, column)] = RiskSummary(
            id=r.id,
            kind=r.kind,
            likelihood=r.likelihood,
            severity=r.severity,
            score=r.likelihood * r.severity,
            band=r.band,
            review_status=r.review_status,
        )
    return out


def open_action_counts(ctx: Ctx, ids: Sequence[uuid.UUID], column: str) -> dict[uuid.UUID, int]:
    if not ids:
        return {}
    col = getattr(CorrectiveAction, column)
    rows = ctx.db.execute(
        select(col, func.count())
        .where(
            CorrectiveAction.workspace_id == ctx.ws_id,
            col.in_(list(ids)),
            CorrectiveAction.status.not_in(RESOLVED_ACTION_STATES),
        )
        .group_by(col)
    )
    return {row[0]: int(row[1]) for row in rows}


def latest_band_subquery(column: str):  # type: ignore[no-untyped-def]
    from app.models import Hazard, Incident

    parent = Hazard if column == "hazard_id" else Incident
    col = getattr(RiskAssessment, column)
    return (
        select(RiskAssessment.band)
        .where(col == parent.id)
        .order_by(RiskAssessment.created_at.desc(), RiskAssessment.id)
        .limit(1)
        .correlate(parent)
        .scalar_subquery()
    )

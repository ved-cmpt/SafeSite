"""Illustrative 5x5 risk matrix. Scores are derived here and stored by the database."""

from __future__ import annotations

import uuid
from typing import Literal

from sqlalchemy import select

from app.core.errors import ApiError, conflict, forbidden, not_found
from app.models import RiskAssessment
from app.services.common import HSE, REVIEWERS, Ctx, audit, notify, users_at_site

MATRIX_VERSION = "illustrative-5x5-v1"
LIKELIHOOD_LABELS = {1: "Rare", 2: "Unlikely", 3: "Possible", 4: "Likely", 5: "Almost certain"}
SEVERITY_LABELS = {1: "Minor", 2: "Low", 3: "Moderate", 4: "Major", 5: "Severe"}
HIGH_BANDS = ("high", "critical")

Band = Literal["low", "moderate", "high", "critical"]


def score_of(likelihood: int, severity: int) -> int:
    if likelihood not in LIKELIHOOD_LABELS or severity not in SEVERITY_LABELS:
        raise ApiError(
            422,
            "validation_error",
            "Likelihood and severity must each be between 1 and 5",
            {"likelihood": "1–5", "severity": "1–5"},
        )
    return likelihood * severity


def band_for(score: int) -> Band:
    if not 1 <= score <= 25:
        raise ValueError(f"score out of range: {score}")
    if score <= 4:
        return "low"
    if score <= 9:
        return "moderate"
    if score <= 16:
        return "high"
    return "critical"


def latest(
    ctx: Ctx, *, hazard_id: uuid.UUID | None = None, incident_id: uuid.UUID | None = None
) -> RiskAssessment | None:
    q = select(RiskAssessment).where(RiskAssessment.workspace_id == ctx.ws_id)
    if hazard_id is not None:
        q = q.where(RiskAssessment.hazard_id == hazard_id)
    else:
        q = q.where(RiskAssessment.incident_id == incident_id)
    return ctx.db.scalar(q.order_by(RiskAssessment.created_at.desc(), RiskAssessment.id).limit(1))


def history(
    ctx: Ctx, *, hazard_id: uuid.UUID | None = None, incident_id: uuid.UUID | None = None
) -> list[RiskAssessment]:
    q = select(RiskAssessment).where(RiskAssessment.workspace_id == ctx.ws_id)
    if hazard_id is not None:
        q = q.where(RiskAssessment.hazard_id == hazard_id)
    else:
        q = q.where(RiskAssessment.incident_id == incident_id)
    return list(ctx.db.scalars(q.order_by(RiskAssessment.created_at, RiskAssessment.id)))


def needs_hse_review(assessment: RiskAssessment | None) -> bool:
    return (
        assessment is not None
        and assessment.band in HIGH_BANDS
        and assessment.review_status != "reviewed"
    )


def create(
    ctx: Ctx,
    *,
    resource_type: Literal["hazard", "incident"],
    resource_id: uuid.UUID,
    site_id: uuid.UUID,
    reference: str,
    kind: str,
    likelihood: int,
    severity: int,
    rationale: str,
    control_type: str,
    control_description: str,
) -> RiskAssessment:
    ctx.require_role(*REVIEWERS, message="Only supervisors and HSE coordinators can assess risk")
    score = score_of(likelihood, severity)
    band = band_for(score)
    parent = (
        {"hazard_id": resource_id} if resource_type == "hazard" else {"incident_id": resource_id}
    )
    if kind == "residual" and latest(ctx, **parent) is None:
        raise conflict("initial_assessment_required", "Record an initial rating first")
    is_hse = ctx.role == HSE
    row = RiskAssessment(
        workspace_id=ctx.ws_id,
        kind=kind,
        likelihood=likelihood,
        severity=severity,
        band=band,
        matrix_version=MATRIX_VERSION,
        rationale=rationale,
        control_type=control_type,
        control_description=control_description,
        assessor_id=ctx.user.id,
        review_status="reviewed" if is_hse else "proposed",
        reviewed_by_id=ctx.user.id if is_hse else None,
        reviewed_at=ctx.now if is_hse else None,
        created_at=ctx.now,
        **parent,
    )
    ctx.db.add(row)
    ctx.db.flush()
    audit(
        ctx,
        resource_type,
        resource_id,
        "risk_assessed",
        after={
            "kind": kind,
            "likelihood": likelihood,
            "severity": severity,
            "score": score,
            "band": band,
            "review_status": row.review_status,
        },
        reason=rationale,
    )
    if band in HIGH_BANDS:
        notify(
            ctx.db,
            ctx.ws_id,
            users_at_site(ctx.db, ctx.ws_id, site_id, [HSE]),
            type_="high_risk",
            priority="high",
            resource_type=resource_type,
            resource_id=resource_id,
            title=f"{reference} rated {band} ({score}) — HSE review "
            + ("recorded" if is_hse else "required"),
            exclude=ctx.user.id,
        )
    return row


def review(
    ctx: Ctx, assessment_id: uuid.UUID, resource_type: str, resource_id: uuid.UUID
) -> RiskAssessment:
    if ctx.role != HSE:
        raise forbidden("Only HSE coordinators can review risk ratings")
    row = ctx.db.scalar(
        select(RiskAssessment)
        .where(RiskAssessment.id == assessment_id, RiskAssessment.workspace_id == ctx.ws_id)
        .with_for_update()
    )
    parent_id = (
        row.hazard_id if row and resource_type == "hazard" else (row.incident_id if row else None)
    )
    if row is None or parent_id != resource_id:
        raise not_found("Assessment")
    if row.review_status == "reviewed":
        raise conflict("already_reviewed", "This rating has already been reviewed")
    row.review_status = "reviewed"
    row.reviewed_by_id = ctx.user.id
    row.reviewed_at = ctx.now
    audit(
        ctx,
        resource_type,
        resource_id,
        "risk_reviewed",
        before={"review_status": "proposed"},
        after={
            "review_status": "reviewed",
            "band": row.band,
            "score": row.likelihood * row.severity,
        },
    )
    return row

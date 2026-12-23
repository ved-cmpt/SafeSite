"""Hazard and incident endpoints, including risk assessments."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.deps import CtxDep, ListDep
from app.schemas.common import Page, TransitionIn
from app.schemas.records import (
    AssessmentIn,
    AssessmentOut,
    HazardCreate,
    HazardOut,
    HazardPatch,
    IncidentCreate,
    IncidentOut,
    IncidentPatch,
)
from app.services import hazards, incidents, risk
from app.services.common import Ctx
from app.services.lookup import Names

router = APIRouter()
Csv = Annotated[str | None, Query(max_length=120)]


def _assessments_out(ctx: Ctx, rows: list) -> list[AssessmentOut]:  # type: ignore[type-arg]
    names = Names(ctx)
    return [
        AssessmentOut(
            id=r.id,
            kind=r.kind,
            likelihood=r.likelihood,
            likelihood_label=risk.LIKELIHOOD_LABELS[r.likelihood],
            severity=r.severity,
            severity_label=risk.SEVERITY_LABELS[r.severity],
            score=r.likelihood * r.severity,
            band=r.band,
            matrix_version=r.matrix_version,
            rationale=r.rationale,
            control_type=r.control_type,
            control_description=r.control_description,
            assessor=names.user(r.assessor_id),
            review_status=r.review_status,
            reviewed_by=names.user_opt(r.reviewed_by_id),
            reviewed_at=r.reviewed_at,
            created_at=r.created_at,
        )
        for r in rows
    ]


# ------------------------------------------------------------------ hazards


@router.get("/hazards", response_model=Page[HazardOut], tags=["hazards"])
def list_hazards(
    ctx: CtxDep,
    p: ListDep,
    category: Csv = None,
    risk_band: Csv = None,
    reporter_id: uuid.UUID | None = None,
    mine: bool = False,
) -> Page[HazardOut]:
    return hazards.list_hazards(
        ctx, p, category=category, risk_band=risk_band, reporter_id=reporter_id, mine=mine
    )


@router.post("/hazards", status_code=201, response_model=HazardOut, tags=["hazards"])
def create_hazard(body: HazardCreate, ctx: CtxDep) -> HazardOut:
    h = hazards.create(ctx, body)
    ctx.db.commit()
    return hazards.to_out(ctx, [h])[0]


@router.get("/hazards/{hazard_id}", response_model=HazardOut, tags=["hazards"])
def get_hazard(hazard_id: uuid.UUID, ctx: CtxDep) -> HazardOut:
    return hazards.to_out(ctx, [hazards.get_visible(ctx, hazard_id)])[0]


@router.patch("/hazards/{hazard_id}", response_model=HazardOut, tags=["hazards"])
def patch_hazard(hazard_id: uuid.UUID, body: HazardPatch, ctx: CtxDep) -> HazardOut:
    h = hazards.patch(ctx, hazard_id, body)
    ctx.db.commit()
    return hazards.to_out(ctx, [h])[0]


@router.post("/hazards/{hazard_id}/transitions", response_model=HazardOut, tags=["hazards"])
def transition_hazard(hazard_id: uuid.UUID, body: TransitionIn, ctx: CtxDep) -> HazardOut:
    h = hazards.transition(ctx, hazard_id, body)
    ctx.db.commit()
    return hazards.to_out(ctx, [h])[0]


@router.get(
    "/hazards/{hazard_id}/assessments", response_model=list[AssessmentOut], tags=["hazards"]
)
def hazard_assessments(hazard_id: uuid.UUID, ctx: CtxDep) -> list[AssessmentOut]:
    h = hazards.get_visible(ctx, hazard_id)
    return _assessments_out(ctx, risk.history(ctx, hazard_id=h.id))


@router.post(
    "/hazards/{hazard_id}/assessments",
    status_code=201,
    response_model=AssessmentOut,
    tags=["hazards"],
)
def assess_hazard(hazard_id: uuid.UUID, body: AssessmentIn, ctx: CtxDep) -> AssessmentOut:
    h = hazards.assessable(ctx, hazard_id)
    row = risk.create(
        ctx,
        resource_type="hazard",
        resource_id=h.id,
        site_id=h.site_id,
        reference=h.reference,
        **body.model_dump(),
    )
    h.version += 1
    ctx.db.commit()
    return _assessments_out(ctx, [row])[0]


@router.post(
    "/hazards/{hazard_id}/assessments/{assessment_id}/review",
    response_model=AssessmentOut,
    tags=["hazards"],
)
def review_hazard_assessment(
    hazard_id: uuid.UUID, assessment_id: uuid.UUID, ctx: CtxDep
) -> AssessmentOut:
    h = hazards.get_visible(ctx, hazard_id, lock=True)
    row = risk.review(ctx, assessment_id, "hazard", h.id)
    h.version += 1
    ctx.db.commit()
    return _assessments_out(ctx, [row])[0]


# ------------------------------------------------------------------ incidents


@router.get("/incidents", response_model=Page[IncidentOut], tags=["incidents"])
def list_incidents(
    ctx: CtxDep,
    p: ListDep,
    kind: Csv = None,
    risk_band: Csv = None,
    mine: bool = False,
    date_basis: Literal["occurred", "reported"] = "occurred",
) -> Page[IncidentOut]:
    return incidents.list_incidents(
        ctx, p, kind=kind, risk_band=risk_band, mine=mine, date_basis=date_basis
    )


@router.post("/incidents", status_code=201, response_model=IncidentOut, tags=["incidents"])
def create_incident(body: IncidentCreate, ctx: CtxDep) -> IncidentOut:
    i = incidents.create(ctx, body)
    ctx.db.commit()
    return incidents.to_out(ctx, [i])[0]


@router.get("/incidents/{incident_id}", response_model=IncidentOut, tags=["incidents"])
def get_incident(incident_id: uuid.UUID, ctx: CtxDep) -> IncidentOut:
    return incidents.to_out(ctx, [incidents.get_visible(ctx, incident_id)])[0]


@router.patch("/incidents/{incident_id}", response_model=IncidentOut, tags=["incidents"])
def patch_incident(incident_id: uuid.UUID, body: IncidentPatch, ctx: CtxDep) -> IncidentOut:
    i = incidents.patch(ctx, incident_id, body)
    ctx.db.commit()
    return incidents.to_out(ctx, [i])[0]


@router.post("/incidents/{incident_id}/transitions", response_model=IncidentOut, tags=["incidents"])
def transition_incident(incident_id: uuid.UUID, body: TransitionIn, ctx: CtxDep) -> IncidentOut:
    i = incidents.transition(ctx, incident_id, body)
    ctx.db.commit()
    return incidents.to_out(ctx, [i])[0]


@router.get(
    "/incidents/{incident_id}/assessments", response_model=list[AssessmentOut], tags=["incidents"]
)
def incident_assessments(incident_id: uuid.UUID, ctx: CtxDep) -> list[AssessmentOut]:
    i = incidents.get_visible(ctx, incident_id)
    return _assessments_out(ctx, risk.history(ctx, incident_id=i.id))


@router.post(
    "/incidents/{incident_id}/assessments",
    status_code=201,
    response_model=AssessmentOut,
    tags=["incidents"],
)
def assess_incident(incident_id: uuid.UUID, body: AssessmentIn, ctx: CtxDep) -> AssessmentOut:
    i = incidents.assessable(ctx, incident_id)
    row = risk.create(
        ctx,
        resource_type="incident",
        resource_id=i.id,
        site_id=i.site_id,
        reference=i.reference,
        **body.model_dump(),
    )
    i.version += 1
    ctx.db.commit()
    return _assessments_out(ctx, [row])[0]


@router.post(
    "/incidents/{incident_id}/assessments/{assessment_id}/review",
    response_model=AssessmentOut,
    tags=["incidents"],
)
def review_incident_assessment(
    incident_id: uuid.UUID, assessment_id: uuid.UUID, ctx: CtxDep
) -> AssessmentOut:
    i = incidents.get_visible(ctx, incident_id, lock=True)
    row = risk.review(ctx, assessment_id, "incident", i.id)
    i.version += 1
    ctx.db.commit()
    return _assessments_out(ctx, [row])[0]

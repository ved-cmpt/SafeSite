"""Corrective actions, inspection templates and inspections."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CtxDep, ListDep
from app.schemas.common import Page, TransitionIn
from app.schemas.inspections import (
    AnswerIn,
    DispositionIn,
    InspectionCreate,
    InspectionDetail,
    InspectionOut,
    TemplateCreate,
    TemplateOut,
    TemplateVersionCreate,
)
from app.schemas.records import ActionCreate, ActionOut, ActionPatch, ActionTransitionIn
from app.schemas.trail import TrailOut
from app.services import actions, inspections, trail

router = APIRouter()
Csv = Annotated[str | None, Query(max_length=120)]


# ------------------------------------------------------------------ actions


@router.get("/actions", response_model=Page[ActionOut], tags=["actions"])
def list_actions(
    ctx: CtxDep,
    p: ListDep,
    owner_id: uuid.UUID | None = None,
    mine: bool = False,
    overdue: bool = False,
    priority: Csv = None,
    source_type: Annotated[str | None, Query(max_length=12)] = None,
    hazard_id: uuid.UUID | None = None,
    incident_id: uuid.UUID | None = None,
    inspection_id: uuid.UUID | None = None,
) -> Page[ActionOut]:
    return actions.list_actions(
        ctx,
        p,
        owner_id=owner_id,
        mine=mine,
        overdue=overdue,
        priority=priority,
        source_type=source_type,
        hazard_id=hazard_id,
        incident_id=incident_id,
        inspection_id=inspection_id,
    )


@router.post("/actions", status_code=201, response_model=ActionOut, tags=["actions"])
def create_action(body: ActionCreate, ctx: CtxDep) -> ActionOut:
    a = actions.create(ctx, body)
    ctx.db.commit()
    return actions.to_out(ctx, [a])[0]


@router.get("/actions/{action_id}", response_model=ActionOut, tags=["actions"])
def get_action(action_id: uuid.UUID, ctx: CtxDep) -> ActionOut:
    return actions.to_out(ctx, [actions.get_visible(ctx, action_id)])[0]


@router.patch("/actions/{action_id}", response_model=ActionOut, tags=["actions"])
def patch_action(action_id: uuid.UUID, body: ActionPatch, ctx: CtxDep) -> ActionOut:
    a = actions.patch(ctx, action_id, body)
    ctx.db.commit()
    return actions.to_out(ctx, [a])[0]


@router.post("/actions/{action_id}/transitions", response_model=ActionOut, tags=["actions"])
def transition_action(action_id: uuid.UUID, body: ActionTransitionIn, ctx: CtxDep) -> ActionOut:
    """Verification and its audit event commit in one transaction under a row lock."""
    a = actions.transition(ctx, action_id, body)
    ctx.db.commit()
    return actions.to_out(ctx, [a])[0]


# ------------------------------------------------------------------ templates


@router.get("/inspection-templates", response_model=list[TemplateOut], tags=["inspections"])
def list_templates(ctx: CtxDep) -> list[TemplateOut]:
    return inspections.list_templates(ctx)


@router.post(
    "/inspection-templates", status_code=201, response_model=TemplateOut, tags=["inspections"]
)
def create_template(body: TemplateCreate, ctx: CtxDep) -> TemplateOut:
    t = inspections.create_template(ctx, body)
    ctx.db.commit()
    return next(x for x in inspections.list_templates(ctx) if x.id == t.id)


@router.post(
    "/inspection-templates/{template_id}/versions",
    status_code=201,
    response_model=TemplateOut,
    tags=["inspections"],
)
def create_template_version(
    template_id: uuid.UUID, body: TemplateVersionCreate, ctx: CtxDep
) -> TemplateOut:
    """Publish a new immutable version. Existing inspections keep their original version."""
    inspections.create_version(ctx, template_id, body)
    ctx.db.commit()
    return next(x for x in inspections.list_templates(ctx) if x.id == template_id)


# ------------------------------------------------------------------ inspections


@router.get("/inspections", response_model=Page[InspectionOut], tags=["inspections"])
def list_inspections(
    ctx: CtxDep, p: ListDep, template_id: uuid.UUID | None = None
) -> Page[InspectionOut]:
    return inspections.list_inspections(ctx, p, template_id)


@router.post("/inspections", status_code=201, response_model=InspectionDetail, tags=["inspections"])
def create_inspection(body: InspectionCreate, ctx: CtxDep) -> InspectionDetail:
    ins = inspections.create(ctx, body)
    ctx.db.commit()
    return inspections.detail(ctx, ins.id)


@router.get("/inspections/{inspection_id}", response_model=InspectionDetail, tags=["inspections"])
def get_inspection(inspection_id: uuid.UUID, ctx: CtxDep) -> InspectionDetail:
    return inspections.detail(ctx, inspection_id)


@router.get("/inspections/{inspection_id}/trail", response_model=TrailOut, tags=["inspections"])
def inspection_trail(inspection_id: uuid.UUID, ctx: CtxDep) -> TrailOut:
    """Failed items with their findings, actions, evidence, returns and verification."""
    return trail.build(ctx, inspection_id)


@router.put(
    "/inspections/{inspection_id}/answers/{item_id}",
    response_model=InspectionDetail,
    tags=["inspections"],
)
def answer_item(
    inspection_id: uuid.UUID, item_id: uuid.UUID, body: AnswerIn, ctx: CtxDep
) -> InspectionDetail:
    inspections.answer(ctx, inspection_id, item_id, body)
    ctx.db.commit()
    return inspections.detail(ctx, inspection_id)


@router.post(
    "/inspections/{inspection_id}/answers/{item_id}/disposition",
    response_model=InspectionDetail,
    tags=["inspections"],
)
def dispose_finding(
    inspection_id: uuid.UUID, item_id: uuid.UUID, body: DispositionIn, ctx: CtxDep
) -> InspectionDetail:
    inspections.dispose(ctx, inspection_id, item_id, body.note)
    ctx.db.commit()
    return inspections.detail(ctx, inspection_id)


@router.post(
    "/inspections/{inspection_id}/transitions",
    response_model=InspectionDetail,
    tags=["inspections"],
)
def transition_inspection(
    inspection_id: uuid.UUID, body: TransitionIn, ctx: CtxDep
) -> InspectionDetail:
    inspections.transition(ctx, inspection_id, body)
    ctx.db.commit()
    return inspections.detail(ctx, inspection_id)

"""Findings: saved, versioned proposed reviews scoped to the visitor's workspace."""

from __future__ import annotations

import uuid

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.deps import CtxDep
from app.schemas.findings import FindingCreate, FindingDetail, FindingOut, FindingPatch
from app.services import findings

router = APIRouter()


class RefreshIn(BaseModel):
    expected_revision: int = Field(ge=1)


@router.get("/findings", response_model=list[FindingOut], tags=["findings"])
def list_findings(ctx: CtxDep, include_superseded: bool = False) -> list[FindingOut]:
    """Latest versions (or every version), each flagged when its source has changed."""
    return findings.list_findings(ctx, include_superseded)


@router.post("/findings", status_code=201, response_model=FindingDetail, tags=["findings"])
def create_finding(body: FindingCreate, ctx: CtxDep) -> FindingDetail:
    """Save a finding. Numbers come from the server's own metrics for the chosen filters."""
    f = findings.create(ctx, body)
    ctx.db.commit()
    return findings.detail(ctx, f.id)


@router.get("/findings/{finding_id}", response_model=FindingDetail, tags=["findings"])
def get_finding(finding_id: uuid.UUID, ctx: CtxDep) -> FindingDetail:
    return findings.detail(ctx, finding_id)


@router.patch("/findings/{finding_id}", response_model=FindingDetail, tags=["findings"])
def patch_finding(finding_id: uuid.UUID, body: FindingPatch, ctx: CtxDep) -> FindingDetail:
    f = findings.patch(ctx, finding_id, body)
    ctx.db.commit()
    return findings.detail(ctx, f.id)


@router.post(
    "/findings/{finding_id}/refresh",
    status_code=201,
    response_model=FindingDetail,
    tags=["findings"],
)
def refresh_finding(finding_id: uuid.UUID, body: RefreshIn, ctx: CtxDep) -> FindingDetail:
    """Recompute against the current source as a new version; the old version is kept."""
    f = findings.refresh(ctx, finding_id, body.expected_revision)
    ctx.db.commit()
    return findings.detail(ctx, f.id)

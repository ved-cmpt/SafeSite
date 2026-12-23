"""Saved analysis findings (proposed reviews), versioned on refresh."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import ApiModel, Ref

Note = Annotated[str, Field(max_length=2000)]
REVIEWER_ROLES = ("HSE coordinator", "Site supervisor", "Project manager", "Safety committee")


class FindingCreate(BaseModel):
    source_type: Literal["research", "operational"]
    # Research source
    dataset: str | None = Field(default=None, max_length=80)
    periods: list[Annotated[str, Field(max_length=10)]] | None = Field(default=None, max_length=40)
    categories: list[Annotated[str, Field(max_length=60)]] | None = Field(
        default=None, max_length=40
    )
    # Operational (demo) source
    site_id: uuid.UUID | None = None
    from_: date | None = Field(default=None, alias="from")
    to: date | None = None
    # Reviewer's notes; generated from the data when left empty
    title: Annotated[str, Field(max_length=160)] = ""
    interpretation: Note = ""
    uncertainty: Note = ""
    proposed_follow_up: Note = ""
    reviewer_role: Annotated[str, Field(max_length=60)] = "HSE coordinator"
    verification_method: Note = ""

    model_config = {"populate_by_name": True}


class FindingPatch(BaseModel):
    expected_revision: int = Field(ge=1)
    title: Annotated[str, Field(min_length=5, max_length=160)] | None = None
    interpretation: Note | None = None
    uncertainty: Note | None = None
    proposed_follow_up: Note | None = None
    reviewer_role: Annotated[str, Field(min_length=3, max_length=60)] | None = None
    verification_method: Note | None = None


class FindingOut(ApiModel):
    id: uuid.UUID
    reference: str
    version: int
    revision: int
    status: Literal["proposed", "superseded"]
    is_latest: bool
    source_type: Literal["research", "operational"]
    source_key: str
    source_label: str
    source_version: str
    current_source_version: str | None
    source_changed: bool
    title: str
    filters: dict[str, Any]
    measure: str
    numerator: int | None
    denominator: int | None
    share: float | None
    period_label: str
    interpretation: str
    uncertainty: str
    proposed_follow_up: str
    reviewer_role: str
    verification_method: str
    kind: Literal["proposed_review"] = "proposed_review"
    created_by: Ref
    created_at: datetime
    updated_at: datetime


class FindingDetail(FindingOut):
    snapshot: dict[str, Any]
    versions: list[FindingOut]

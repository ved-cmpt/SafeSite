"""Schemas for hazards, incidents, risk assessments and corrective actions."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

from app.schemas.common import ApiModel, LongText, Reason, Ref, ShortText

HazardCategory = Literal[
    "fall", "struck_by", "electrical", "equipment", "ergonomics", "environmental", "other"
]
IncidentKind = Literal["near_miss", "injury_illness", "property_damage", "environmental", "other"]
ControlType = Literal[
    "elimination", "substitution", "engineering", "administrative", "ppe", "other"
]
Priority = Literal["low", "medium", "high", "urgent"]
Band = Literal["low", "moderate", "high", "critical"]


class RiskSummary(ApiModel):
    id: uuid.UUID
    kind: str
    likelihood: int
    severity: int
    score: int
    band: Band
    review_status: str


class AssessmentIn(BaseModel):
    kind: Literal["initial", "residual"] = "initial"
    likelihood: int = Field(ge=1, le=5)
    severity: int = Field(ge=1, le=5)
    rationale: Reason = Field(min_length=10)
    control_type: ControlType
    control_description: LongText = ""


class AssessmentOut(ApiModel):
    id: uuid.UUID
    kind: str
    likelihood: int
    likelihood_label: str
    severity: int
    severity_label: str
    score: int
    band: Band
    matrix_version: str
    rationale: str
    control_type: str
    control_description: str
    assessor: Ref
    review_status: str
    reviewed_by: Ref | None
    reviewed_at: datetime | None
    created_at: datetime


# ---------- hazards ----------


class HazardCreate(BaseModel):
    site_id: uuid.UUID
    title: ShortText = Field(min_length=1)
    category: HazardCategory
    location: ShortText = ""
    description: LongText = ""
    observed_at: AwareDatetime
    immediate_controls: LongText = ""
    suggested_follow_up: LongText = ""
    submit: bool = True
    inspection_answer_id: uuid.UUID | None = None


class HazardPatch(BaseModel):
    expected_version: int = Field(ge=1)
    site_id: uuid.UUID | None = None
    title: ShortText | None = None
    category: HazardCategory | None = None
    location: ShortText | None = None
    description: LongText | None = None
    observed_at: AwareDatetime | None = None
    immediate_controls: LongText | None = None
    suggested_follow_up: LongText | None = None


class HazardOut(ApiModel):
    id: uuid.UUID
    reference: str
    site: Ref
    reporter: Ref
    title: str
    category: HazardCategory
    location: str
    description: str
    observed_at: datetime
    immediate_controls: str
    suggested_follow_up: str
    status: str
    status_reason: str
    reviewed_by: Ref | None
    closure_reason: str
    closed_at: datetime | None
    submitted_at: datetime | None
    risk: RiskSummary | None
    open_actions: int
    version: int
    created_at: datetime
    updated_at: datetime
    allowed_transitions: list[str]
    can_edit: bool
    can_assess: bool
    can_add_action: bool


# ---------- incidents ----------


class IncidentCreate(BaseModel):
    site_id: uuid.UUID
    kind: IncidentKind
    title: ShortText = Field(min_length=1)
    location: ShortText = ""
    occurred_at: AwareDatetime
    summary: LongText = ""
    immediate_response: LongText = ""
    potential_consequence: LongText = ""
    contributing_factors: LongText = ""
    submit: bool = True


class IncidentPatch(BaseModel):
    expected_version: int = Field(ge=1)
    site_id: uuid.UUID | None = None
    kind: IncidentKind | None = None
    title: ShortText | None = None
    location: ShortText | None = None
    occurred_at: AwareDatetime | None = None
    summary: LongText | None = None
    immediate_response: LongText | None = None
    potential_consequence: LongText | None = None
    contributing_factors: LongText | None = None
    investigation_summary: LongText | None = None


class IncidentOut(ApiModel):
    id: uuid.UUID
    reference: str
    site: Ref
    reporter: Ref
    kind: IncidentKind
    title: str
    location: str
    occurred_at: datetime
    reported_at: datetime
    summary: str
    immediate_response: str
    potential_consequence: str
    contributing_factors: str
    investigation_summary: str
    no_action_rationale: str
    status: str
    status_reason: str
    closed_at: datetime | None
    submitted_at: datetime | None
    risk: RiskSummary | None
    open_actions: int
    version: int
    created_at: datetime
    updated_at: datetime
    allowed_transitions: list[str]
    can_edit: bool
    can_assess: bool
    can_add_action: bool
    can_edit_investigation: bool


# ---------- actions ----------


class ActionCreate(BaseModel):
    hazard_id: uuid.UUID | None = None
    incident_id: uuid.UUID | None = None
    inspection_answer_id: uuid.UUID | None = None
    title: ShortText = Field(min_length=5)
    description: LongText = ""
    control_type: ControlType
    priority: Priority = "medium"
    required: bool = True
    owner_id: uuid.UUID
    due_date: date


class ActionPatch(BaseModel):
    expected_version: int = Field(ge=1)
    title: ShortText | None = Field(default=None, min_length=5)
    description: LongText | None = None
    control_type: ControlType | None = None
    priority: Priority | None = None
    owner_id: uuid.UUID | None = None
    due_date: date | None = None


class ActionTransitionIn(BaseModel):
    action: Literal["start", "submit", "verify", "reject", "cancel", "reopen"]
    expected_version: int = Field(ge=1)
    reason: Reason = ""
    completion_note: LongText = ""
    evidence_reference: ShortText = ""
    replacement_action_id: uuid.UUID | None = None


class SourceRef(ApiModel):
    type: Literal["hazard", "incident", "inspection"]
    id: uuid.UUID
    reference: str
    title: str
    status: str
    finding_id: uuid.UUID | None = None


class ActionOut(ApiModel):
    id: uuid.UUID
    reference: str
    site: Ref
    source: SourceRef
    title: str
    description: str
    control_type: str
    priority: Priority
    required: bool
    owner: Ref
    due_date: date
    status: str
    is_overdue: bool
    days_overdue: int
    completion_note: str
    evidence_reference: str
    completed_by: Ref | None
    submitted_at: datetime | None
    verifier: Ref | None
    verified_at: datetime | None
    rejection_reason: str
    cancel_reason: str
    cancel_disposition: str | None
    replacement_action_id: uuid.UUID | None
    created_by: Ref
    version: int
    created_at: datetime
    updated_at: datetime
    allowed_transitions: list[str]
    can_edit: bool
    verification_block_reason: str | None

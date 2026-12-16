"""Inspection template and inspection schemas."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.common import ApiModel, LongText, Ref, ShortText


class TemplateItemIn(BaseModel):
    question: Annotated[ShortText, Field(min_length=5, max_length=240)]
    category: Annotated[ShortText, Field(min_length=2, max_length=60)]
    required: bool = True


class TemplateCreate(BaseModel):
    title: ShortText = Field(min_length=3)
    description: LongText = ""
    items: list[TemplateItemIn] = Field(min_length=1, max_length=60)


class TemplateVersionCreate(BaseModel):
    change_note: LongText = Field(min_length=5)
    items: list[TemplateItemIn] = Field(min_length=1, max_length=60)


class TemplateItemOut(ApiModel):
    id: uuid.UUID
    position: int
    question: str
    category: str
    required: bool


class TemplateVersionOut(ApiModel):
    id: uuid.UUID
    version: int
    title: str
    change_note: str
    created_at: datetime
    items: list[TemplateItemOut]
    inspections_using: int


class TemplateOut(ApiModel):
    id: uuid.UUID
    title: str
    description: str
    published_version: int
    published_version_id: uuid.UUID
    item_count: int
    versions: list[TemplateVersionOut]


class InspectionCreate(BaseModel):
    site_id: uuid.UUID
    template_id: uuid.UUID
    inspector_id: uuid.UUID
    area: ShortText = Field(min_length=2)
    scheduled_for: date


class AnswerIn(BaseModel):
    result: Literal["pass", "fail", "na"]
    notes: LongText = ""


class DispositionIn(BaseModel):
    note: LongText = Field(min_length=10)


class LinkedActionOut(ApiModel):
    id: uuid.UUID
    reference: str
    title: str
    status: str


class AnswerOut(ApiModel):
    id: uuid.UUID | None
    item: TemplateItemOut
    result: Literal["pass", "fail", "na"] | None
    notes: str
    answered_by: Ref | None
    answered_at: datetime | None
    linked_hazard: Ref | None
    disposition_note: str
    disposition_by: Ref | None
    actions: list[LinkedActionOut]
    disposed: bool


class InspectionSummary(ApiModel):
    total_items: int
    answered: int
    required_unanswered: int
    passed: int
    failed: int
    not_applicable: int
    pass_percentage: float | None
    open_findings: int


class InspectionOut(ApiModel):
    id: uuid.UUID
    reference: str
    site: Ref
    template: Ref
    template_version: int
    inspector: Ref
    area: str
    scheduled_for: date
    started_at: datetime | None
    submitted_at: datetime | None
    reviewed_by: Ref | None
    reviewed_at: datetime | None
    closed_at: datetime | None
    status: str
    version: int
    summary: InspectionSummary
    created_at: datetime
    allowed_transitions: list[str]
    can_answer: bool
    can_dispose: bool
    can_add_action: bool


class InspectionDetail(InspectionOut):
    answers: list[AnswerOut]

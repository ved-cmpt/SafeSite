"""Inspection finding trail: one timeline from failed item to verified action."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from app.schemas.common import ApiModel, Ref


class TrailEvent(ApiModel):
    at: datetime
    kind: str
    label: str
    actor: Ref | None
    status: str | None = None
    reason: str | None = None
    completion_note: str | None = None
    evidence_reference: str | None = None


class TrailAction(ApiModel):
    id: uuid.UUID
    reference: str
    title: str
    status: str
    owner: Ref
    due_date: date
    is_overdue: bool
    evidence_reference: str | None
    completed_by: Ref | None
    verifier: Ref | None
    verified_at: datetime | None
    returned_count: int
    can_open: bool
    events: list[TrailEvent]


class TrailItem(ApiModel):
    answer_id: uuid.UUID
    position: int
    question: str
    category: str
    observation: str
    answered_by: Ref
    answered_at: datetime
    disposition_note: str | None
    disposition_by: Ref | None
    linked_hazard_id: uuid.UUID | None
    actions: list[TrailAction]
    state: Literal["open", "disposed", "verified"]


class TrailOut(ApiModel):
    inspection_id: uuid.UUID
    reference: str
    status: str
    site: Ref
    area: str
    template: str
    template_version: int
    inspector: Ref
    items: list[TrailItem]
    inspection_events: list[TrailEvent]
    generated_at: datetime

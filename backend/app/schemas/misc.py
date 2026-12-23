"""Session, sites, users, notifications and audit schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import ApiModel, ShortText


class SiteOut(ApiModel):
    id: uuid.UUID
    code: str
    name: str
    location: str
    status: Literal["active", "archived"]
    version: int
    open_hazards: int
    open_actions: int
    member_count: int


class SiteCreate(BaseModel):
    code: str = Field(min_length=2, max_length=8, pattern=r"^[A-Z0-9]+$")
    name: ShortText = Field(min_length=3)
    location: ShortText = ""


class SitePatch(BaseModel):
    expected_version: int = Field(ge=1)
    name: ShortText | None = Field(default=None, min_length=3)
    location: ShortText | None = None
    status: Literal["active", "archived"] | None = None


class UserOut(ApiModel):
    id: uuid.UUID
    display_name: str
    job_title: str
    role: str
    role_label: str
    active: bool
    site_ids: list[uuid.UUID]


class UserPatch(BaseModel):
    active: bool | None = None
    site_ids: list[uuid.UUID] | None = Field(default=None, max_length=20)


class PersonaOut(ApiModel):
    id: uuid.UUID
    display_name: str
    job_title: str
    role: str
    role_label: str


class WorkspaceOut(ApiModel):
    id: uuid.UUID
    name: str
    timezone: str
    is_demo: bool
    expires_at: datetime | None
    idle_timeout_seconds: int
    records_created: int
    record_quota: int


class SiteRefOut(ApiModel):
    id: uuid.UUID
    code: str
    name: str
    status: str


class WalkthroughOut(ApiModel):
    """The guided inspection walkthrough in this workspace (ids only; access is checked later)."""

    start_inspection_id: uuid.UUID | None
    start_action_id: uuid.UUID | None
    example_inspection_id: uuid.UUID | None


class MeOut(ApiModel):
    user: PersonaOut
    workspace: WorkspaceOut
    sites: list[SiteRefOut]
    personas: list[PersonaOut]
    unread_notifications: int
    permissions: dict[str, bool]
    walkthrough: WalkthroughOut | None = None


class PersonaIn(BaseModel):
    user_id: uuid.UUID


class ResetIn(BaseModel):
    confirm: Literal[True]


class NotificationOut(ApiModel):
    id: uuid.UUID
    type: str
    priority: str
    resource_type: str
    resource_id: uuid.UUID
    title: str
    delivery_status: str
    read_at: datetime | None
    created_at: datetime


class AuditOut(ApiModel):
    id: uuid.UUID
    actor: str
    action: str
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    reason: str
    request_id: str
    created_at: datetime


class SearchHit(ApiModel):
    type: Literal["hazard", "incident", "action", "inspection"]
    id: uuid.UUID
    reference: str
    title: str
    status: str
    site: str

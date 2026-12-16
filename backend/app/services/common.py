"""Request context and shared helpers: scope, audit, notifications, references, quotas."""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError, forbidden, version_conflict
from app.core.timeutil import local_today
from app.models import AuditEvent, DemoSession, Notification, SiteMembership, User, Workspace

WORKER = "worker"
SUPERVISOR = "supervisor"
HSE = "hse_coordinator"
ADMIN = "admin"
REVIEWERS = (SUPERVISOR, HSE)

ROLE_LABELS = {
    WORKER: "Worker",
    SUPERVISOR: "Supervisor",
    HSE: "HSE coordinator",
    ADMIN: "Demo administrator",
}


@dataclass
class Ctx:
    db: Session
    workspace: Workspace
    user: User
    session: DemoSession | None
    site_ids: frozenset[uuid.UUID]
    request_id: str
    now: datetime

    @property
    def role(self) -> str:
        return self.user.role

    @property
    def ws_id(self) -> uuid.UUID:
        return self.workspace.id

    @property
    def tz(self) -> str:
        return self.workspace.timezone

    @property
    def today(self) -> date:
        return local_today(self.tz, self.now)

    def has_role(self, *roles: str) -> bool:
        return self.user.role in roles

    def require_role(self, *roles: str, message: str | None = None) -> None:
        if self.user.role not in roles:
            raise forbidden(message or "Your role does not allow this action")

    def can_see_site(self, site_id: uuid.UUID) -> bool:
        return site_id in self.site_ids


def permitted_site_ids(db: Session, workspace_id: uuid.UUID, user: User) -> frozenset[uuid.UUID]:
    from app.models import Site

    if user.role == ADMIN:
        rows = db.scalars(select(Site.id).where(Site.workspace_id == workspace_id))
    else:
        rows = db.scalars(
            select(SiteMembership.site_id).where(
                SiteMembership.workspace_id == workspace_id, SiteMembership.user_id == user.id
            )
        )
    return frozenset(rows)


def check_version(row: Any, expected: int | None) -> None:
    if expected is None:
        raise ApiError(
            422,
            "validation_error",
            "expected_version is required",
            {"expected_version": "Required for this change"},
        )
    if row.version != expected:
        raise version_conflict()


def bump(row: Any) -> None:
    row.version = row.version + 1


def next_reference(db: Session, workspace_id: uuid.UUID, kind: str) -> str:
    value = db.execute(
        text(
            """
            INSERT INTO reference_counters (workspace_id, kind, next_value)
            VALUES (:ws, :kind, 2)
            ON CONFLICT (workspace_id, kind)
            DO UPDATE SET next_value = reference_counters.next_value + 1
            RETURNING next_value - 1
            """
        ),
        {"ws": workspace_id, "kind": kind},
    ).scalar_one()
    return f"{kind}-{value:04d}"


def consume_quota(ctx: Ctx, count: int = 1) -> None:
    limit = get_settings().demo_max_records
    if ctx.workspace.is_demo and ctx.workspace.records_created + count > limit:
        raise ApiError(
            429,
            "quota_exceeded",
            f"This demo workspace reached its limit of {limit} new records. "
            "Reset the demo to start fresh.",
        )
    ctx.workspace.records_created += count


def _jsonable(values: Mapping[str, Any] | None) -> dict[str, object] | None:
    if values is None:
        return None
    out: dict[str, object] = {}
    for key, value in values.items():
        if isinstance(value, (uuid.UUID, date, datetime)):
            out[key] = str(value) if not isinstance(value, (date, datetime)) else value.isoformat()
        else:
            out[key] = value
    return out


def audit(
    ctx: Ctx,
    resource_type: str,
    resource_id: uuid.UUID,
    action: str,
    before: Mapping[str, Any] | None = None,
    after: Mapping[str, Any] | None = None,
    reason: str = "",
) -> None:
    """Record an audit event inside the caller's transaction (allowlisted values only)."""
    ctx.db.add(
        AuditEvent(
            workspace_id=ctx.ws_id,
            actor_id=ctx.user.id,
            resource_type=resource_type,
            resource_id=resource_id,
            action=action,
            before=_jsonable(before),
            after=_jsonable(after),
            reason=reason[:2000],
            request_id=ctx.request_id,
            created_at=ctx.now,
        )
    )


def snapshot(row: Any, fields: Iterable[str]) -> dict[str, Any]:
    return {f: getattr(row, f) for f in fields}


def notify(
    db: Session,
    workspace_id: uuid.UUID,
    recipients: Iterable[uuid.UUID],
    *,
    type_: str,
    resource_type: str,
    resource_id: uuid.UUID,
    title: str,
    priority: str = "normal",
    dedupe_key: str | None = None,
    exclude: uuid.UUID | None = None,
    created_at: datetime | None = None,
) -> int:
    """Insert in-app notifications. With a dedupe key, repeats are silently skipped."""
    created = 0
    for recipient in dict.fromkeys(recipients):
        if recipient == exclude:
            continue
        values: dict[str, Any] = {
            "id": uuid.uuid4(),
            "workspace_id": workspace_id,
            "recipient_id": recipient,
            "type": type_,
            "priority": priority,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "title": title[:200],
            "dedupe_key": dedupe_key,
            "delivery_status": "delivered",
        }
        if created_at is not None:
            values["created_at"] = created_at
        stmt = pg_insert(Notification).values(**values)
        if dedupe_key is not None:
            stmt = stmt.on_conflict_do_nothing(
                index_elements=["recipient_id", "dedupe_key"],
                index_where=text("dedupe_key IS NOT NULL"),
            )
        result = db.execute(stmt)
        created += int(getattr(result, "rowcount", 0) or 0)
    return created


def users_at_site(
    db: Session, workspace_id: uuid.UUID, site_id: uuid.UUID, roles: Iterable[str]
) -> list[uuid.UUID]:
    rows = db.scalars(
        select(User.id)
        .join(SiteMembership, SiteMembership.user_id == User.id)
        .where(
            User.workspace_id == workspace_id,
            User.active.is_(True),
            User.role.in_(list(roles)),
            SiteMembership.site_id == site_id,
        )
        .order_by(User.display_name)
    )
    return list(rows)


def require_member(ctx: Ctx, user_id: uuid.UUID, site_id: uuid.UUID, field: str) -> User:
    user = ctx.db.scalar(
        select(User).where(
            User.id == user_id, User.workspace_id == ctx.ws_id, User.active.is_(True)
        )
    )
    if user is None:
        raise ApiError(422, "validation_error", "Unknown user", {field: "Choose an active user"})
    if user.role != ADMIN:
        member = ctx.db.scalar(
            select(SiteMembership.id).where(
                SiteMembership.user_id == user_id, SiteMembership.site_id == site_id
            )
        )
        if member is None:
            raise ApiError(
                422,
                "validation_error",
                "That person is not assigned to this site",
                {field: "Choose someone assigned to this site"},
            )
    return user


def require_text(value: str | None, field: str, label: str, min_len: int) -> str:
    cleaned = (value or "").strip()
    if len(cleaned) < min_len:
        raise ApiError(
            422,
            "validation_error",
            f"{label} must be at least {min_len} characters",
            {field: f"Enter at least {min_len} characters"},
        )
    return cleaned

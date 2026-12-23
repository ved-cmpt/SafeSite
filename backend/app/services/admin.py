"""Sites, users, notifications, audit history, search and evidence."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, func, select, update

from app.core.errors import ApiError, conflict, forbidden, invalid, not_found
from app.models import (
    AuditEvent,
    CorrectiveAction,
    Evidence,
    Hazard,
    InspectionTemplate,
    Notification,
    Site,
    SiteMembership,
    User,
)
from app.schemas.common import Page
from app.schemas.misc import (
    AuditOut,
    NotificationOut,
    SearchHit,
    SiteCreate,
    SiteOut,
    SitePatch,
    UserOut,
    UserPatch,
)
from app.services import actions, hazards, incidents, inspections
from app.services.common import (
    ADMIN,
    ROLE_LABELS,
    WORKER,
    Ctx,
    audit,
    bump,
    check_version,
    consume_quota,
    snapshot,
)
from app.services.lookup import Names
from app.services.paging import apply_text_search

# ------------------------------------------------------------------ sites


def _site_out(ctx: Ctx, rows: list[Site]) -> list[SiteOut]:
    ids = [s.id for s in rows]
    open_h = dict(
        ctx.db.execute(
            select(Hazard.site_id, func.count())
            .where(Hazard.site_id.in_(ids), Hazard.status.in_(hazards.OPEN_STATES))
            .group_by(Hazard.site_id)
        ).all()
    )
    open_a = dict(
        ctx.db.execute(
            select(CorrectiveAction.site_id, func.count())
            .where(
                CorrectiveAction.site_id.in_(ids), CorrectiveAction.status.in_(actions.NONTERMINAL)
            )
            .group_by(CorrectiveAction.site_id)
        ).all()
    )
    members = dict(
        ctx.db.execute(
            select(SiteMembership.site_id, func.count())
            .where(SiteMembership.site_id.in_(ids))
            .group_by(SiteMembership.site_id)
        ).all()
    )
    return [
        SiteOut(
            id=s.id,
            code=s.code,
            name=s.name,
            location=s.location,
            status=s.status,
            version=s.version,
            open_hazards=int(open_h.get(s.id, 0)),
            open_actions=int(open_a.get(s.id, 0)),
            member_count=int(members.get(s.id, 0)),
        )
        for s in rows
    ]


def list_sites(ctx: Ctx) -> list[SiteOut]:
    rows = list(
        ctx.db.scalars(
            select(Site)
            .where(Site.workspace_id == ctx.ws_id, Site.id.in_(list(ctx.site_ids)))
            .order_by(Site.status, Site.name)
        )
    )
    return _site_out(ctx, rows)


def get_site(ctx: Ctx, site_id: uuid.UUID, lock: bool = False) -> Site:
    q = select(Site).where(Site.id == site_id, Site.workspace_id == ctx.ws_id)
    if lock:
        q = q.with_for_update()
    site = ctx.db.scalar(q)
    if site is None or site.id not in ctx.site_ids:
        raise not_found("Site")
    return site


def site_out(ctx: Ctx, site: Site) -> SiteOut:
    return _site_out(ctx, [site])[0]


def create_site(ctx: Ctx, data: SiteCreate) -> Site:
    ctx.require_role(ADMIN, message="Only the demo administrator manages sites")
    exists = ctx.db.scalar(
        select(Site.id).where(Site.workspace_id == ctx.ws_id, Site.code == data.code)
    )
    if exists:
        raise ApiError(
            409, "duplicate_code", "A site with this code already exists", {"code": "Already used"}
        )
    consume_quota(ctx)
    site = Site(
        workspace_id=ctx.ws_id,
        code=data.code,
        name=data.name,
        location=data.location,
        status="active",
        created_at=ctx.now,
        updated_at=ctx.now,
    )
    ctx.db.add(site)
    ctx.db.flush()
    audit(ctx, "site", site.id, "created", after=snapshot(site, ("code", "name", "location")))
    return site


def patch_site(ctx: Ctx, site_id: uuid.UUID, data: SitePatch) -> Site:
    ctx.require_role(ADMIN, message="Only the demo administrator manages sites")
    site = get_site(ctx, site_id, lock=True)
    check_version(site, data.expected_version)
    changes = {
        k: v
        for k, v in data.model_dump(exclude_unset=True, exclude={"expected_version"}).items()
        if v is not None and getattr(site, k) != v
    }
    if not changes:
        return site
    before = snapshot(site, changes)
    for k, v in changes.items():
        setattr(site, k, v)
    bump(site)
    site.updated_at = ctx.now
    action = {"archived": "archived", "active": "reactivated"}.get(
        str(changes.get("status")), "updated"
    )
    audit(ctx, "site", site.id, action, before=before, after=changes)
    return site


# ------------------------------------------------------------------ users


def list_users(ctx: Ctx, site_id: uuid.UUID | None = None) -> list[UserOut]:
    users = list(
        ctx.db.scalars(
            select(User).where(User.workspace_id == ctx.ws_id).order_by(User.display_name)
        )
    )
    memberships: dict[uuid.UUID, list[uuid.UUID]] = {}
    for m in ctx.db.scalars(select(SiteMembership).where(SiteMembership.workspace_id == ctx.ws_id)):
        memberships.setdefault(m.user_id, []).append(m.site_id)
    all_sites = list(ctx.db.scalars(select(Site.id).where(Site.workspace_id == ctx.ws_id)))
    out = []
    for u in users:
        sites = all_sites if u.role == ADMIN else memberships.get(u.id, [])
        if site_id and site_id not in sites:
            continue
        out.append(
            UserOut(
                id=u.id,
                display_name=u.display_name,
                job_title=u.job_title,
                role=u.role,
                role_label=ROLE_LABELS[u.role],
                active=u.active,
                site_ids=sites,
            )
        )
    return out


def patch_user(ctx: Ctx, user_id: uuid.UUID, data: UserPatch) -> None:
    ctx.require_role(ADMIN, message="Only the demo administrator manages users")
    user = ctx.db.scalar(
        select(User).where(User.id == user_id, User.workspace_id == ctx.ws_id).with_for_update()
    )
    if user is None:
        raise not_found("User")
    if data.active is False and user.id == ctx.user.id:
        raise conflict("self_deactivation", "You cannot deactivate yourself")
    if data.active is not None and data.active != user.active:
        audit(
            ctx,
            "user",
            user.id,
            "activated" if data.active else "deactivated",
            before={"active": user.active},
            after={"active": data.active},
        )
        user.active = data.active
    if data.site_ids is not None:
        if user.role == ADMIN:
            raise invalid("site_ids", "The administrator already has access to every site")
        valid = set(
            ctx.db.scalars(
                select(Site.id).where(Site.workspace_id == ctx.ws_id, Site.id.in_(data.site_ids))
            )
        )
        if len(valid) != len(set(data.site_ids)):
            raise invalid("site_ids", "Unknown site")
        current = set(
            ctx.db.scalars(select(SiteMembership.site_id).where(SiteMembership.user_id == user.id))
        )
        target = set(data.site_ids)
        if current != target:
            ctx.db.execute(
                delete(SiteMembership).where(
                    SiteMembership.user_id == user.id, SiteMembership.site_id.in_(current - target)
                )
            )
            for sid in target - current:
                ctx.db.add(
                    SiteMembership(
                        workspace_id=ctx.ws_id, user_id=user.id, site_id=sid, created_at=ctx.now
                    )
                )
            audit(
                ctx,
                "user",
                user.id,
                "sites_changed",
                before={"site_ids": sorted(map(str, current))},
                after={"site_ids": sorted(map(str, target))},
            )
    user.updated_at = ctx.now


# ------------------------------------------------------------------ notifications


def list_notifications(ctx: Ctx, unread: bool, page: int, page_size: int) -> Page[NotificationOut]:
    q = select(Notification).where(
        Notification.recipient_id == ctx.user.id, Notification.workspace_id == ctx.ws_id
    )
    if unread:
        q = q.where(Notification.read_at.is_(None))
    total = ctx.db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = ctx.db.scalars(
        q.order_by(Notification.created_at.desc(), Notification.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    return Page(
        items=[NotificationOut.model_validate(n) for n in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


def mark_read(ctx: Ctx, notification_id: uuid.UUID) -> NotificationOut:
    n = ctx.db.scalar(
        select(Notification).where(
            Notification.id == notification_id, Notification.recipient_id == ctx.user.id
        )
    )
    if n is None:
        raise not_found("Notification")
    if n.read_at is None:
        n.read_at = ctx.now
    return NotificationOut.model_validate(n)


def mark_all_read(ctx: Ctx) -> int:
    result = ctx.db.execute(
        update(Notification)
        .where(Notification.recipient_id == ctx.user.id, Notification.read_at.is_(None))
        .values(read_at=ctx.now)
    )
    return int(getattr(result, "rowcount", 0) or 0)


# ------------------------------------------------------------------ audit


def ensure_visible(ctx: Ctx, resource_type: str, resource_id: uuid.UUID) -> None:
    if resource_type == "hazard":
        hazards.get_visible(ctx, resource_id)
    elif resource_type == "incident":
        incidents.get_visible(ctx, resource_id)
    elif resource_type == "action":
        actions.get_visible(ctx, resource_id)
    elif resource_type == "inspection":
        inspections.get_visible(ctx, resource_id)
    elif resource_type == "site":
        get_site(ctx, resource_id)
    elif resource_type == "template":
        if ctx.role == WORKER:
            raise not_found("Template")
        if (
            ctx.db.scalar(
                select(InspectionTemplate.id).where(
                    InspectionTemplate.id == resource_id,
                    InspectionTemplate.workspace_id == ctx.ws_id,
                )
            )
            is None
        ):
            raise not_found("Template")
    elif resource_type == "finding":
        from app.services import findings  # local import: findings imports the dashboard

        findings.detail(ctx, resource_id)
    elif resource_type == "user":
        if ctx.role != ADMIN:
            raise forbidden("Only the demo administrator can view user history")
    else:
        raise not_found("Resource type")


def audit_history(ctx: Ctx, resource_type: str, resource_id: uuid.UUID) -> list[AuditOut]:
    ensure_visible(ctx, resource_type, resource_id)
    names = Names(ctx)
    rows = ctx.db.scalars(
        select(AuditEvent)
        .where(
            AuditEvent.workspace_id == ctx.ws_id,
            AuditEvent.resource_type == resource_type,
            AuditEvent.resource_id == resource_id,
        )
        .order_by(AuditEvent.created_at, AuditEvent.id)
        .limit(500)
    )
    return [
        AuditOut(
            id=e.id,
            actor=names.user(e.actor_id).name if e.actor_id else "System",
            action=e.action,
            before=e.before,
            after=e.after,
            reason=e.reason,
            request_id=e.request_id,
            created_at=e.created_at,
        )
        for e in rows
    ]


# ------------------------------------------------------------------ search


def search(ctx: Ctx, q: str) -> list[SearchHit]:
    if len(q.strip()) < 2:
        return []
    names = Names(ctx)
    hits: list[SearchHit] = []
    from app.models import Incident, Inspection

    specs: list[tuple[str, Any, Any, tuple[Any, ...], str]] = [
        (
            "hazard",
            hazards.visible(ctx),
            Hazard,
            (Hazard.reference, Hazard.title, Hazard.location),
            "title",
        ),
        (
            "incident",
            incidents.visible(ctx),
            Incident,
            (Incident.reference, Incident.title, Incident.location),
            "title",
        ),
        (
            "action",
            actions.visible(ctx),
            CorrectiveAction,
            (CorrectiveAction.reference, CorrectiveAction.title),
            "title",
        ),
    ]
    if ctx.role != WORKER:
        specs.append(
            (
                "inspection",
                inspections.visible(ctx),
                Inspection,
                (Inspection.reference, Inspection.area),
                "area",
            )
        )
    for kind, base, model, cols, title_attr in specs:
        query = apply_text_search(base, q, *cols).order_by(model.reference.desc()).limit(6)
        for row in ctx.db.scalars(query):
            hits.append(
                SearchHit(
                    type=kind,
                    id=row.id,
                    reference=row.reference,
                    title=getattr(row, title_attr),
                    status=row.status,
                    site=names.site(row.site_id).name,
                )
            )
    return hits


# ------------------------------------------------------------------ evidence


def list_evidence(ctx: Ctx) -> list[dict[str, Any]]:
    """Evidence metadata whose parent record the current persona may see."""
    hz = dict(
        ctx.db.execute(hazards.visible(ctx).with_only_columns(Hazard.id, Hazard.reference)).all()
    )
    from app.models import Incident

    inc = dict(
        ctx.db.execute(
            incidents.visible(ctx).with_only_columns(Incident.id, Incident.reference)
        ).all()
    )
    act = dict(
        ctx.db.execute(
            actions.visible(ctx).with_only_columns(CorrectiveAction.id, CorrectiveAction.reference)
        ).all()
    )
    names = Names(ctx)
    out = []
    for e in ctx.db.scalars(
        select(Evidence)
        .where(Evidence.workspace_id == ctx.ws_id)
        .order_by(Evidence.created_at.desc())
    ):
        if e.hazard_id in hz:
            parent = ("hazard", e.hazard_id, hz[e.hazard_id])
        elif e.incident_id in inc:
            parent = ("incident", e.incident_id, inc[e.incident_id])
        elif e.action_id in act:
            parent = ("action", e.action_id, act[e.action_id])
        else:
            continue
        out.append(
            {
                "id": e.id,
                "caption": e.caption,
                "media_type": e.media_type,
                "size_bytes": e.size_bytes,
                "object_key": e.object_key.rsplit("/", 1)[-1],
                "uploaded_by": names.user(e.uploaded_by_id).name,
                "created_at": e.created_at,
                "parent_type": parent[0],
                "parent_id": parent[1],
                "parent_reference": parent[2],
            }
        )
    return out

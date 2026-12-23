"""Isolated per-visitor demo workspaces and opaque server-side sessions."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError, not_found
from app.core.ratelimit import hit
from app.core.security import hash_client, hash_token, new_token
from app.core.timeutil import utcnow
from app.models import (
    CorrectiveAction,
    DemoSession,
    Inspection,
    InspectionAnswer,
    Notification,
    Site,
    User,
    Workspace,
)
from app.schemas.misc import MeOut, PersonaOut, SiteRefOut, WalkthroughOut, WorkspaceOut
from app.seed import data as seed_data
from app.seed.builder import persona_for, seed_workspace
from app.services.common import (
    ADMIN,
    HSE,
    REVIEWERS,
    ROLE_LABELS,
    WORKER,
    Ctx,
    audit,
    permitted_site_ids,
)


@dataclass
class IssuedSession:
    token: str
    csrf: str
    session: DemoSession


def _new_workspace(db: Session, now: datetime) -> Workspace:
    settings = get_settings()
    ws = Workspace(
        id=uuid.uuid4(),
        name=seed_data.WORKSPACE_NAME,
        timezone="America/Edmonton",
        is_demo=True,
        records_created=0,
        last_active_at=now,
        expires_at=now + timedelta(seconds=settings.demo_session_max_age),
        created_at=now,
        updated_at=now,
    )
    db.add(ws)
    db.flush()
    seed_workspace(db, ws, now)
    return ws


def create_session(db: Session, client_ip: str) -> IssuedSession:
    settings = get_settings()
    hit(
        f"session:{hash_client(client_ip)}",
        settings.rate_limit_sessions_per_hour,
        3600,
        "Too many demo workspaces were started from this connection. Try again later.",
    )
    now = utcnow()
    ws = _new_workspace(db, now)
    persona = persona_for(db, ws.id, seed_data.DEFAULT_PERSONA)
    token, csrf = new_token(), new_token()
    session = DemoSession(
        id=uuid.uuid4(),
        workspace_id=ws.id,
        token_hash=hash_token(token),
        csrf_hash=hash_token(csrf, "csrf"),
        user_id=persona.id,
        created_at=now,
        last_seen_at=now,
        expires_at=ws.expires_at or now + timedelta(seconds=settings.demo_session_max_age),
    )
    db.add(session)
    db.commit()
    return IssuedSession(token=token, csrf=csrf, session=session)


def resolve_session(db: Session, token: str | None) -> DemoSession | None:
    if not token or len(token) > 128:
        return None
    session = db.scalar(select(DemoSession).where(DemoSession.token_hash == hash_token(token)))
    if session is None:
        return None
    settings = get_settings()
    now = utcnow()
    idle = timedelta(seconds=settings.demo_session_ttl)
    if session.expires_at <= now or session.last_seen_at + idle <= now:
        return None
    return session


def touch(db: Session, session: DemoSession, ws: Workspace, now: datetime) -> None:
    # Throttle writes: refreshing activity once a minute is plenty for a 2-hour idle timeout.
    if (now - session.last_seen_at).total_seconds() >= 60:
        session.last_seen_at = now
        ws.last_active_at = now


def build_ctx(db: Session, session: DemoSession, request_id: str) -> Ctx:
    ws = db.get(Workspace, session.workspace_id)
    user = db.get(User, session.user_id)
    if ws is None or user is None:
        raise ApiError(401, "session_expired", "Your demo session has ended")
    now = utcnow()
    touch(db, session, ws, now)
    return Ctx(
        db=db,
        workspace=ws,
        user=user,
        session=session,
        site_ids=permitted_site_ids(db, ws.id, user),
        request_id=request_id,
        now=now,
    )


def persona_out(u: User) -> PersonaOut:
    return PersonaOut(
        id=u.id,
        display_name=u.display_name,
        job_title=u.job_title,
        role=u.role,
        role_label=ROLE_LABELS[u.role],
    )


def me(ctx: Ctx) -> MeOut:
    settings = get_settings()
    sites = list(
        ctx.db.scalars(
            select(Site)
            .where(Site.workspace_id == ctx.ws_id, Site.id.in_(list(ctx.site_ids)))
            .order_by(Site.status, Site.name)
        )
    )
    personas = (
        list(
            ctx.db.scalars(
                select(User)
                .where(User.workspace_id == ctx.ws_id, User.active.is_(True))
                .order_by(User.role, User.display_name)
            )
        )
        if ctx.workspace.is_demo
        else []
    )
    order = {HSE: 0, "supervisor": 1, WORKER: 2, ADMIN: 3}
    personas.sort(key=lambda u: (order[u.role], u.display_name))
    unread = ctx.db.scalar(
        select(func.count()).where(
            Notification.recipient_id == ctx.user.id, Notification.read_at.is_(None)
        )
    )
    role = ctx.role
    return MeOut(
        user=persona_out(ctx.user),
        workspace=WorkspaceOut(
            id=ctx.ws_id,
            name=ctx.workspace.name,
            timezone=ctx.tz,
            is_demo=ctx.workspace.is_demo,
            expires_at=ctx.session.expires_at if ctx.session else None,
            idle_timeout_seconds=settings.demo_session_ttl,
            records_created=ctx.workspace.records_created,
            record_quota=settings.demo_max_records,
        ),
        sites=[SiteRefOut(id=s.id, code=s.code, name=s.name, status=s.status) for s in sites],
        personas=[persona_out(u) for u in personas],
        unread_notifications=int(unread or 0),
        permissions={
            "report": role != ADMIN,
            "triage": role in REVIEWERS,
            "assess": role in REVIEWERS,
            "assign_actions": role in REVIEWERS,
            "verify_actions": role == HSE,
            "close_records": role == HSE,
            "inspections": role in (*REVIEWERS, ADMIN),
            "schedule_inspections": role in REVIEWERS,
            "manage_templates": role in (HSE, ADMIN),
            "analytics": role in (*REVIEWERS, ADMIN),
            "manage_sites": role == ADMIN,
            "manage_users": role == ADMIN,
            "export": role in (*REVIEWERS, ADMIN),
            "save_findings": role in REVIEWERS,
        },
        walkthrough=_walkthrough(ctx),
    )


def _walkthrough(ctx: Ctx) -> WalkthroughOut:
    refs = {
        seed_data.WALKTHROUGH_START_REF: "start",
        seed_data.WALKTHROUGH_EXAMPLE_REF: "example",
    }
    found = {
        refs[ref]: ins_id
        for ref, ins_id in ctx.db.execute(
            select(Inspection.reference, Inspection.id).where(
                Inspection.workspace_id == ctx.ws_id, Inspection.reference.in_(list(refs))
            )
        ).all()
    }
    action_id = None
    if "start" in found:
        action_id = ctx.db.scalar(
            select(CorrectiveAction.id)
            .join(
                InspectionAnswer,
                (InspectionAnswer.id == CorrectiveAction.inspection_answer_id)
                & (InspectionAnswer.workspace_id == CorrectiveAction.workspace_id),
            )
            .where(
                CorrectiveAction.workspace_id == ctx.ws_id,
                InspectionAnswer.inspection_id == found["start"],
            )
            .order_by(CorrectiveAction.reference)
            .limit(1)
        )
    return WalkthroughOut(
        start_inspection_id=found.get("start"),
        start_action_id=action_id,
        example_inspection_id=found.get("example"),
    )


def switch_persona(ctx: Ctx, user_id: uuid.UUID) -> None:
    if not ctx.workspace.is_demo or ctx.session is None:
        raise ApiError(403, "forbidden", "Persona switching is only available in the demo")
    user = ctx.db.scalar(
        select(User).where(
            User.id == user_id, User.workspace_id == ctx.ws_id, User.active.is_(True)
        )
    )
    if user is None:
        raise not_found("Persona")
    before = ctx.user.id
    ctx.session.user_id = user.id
    ctx.user = user
    audit(
        ctx,
        "session",
        ctx.session.id,
        "persona_switched",
        before={"user_id": before},
        after={"user_id": user.id},
    )


def reset(ctx: Ctx) -> None:
    """Give this visitor a fresh seeded workspace and delete their old one."""
    if not ctx.workspace.is_demo or ctx.session is None:
        raise ApiError(403, "forbidden", "Only demo workspaces can be reset")
    settings = get_settings()
    hit(f"reset:{ctx.session.id}", 10, 3600, "Too many resets. Try again later.")
    now = utcnow()
    old = ctx.workspace
    ws = _new_workspace(ctx.db, now)
    ws.expires_at = old.expires_at or now + timedelta(seconds=settings.demo_session_max_age)
    persona = persona_for(ctx.db, ws.id, seed_data.DEFAULT_PERSONA)
    ctx.session.workspace_id = ws.id
    ctx.session.user_id = persona.id
    ctx.db.flush()
    ctx.db.execute(delete(Workspace).where(Workspace.id == old.id))


def logout(db: Session, session: DemoSession) -> None:
    ws_id = session.workspace_id
    db.delete(session)
    db.flush()
    remaining = db.scalar(select(func.count()).where(DemoSession.workspace_id == ws_id))
    if not remaining:
        db.execute(delete(Workspace).where(Workspace.id == ws_id, Workspace.is_demo.is_(True)))
    db.commit()

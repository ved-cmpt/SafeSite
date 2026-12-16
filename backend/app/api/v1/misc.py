"""Sites, users, notifications, audit, search, evidence, dashboard, reports and exports."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Query, Response

from app.api.deps import CtxDep, ListDep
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
from app.services import admin, dashboard, reports

router = APIRouter()
Csv = Annotated[str | None, Query(max_length=120)]


@router.get("/sites", response_model=list[SiteOut], tags=["sites"])
def list_sites(ctx: CtxDep) -> list[SiteOut]:
    return admin.list_sites(ctx)


@router.post("/sites", status_code=201, response_model=SiteOut, tags=["sites"])
def create_site(body: SiteCreate, ctx: CtxDep) -> SiteOut:
    site = admin.create_site(ctx, body)
    ctx.db.commit()
    ctx.site_ids = ctx.site_ids | {site.id}
    return admin.site_out(ctx, site)


@router.get("/sites/{site_id}", response_model=SiteOut, tags=["sites"])
def get_site(site_id: uuid.UUID, ctx: CtxDep) -> SiteOut:
    return admin.site_out(ctx, admin.get_site(ctx, site_id))


@router.patch("/sites/{site_id}", response_model=SiteOut, tags=["sites"])
def patch_site(site_id: uuid.UUID, body: SitePatch, ctx: CtxDep) -> SiteOut:
    site = admin.patch_site(ctx, site_id, body)
    ctx.db.commit()
    return admin.site_out(ctx, site)


@router.get("/users", response_model=list[UserOut], tags=["users"])
def list_users(ctx: CtxDep, site_id: uuid.UUID | None = None) -> list[UserOut]:
    return admin.list_users(ctx, site_id)


@router.patch("/users/{user_id}", response_model=list[UserOut], tags=["users"])
def patch_user(user_id: uuid.UUID, body: UserPatch, ctx: CtxDep) -> list[UserOut]:
    admin.patch_user(ctx, user_id, body)
    ctx.db.commit()
    return admin.list_users(ctx)


@router.get("/notifications", response_model=Page[NotificationOut], tags=["notifications"])
def list_notifications(
    ctx: CtxDep,
    unread: bool = False,
    page: Annotated[int, Query(ge=1, le=1000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[NotificationOut]:
    return admin.list_notifications(ctx, unread, page, page_size)


@router.post(
    "/notifications/{notification_id}/read", response_model=NotificationOut, tags=["notifications"]
)
def read_notification(notification_id: uuid.UUID, ctx: CtxDep) -> NotificationOut:
    out = admin.mark_read(ctx, notification_id)
    ctx.db.commit()
    return out


@router.post("/notifications/read-all", tags=["notifications"])
def read_all(ctx: CtxDep) -> dict[str, int]:
    count = admin.mark_all_read(ctx)
    ctx.db.commit()
    return {"updated": count}


@router.get("/audit/{resource_type}/{resource_id}", response_model=list[AuditOut], tags=["audit"])
def audit_history(resource_type: str, resource_id: uuid.UUID, ctx: CtxDep) -> list[AuditOut]:
    return admin.audit_history(ctx, resource_type, resource_id)


@router.get("/search", response_model=list[SearchHit], tags=["search"])
def search(ctx: CtxDep, q: Annotated[str, Query(max_length=80)] = "") -> list[SearchHit]:
    return admin.search(ctx, q)


@router.get("/evidence", tags=["documents"])
def list_evidence(ctx: CtxDep) -> list[dict[str, Any]]:
    """Fictional evidence metadata. No file contents are stored or served."""
    return admin.list_evidence(ctx)


@router.get("/dashboard", tags=["reports"])
def get_dashboard(
    ctx: CtxDep,
    site_id: uuid.UUID | None = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: date | None = None,
    category: Annotated[str | None, Query(max_length=20)] = None,
) -> dict[str, Any]:
    return dashboard.build(ctx, site_id, from_, to, category)


@router.get("/reports/{report_key}", tags=["reports"])
def get_report(
    report_key: str,
    ctx: CtxDep,
    p: ListDep,
    category: Csv = None,
    risk_band: Csv = None,
    kind: Csv = None,
    overdue: bool = False,
    priority: Csv = None,
    source_type: Annotated[str | None, Query(max_length=12)] = None,
    owner_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    extra = reports.parse_extra(category, risk_band, kind, overdue, priority, source_type, owner_id)
    return reports.report(ctx, report_key, p, extra)


@router.get(
    "/exports/{report_key}", tags=["reports"], responses={200: {"content": {"text/csv": {}}}}
)
def export_report(
    report_key: str,
    ctx: CtxDep,
    p: ListDep,
    category: Csv = None,
    risk_band: Csv = None,
    kind: Csv = None,
    overdue: bool = False,
    priority: Csv = None,
    source_type: Annotated[str | None, Query(max_length=12)] = None,
    owner_id: uuid.UUID | None = None,
) -> Response:
    """CSV with filter metadata, generation time and a synthetic-data label (max 5,000 rows)."""
    extra = reports.parse_extra(category, risk_band, kind, overdue, priority, source_type, owner_id)
    body, filename = reports.export_csv(ctx, report_key, p, extra)
    ctx.db.commit()
    return Response(
        content="﻿" + body,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )

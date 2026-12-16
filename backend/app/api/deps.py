"""Request dependencies: authentication, CSRF, write rate limits and list parameters."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.ratelimit import hit
from app.core.security import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE, tokens_match
from app.db.session import get_db
from app.services.common import Ctx
from app.services.demo import build_ctx, resolve_session
from app.services.paging import ListParams

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

DB = Annotated[Session, Depends(get_db)]


def get_ctx(request: Request, db: DB) -> Ctx:
    session = resolve_session(db, request.cookies.get(SESSION_COOKIE))
    if session is None:
        raise ApiError(401, "not_authenticated", "Start a demo workspace to continue")
    if request.method not in SAFE_METHODS:
        header = request.headers.get(CSRF_HEADER, "")
        cookie = request.cookies.get(CSRF_COOKIE, "")
        if not header or header != cookie or not tokens_match(header, session.csrf_hash, "csrf"):
            raise ApiError(403, "csrf_failed", "Your session check failed. Reload the page.")
        hit(
            f"writes:{session.id}",
            get_settings().rate_limit_writes_per_minute,
            60,
            "You are making changes too quickly. Wait a moment and try again.",
        )
    ctx = build_ctx(db, session, str(getattr(request.state, "request_id", "")))
    db.commit()  # persist the activity timestamp; workflow changes use their own transaction
    return ctx


CtxDep = Annotated[Ctx, Depends(get_ctx)]


def list_params(
    site_id: uuid.UUID | None = None,
    status: Annotated[str | None, Query(max_length=120)] = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: date | None = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    sort: Annotated[str | None, Query(max_length=40)] = None,
) -> ListParams:
    return ListParams(
        site_id=site_id,
        status=status,
        q=q,
        from_=from_,
        to=to,
        page=page,
        page_size=page_size,
        sort=sort,
    )


ListDep = Annotated[ListParams, Depends(list_params)]

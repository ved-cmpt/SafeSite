"""Demo session endpoints and health checks."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response
from sqlalchemy import text

from app.api.deps import DB, CtxDep
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import (
    CSRF_COOKIE,
    NEW_SESSION_HEADER,
    NEW_SESSION_HEADER_VALUE,
    SESSION_COOKIE,
)
from app.db.session import get_engine
from app.schemas.misc import MeOut, PersonaIn, ResetIn
from app.services import demo

router = APIRouter()


def client_ip(request: Request) -> str:
    """Visitor address for rate limiting.

    Clients can put anything in X-Forwarded-For, so only the entries appended by our own
    proxies are trusted: with N trusted hops the visitor is the Nth entry from the right.
    """
    hops = get_settings().trusted_proxy_hops
    socket_ip = request.client.host if request.client else "unknown"
    if hops == 0:
        return socket_ip
    header = request.headers.get("x-forwarded-for", "")
    entries = [e.strip() for e in header.split(",") if e.strip()]
    if len(entries) < hops:
        return socket_ip
    return entries[-hops][:64]


def _set_cookies(response: Response, token: str, csrf: str) -> None:
    settings = get_settings()
    common = {
        "max_age": settings.demo_session_max_age,
        "secure": settings.cookie_secure,
        "samesite": "lax",
        "path": "/",
    }
    response.set_cookie(SESSION_COOKIE, token, httponly=True, **common)  # type: ignore[arg-type]
    response.set_cookie(CSRF_COOKIE, csrf, httponly=False, **common)  # type: ignore[arg-type]


def _clear_cookies(response: Response) -> None:
    for name in (SESSION_COOKIE, CSRF_COOKIE):
        response.delete_cookie(name, path="/")


@router.post("/demo/sessions", status_code=201, response_model=MeOut, tags=["session"])
def start_demo(request: Request, response: Response, db: DB) -> MeOut:
    """Create an isolated, freshly seeded demo workspace for this visitor."""
    if request.headers.get(NEW_SESSION_HEADER) != NEW_SESSION_HEADER_VALUE:
        raise ApiError(403, "csrf_failed", "Start the demo from the SafeSite page")
    issued = demo.create_session(db, client_ip(request))
    _set_cookies(response, issued.token, issued.csrf)
    ctx = demo.build_ctx(db, issued.session, str(getattr(request.state, "request_id", "")))
    return demo.me(ctx)


@router.get("/me", response_model=MeOut, tags=["session"])
def get_me(ctx: CtxDep) -> MeOut:
    return demo.me(ctx)


@router.post("/demo/persona", response_model=MeOut, tags=["session"])
def switch_persona(body: PersonaIn, ctx: CtxDep) -> MeOut:
    """Demo-only: act as another fictional user of this workspace."""
    demo.switch_persona(ctx, body.user_id)
    ctx.db.commit()
    rebuilt = demo.build_ctx(ctx.db, ctx.session, ctx.request_id)  # type: ignore[arg-type]
    return demo.me(rebuilt)


@router.post("/demo/reset", response_model=MeOut, tags=["session"])
def reset_demo(body: ResetIn, ctx: CtxDep) -> MeOut:
    """Replace this visitor's workspace with a fresh seed. Other visitors are unaffected."""
    demo.reset(ctx)
    ctx.db.commit()
    rebuilt = demo.build_ctx(ctx.db, ctx.session, ctx.request_id)  # type: ignore[arg-type]
    return demo.me(rebuilt)


@router.post("/logout", status_code=204, tags=["session"])
def logout(ctx: CtxDep) -> Response:
    assert ctx.session is not None
    demo.logout(ctx.db, ctx.session)
    response = Response(status_code=204)
    _clear_cookies(response)
    return response


@router.get("/health/live", tags=["health"])
def live() -> dict[str, str]:
    """Process is up. Never touches the database, so sleeping hosts wake quickly."""
    return {"status": "ok"}


@router.get("/health/ready", tags=["health"])
def ready() -> Response:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
            conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    except Exception:
        return Response('{"status":"unavailable"}', status_code=503, media_type="application/json")
    return Response('{"status":"ready"}', media_type="application/json")

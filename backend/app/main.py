"""FastAPI application: /api/v1 plus the built single-page app from the same origin."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.api.v1 import analysis_exports, findings, hazards, misc, research, session, work
from app.core.config import get_settings
from app.core.errors import error_body, install_error_handlers
from app.core.logging import RequestContextMiddleware, configure_logging
from app.services.jobs import runner

CSP = (
    "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; "
    "base-uri 'self'; form-action 'self'; object-src 'none'"
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        settings = get_settings()
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > settings.max_request_bytes:
            return JSONResponse(
                status_code=413,
                content=error_body(request, "payload_too_large", "Request is too large", {}),
            )
        response = await call_next(request)
        h = response.headers
        h.setdefault("Content-Security-Policy", CSP)
        h["X-Content-Type-Options"] = "nosniff"
        h["Referrer-Policy"] = "same-origin"
        h["X-Frame-Options"] = "DENY"
        h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        h["Cross-Origin-Opener-Policy"] = "same-origin"
        if settings.is_production:
            h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        if request.url.path.startswith("/api/"):
            h.setdefault("Cache-Control", "no-store")
            if response.status_code < 500 and request.url.path != "/api/v1/health/live":
                runner.maybe_run()
        return response


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    app = FastAPI(
        title="SafeSite API",
        version="1.0.0",
        description=(
            "Construction HSE hazard, incident, inspection and corrective-action API. "
            "Demo workspaces contain synthetic data only. The risk matrix is illustrative."
        ),
        docs_url="/api/docs" if not settings.is_production else None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    install_error_handlers(app)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestContextMiddleware)

    api = APIRouter(prefix="/api/v1")
    # research before misc so its routes win over generic ones.
    for module in (session, hazards, work, research, findings, analysis_exports, misc):
        api.include_router(module.router)
    app.include_router(api)

    @app.api_route(
        "/api/{rest:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        include_in_schema=False,
    )
    def api_not_found(request: Request, rest: str) -> JSONResponse:
        return JSONResponse(
            status_code=404, content=error_body(request, "not_found", "Unknown API route", {})
        )

    _mount_spa(app, Path(settings.static_dir))
    return app


def _mount_spa(app: FastAPI, static: Path) -> None:
    index = static / "index.html"
    if not index.is_file():
        return
    assets = static / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")
    root = static.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> Response:
        candidate = (static / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate, headers={"Cache-Control": "public, max-age=3600"})
        # Client-side routes fall back to the app shell.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


app = create_app()

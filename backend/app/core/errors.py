"""Standard error payloads: {code, message, field_errors, request_id}."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("safesite.errors")


class ApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        field_errors: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.field_errors = field_errors or {}


def not_found(what: str = "Record") -> ApiError:
    return ApiError(404, "not_found", f"{what} not found")


def forbidden(message: str = "Your role does not allow this action") -> ApiError:
    return ApiError(403, "forbidden", message)


def conflict(code: str, message: str) -> ApiError:
    return ApiError(409, code, message)


def invalid(field: str, message: str) -> ApiError:
    return ApiError(422, "validation_error", message, {field: message})


def version_conflict() -> ApiError:
    return ApiError(
        409,
        "version_conflict",
        "This record was changed by someone else. Reload it and try again.",
    )


def _request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", ""))


def error_body(request: Request, code: str, message: str, fields: dict[str, str]) -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
        "field_errors": fields,
        "request_id": _request_id(request),
    }


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(request, exc.code, exc.message, exc.field_errors),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        fields: dict[str, str] = {}
        for err in exc.errors():
            loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path")]
            key = ".".join(loc) or "request"
            fields.setdefault(key, str(err.get("msg", "Invalid value")))
        return JSONResponse(
            status_code=422,
            content=error_body(request, "validation_error", "Some fields are invalid", fields),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed", 413: "payload_too_large"}.get(
            exc.status_code, "http_error"
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(request, code, str(exc.detail), {}),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_error", extra={"request_id": _request_id(request)})
        return JSONResponse(
            status_code=500,
            content=error_body(
                request, "internal_error", "Something went wrong. Please try again.", {}
            ),
        )

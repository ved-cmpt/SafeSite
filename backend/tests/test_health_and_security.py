from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings


def test_liveness_needs_no_database(app):
    r = TestClient(app).get("/api/v1/health/live")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_readiness_checks_database_without_leaking_details(app):
    r = TestClient(app).get("/api/v1/health/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ready"}
    assert "postgres" not in r.text.lower()


def test_security_headers_and_request_id(app):
    r = TestClient(app).get("/api/v1/health/live", headers={"X-Request-ID": "trace-12345678"})
    assert r.headers["X-Request-ID"] == "trace-12345678"
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Cache-Control"] == "no-store"


def test_invalid_request_id_is_replaced(app):
    r = TestClient(app).get("/api/v1/health/live", headers={"X-Request-ID": "bad id\n"})
    assert r.headers["X-Request-ID"] != "bad id\n"
    assert len(r.headers["X-Request-ID"]) == 32


def test_unknown_api_route_returns_standard_error(app):
    r = TestClient(app).get("/api/v1/nope")
    assert r.status_code == 404
    body = r.json()
    assert set(body) == {"code", "message", "field_errors", "request_id"}
    assert body["code"] == "not_found"


def test_oversized_payload_is_rejected(visitor):
    r = visitor.client.post(
        "/api/v1/hazards",
        content=b"x" * 70000,
        headers={"Content-Type": "application/json", **visitor._headers()},
    )
    assert r.status_code == 413
    assert r.json()["code"] == "payload_too_large"


def test_validation_errors_use_field_errors(visitor):
    r = visitor.post("/hazards", {"title": "x"})
    assert r.status_code == 422
    body = r.json()
    assert body["code"] == "validation_error"
    assert "site_id" in body["field_errors"]


@pytest.mark.parametrize(
    ("secret", "url", "base"),
    [
        (
            "change-me-local-development-secret-only",
            "postgresql://u:p@db.example.net/x",
            "https://demo.example.net",
        ),
        ("short", "postgresql://u:p@db.example.net/x", "https://demo.example.net"),
        (
            "k" * 40,
            "postgresql+psycopg://safesite:safesite@localhost:5432/safesite",
            "https://demo.example.net",
        ),
        ("k" * 40, "postgresql://u:p@db.example.net/x", "http://demo.example.net"),
    ],
)
def test_production_refuses_default_or_unsafe_settings(secret, url, base):
    with pytest.raises(ValidationError):
        Settings(
            app_env="production", session_secret=secret, database_url=url, public_base_url=base
        )


def test_production_accepts_real_settings_and_normalises_url():
    s = Settings(
        app_env="production",
        session_secret="Zq8" * 16,
        database_url="postgres://u:p@db.example.net/x?sslmode=require",
        public_base_url="https://demo.example.net",
    )
    assert s.database_url.startswith("postgresql+psycopg://")
    assert s.cookie_secure is True


def _req(headers: dict[str, str], host: str = "10.0.0.9"):
    from starlette.requests import Request

    raw = [(k.lower().encode(), v.encode()) for k, v in headers.items()]
    return Request({"type": "http", "headers": raw, "client": (host, 1234)})


def test_forwarded_for_is_ignored_without_trusted_proxies(settings_override):
    from app.api.v1.session import client_ip

    settings_override(trusted_proxy_hops=0)
    assert client_ip(_req({"X-Forwarded-For": "1.2.3.4"})) == "10.0.0.9"


def test_only_proxy_appended_forwarded_entries_are_trusted(settings_override):
    from app.api.v1.session import client_ip

    settings_override(trusted_proxy_hops=1)
    # A client forges the first entry; the trusted proxy appends the real address last.
    assert client_ip(_req({"X-Forwarded-For": "6.6.6.6, 203.0.113.7"})) == "203.0.113.7"
    assert client_ip(_req({})) == "10.0.0.9"


def test_invalid_configuration_never_echoes_secret_values(monkeypatch):
    from app.core.config import ConfigurationError, get_settings

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_SECRET", "short-secret-value")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:hunter2-password@db.example.net/x")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://demo.example.net")
    get_settings.cache_clear()
    try:
        with pytest.raises(ConfigurationError) as info:
            get_settings()
        message = str(info.value)
        assert "SESSION_SECRET" in message
        assert "hunter2" not in message
        assert "short-secret-value" not in message
    finally:
        get_settings.cache_clear()

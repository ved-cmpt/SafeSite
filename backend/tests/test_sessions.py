"""Demo sessions: cookies, CSRF, persona switching, expiry, reset and cleanup."""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from app.core.security import CSRF_COOKIE, SESSION_COOKIE
from app.core.timeutil import utcnow
from app.models import DemoSession, Hazard, Workspace
from app.services.jobs import cleanup_expired
from tests.conftest import Visitor


def test_session_cookie_is_http_only_and_token_is_stored_hashed(app, db):
    v = Visitor(app)
    r = v.client.post("/api/v1/demo/sessions", headers={"X-Requested-With": "SafeSite"})
    assert r.status_code == 201
    cookies = r.headers.get_list("set-cookie")
    session_cookie = next(c for c in cookies if c.startswith(SESSION_COOKIE))
    csrf_cookie = next(c for c in cookies if c.startswith(CSRF_COOKIE))
    assert "httponly" in session_cookie.lower()
    assert "samesite=lax" in session_cookie.lower()
    assert "httponly" not in csrf_cookie.lower()
    raw = v.client.cookies.get(SESSION_COOKIE)
    stored = db.scalars(select(DemoSession.token_hash)).all()
    assert raw not in stored
    assert all(len(h) == 64 for h in stored)


def test_session_creation_requires_custom_header(app):
    r = TestClient(app).post("/api/v1/demo/sessions")
    assert r.status_code == 403
    assert r.json()["code"] == "csrf_failed"


def test_me_requires_a_session(app):
    r = TestClient(app).get("/api/v1/me")
    assert r.status_code == 401
    assert r.json()["code"] == "not_authenticated"


def test_new_session_starts_as_hse_coordinator_with_personas(visitor):
    me = visitor.me
    assert me["user"]["role"] == "hse_coordinator"
    assert me["workspace"]["is_demo"] is True
    assert len(me["personas"]) == 8
    assert {p["role"] for p in me["personas"]} == {
        "worker",
        "supervisor",
        "hse_coordinator",
        "admin",
    }


def test_state_change_without_csrf_header_is_rejected(visitor):
    r = visitor.client.post("/api/v1/notifications/read-all")
    assert r.status_code == 403
    assert r.json()["code"] == "csrf_failed"


def test_state_change_with_forged_csrf_is_rejected(visitor):
    visitor.client.cookies.set(CSRF_COOKIE, "forged")
    r = visitor.client.post("/api/v1/notifications/read-all", headers={"x-csrf-token": "forged"})
    assert r.status_code == 403


def test_persona_switch_changes_server_side_role(visitor):
    visitor.act_as("wrk1")
    assert visitor.me["user"]["role"] == "worker"
    assert visitor.me["permissions"]["verify_actions"] is False
    r = visitor.get("/dashboard")
    assert r.status_code == 403


def test_role_in_request_body_is_ignored(visitor):
    visitor.act_as("wrk1")
    site = visitor.site_id("RSO")
    body = {
        "site_id": site,
        "title": "Wet floor near entrance",
        "category": "other",
        "description": "Rain water pooling inside the main entrance doors.",
        "observed_at": (utcnow() - timedelta(minutes=5)).isoformat(),
        "role": "hse_coordinator",
        "reporter_id": visitor.persona_id("hse1"),
    }
    created = visitor.ok("post", "/hazards", body, status=201)
    assert created["reporter"]["name"] == "Jamie Okafor"
    r = visitor.post(
        f"/hazards/{created['id']}/transitions",
        {"action": "start_review", "expected_version": created["version"], "role": "supervisor"},
    )
    assert r.status_code == 403


def test_persona_from_another_workspace_is_not_found(visitor, new_visitor):
    other = new_visitor()
    r = visitor.post("/demo/persona", {"user_id": other.persona_id("wrk1")})
    assert r.status_code == 404


def test_idle_session_expires(visitor, db):
    db.execute(
        update(DemoSession)
        .values(last_seen_at=utcnow() - timedelta(hours=3))
        .where(DemoSession.workspace_id == visitor.me["workspace"]["id"])
    )
    db.commit()
    assert visitor.get("/me").status_code == 401


def test_absolute_session_lifetime(visitor, db):
    db.execute(
        update(DemoSession)
        .values(expires_at=utcnow() - timedelta(seconds=1))
        .where(DemoSession.workspace_id == visitor.me["workspace"]["id"])
    )
    db.commit()
    assert visitor.get("/me").status_code == 401


def test_cleanup_purges_expired_workspaces_foreign_key_safely(visitor, new_visitor, db):
    keep = new_visitor()
    ws_id = visitor.me["workspace"]["id"]
    db.execute(
        update(DemoSession)
        .values(expires_at=utcnow() - timedelta(minutes=1))
        .where(DemoSession.workspace_id == ws_id)
    )
    db.execute(
        update(Workspace)
        .values(created_at=utcnow() - timedelta(hours=25))
        .where(Workspace.id == ws_id)
    )
    db.commit()
    cleanup_expired(db)
    db.commit()
    assert db.get(Workspace, ws_id) is None
    assert db.scalar(select(func.count()).where(Hazard.workspace_id == ws_id)) == 0
    assert keep.get("/hazards").status_code == 200


def test_reset_replaces_only_this_visitors_workspace(visitor, new_visitor, db):
    other = new_visitor()
    site = visitor.site_id("RSO")
    body = {
        "site_id": site,
        "title": "Visitor specific record",
        "category": "other",
        "description": "A record that should disappear after reset.",
        "observed_at": (utcnow() - timedelta(minutes=5)).isoformat(),
    }
    visitor.ok("post", "/hazards", body, status=201)
    other_body = {**body, "site_id": other.site_id("RSO"), "title": "Other visitor record"}
    other.ok("post", "/hazards", other_body, status=201)
    old_ws = visitor.me["workspace"]["id"]

    assert visitor.post("/demo/reset", {}).status_code == 422  # explicit confirmation needed
    me = visitor.ok("post", "/demo/reset", {"confirm": True})
    assert me["workspace"]["id"] != old_ws
    assert db.get(Workspace, old_ws) is None
    titles = [h["title"] for h in visitor.ok("get", "/hazards?page_size=100")["items"]]
    assert "Visitor specific record" not in titles
    assert len(titles) == 23  # seed hazards visible to the HSE persona (draft is private)
    other_titles = [h["title"] for h in other.ok("get", "/hazards?page_size=100")["items"]]
    assert "Other visitor record" in other_titles


def test_logout_deletes_session_and_workspace(visitor, db):
    ws_id = visitor.me["workspace"]["id"]
    r = visitor.post("/logout")
    assert r.status_code == 204
    assert visitor.get("/me").status_code == 401
    assert db.get(Workspace, ws_id) is None


def test_session_creation_is_rate_limited(app, settings_override):
    settings_override(rate_limit_sessions_per_hour=2)
    v = Visitor(app, ip="203.0.113.77")
    for _ in range(2):
        v.start()
    r = v.client.post(
        "/api/v1/demo/sessions",
        headers={"X-Requested-With": "SafeSite", "X-Forwarded-For": "203.0.113.77"},
    )
    assert r.status_code == 429
    assert r.json()["code"] == "rate_limited"


def test_writes_are_rate_limited(visitor, settings_override):
    settings_override(rate_limit_writes_per_minute=3)
    codes = [visitor.post("/notifications/read-all").status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200]
    assert codes[3] == 429


def test_record_quota_is_enforced(visitor, settings_override):
    settings_override(demo_max_records=1)
    site = visitor.site_id("RSO")
    body = {
        "site_id": site,
        "title": "Quota check record",
        "category": "other",
        "description": "Testing the per-workspace record quota limit.",
        "observed_at": (utcnow() - timedelta(minutes=5)).isoformat(),
    }
    visitor.ok("post", "/hazards", body, status=201)
    r = visitor.post("/hazards", body)
    assert r.status_code == 429
    assert r.json()["code"] == "quota_exceeded"

"""A small, hand-built workspace for permission and metric tests (separate from the demo seed)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE, hash_token, new_token
from app.core.timeutil import utcnow
from app.models import DemoSession, Site, SiteMembership, User, Workspace

FIXTURE_USERS = {
    # key: (role, site codes)
    "worker_a": ("worker", ["A"]),
    "worker_a2": ("worker", ["A"]),
    "worker_b": ("worker", ["B"]),
    "sup_a": ("supervisor", ["A"]),
    "sup_b": ("supervisor", ["B"]),
    "hse_a": ("hse_coordinator", ["A"]),
    "hse_ab": ("hse_coordinator", ["A", "B"]),
    "admin": ("admin", []),
}


@dataclass
class FixtureWorkspace:
    workspace: Workspace
    sites: dict[str, Site]
    users: dict[str, User]
    clients: dict[str, Any] = field(default_factory=dict)


def build_fixture_workspace(db: Session, timezone: str = "America/Edmonton") -> FixtureWorkspace:
    now = utcnow()
    ws = Workspace(
        name="Fixture workspace",
        timezone=timezone,
        is_demo=True,
        records_created=0,
        last_active_at=now,
        expires_at=now + timedelta(hours=24),
        created_at=now,
        updated_at=now,
    )
    db.add(ws)
    db.flush()
    sites = {
        code: Site(
            workspace_id=ws.id,
            code=f"S{code}",
            name=f"Fixture site {code}",
            location="Fictional",
            status="active",
        )
        for code in ("A", "B", "Z")
    }
    sites["Z"].status = "archived"
    db.add_all(sites.values())
    db.flush()
    users = {
        key: User(
            workspace_id=ws.id,
            seed_key=key,
            display_name=key.replace("_", " ").title(),
            job_title="Fixture",
            role=role,
        )
        for key, (role, _codes) in FIXTURE_USERS.items()
    }
    db.add_all(users.values())
    db.flush()
    for key, (_role, codes) in FIXTURE_USERS.items():
        for code in [*codes, "Z"] if codes else []:
            db.add(
                SiteMembership(workspace_id=ws.id, user_id=users[key].id, site_id=sites[code].id)
            )
    db.commit()
    return FixtureWorkspace(ws, sites, users)


class FixtureClient:
    """Authenticated as one fixture user via a directly created session row."""

    def __init__(self, app: Any, db: Session, fx: FixtureWorkspace, key: str) -> None:
        self.client = TestClient(app)
        token, csrf = new_token(), new_token()
        now = utcnow()
        db.add(
            DemoSession(
                id=uuid.uuid4(),
                workspace_id=fx.workspace.id,
                token_hash=hash_token(token),
                csrf_hash=hash_token(csrf, "csrf"),
                user_id=fx.users[key].id,
                created_at=now,
                last_seen_at=now,
                expires_at=now + timedelta(hours=24),
            )
        )
        db.commit()
        self.client.cookies.set(SESSION_COOKIE, token)
        self.client.cookies.set(CSRF_COOKIE, csrf)
        self.csrf = csrf

    def request(self, method: str, path: str, json: Any = None, **kw: Any) -> Any:
        return self.client.request(
            method, "/api/v1" + path, json=json, headers={CSRF_HEADER: self.csrf}, **kw
        )

    def get(self, path: str, **kw: Any) -> Any:
        return self.request("GET", path, **kw)

    def post(self, path: str, json: Any = None) -> Any:
        return self.request("POST", path, json)

    def patch(self, path: str, json: Any = None) -> Any:
        return self.request("PATCH", path, json)

    def put(self, path: str, json: Any = None) -> Any:
        return self.request("PUT", path, json)

    def ok(self, method: str, path: str, json: Any = None, status: int = 200) -> Any:
        r = self.request(method.upper(), path, json)
        assert r.status_code == status, f"{method.upper()} {path}: {r.status_code} {r.text}"
        return r.json() if r.content else None


def hazard_payload(site: Site, **overrides: Any) -> dict[str, Any]:
    payload = {
        "site_id": str(site.id),
        "title": "Trip hazard at the gate",
        "category": "other",
        "location": "Gate",
        "description": "Loose cable across the walkway at the gate entrance.",
        "observed_at": (utcnow() - timedelta(hours=1)).isoformat(),
        "submit": True,
    }
    payload.update(overrides)
    return payload


def today():  # type: ignore[no-untyped-def]
    """Today's date in the fixture workspace timezone (matches server-side due-date rules)."""
    from app.core.timeutil import local_today

    return local_today("America/Edmonton")

"""Test configuration: a dedicated PostgreSQL database migrated from empty for each run."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from typing import Any

import pytest

os.environ.setdefault(
    "TEST_DATABASE_URL", "postgresql+psycopg://safesite:safesite@localhost:5432/safesite_test"
)
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["APP_ENV"] = "test"
os.environ["MAINTENANCE_ENABLED"] = "false"
os.environ["RATE_LIMIT_SESSIONS_PER_HOUR"] = "100000"
os.environ["RATE_LIMIT_WRITES_PER_MINUTE"] = "100000"
os.environ["STATIC_DIR"] = "does-not-exist"
# Visitors are simulated behind one proxy hop, as in production, via X-Forwarded-For.
os.environ["TRUSTED_PROXY_HOPS"] = "1"

from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import get_settings
from app.core.security import CSRF_COOKIE, CSRF_HEADER
from app.db.session import get_engine, get_sessionmaker
from app.seed import data as seed_data

PERSONA_NAMES = {key: name for key, name, *_ in seed_data.USERS}


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> Iterator[None]:
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    command.upgrade(cfg, "head")
    yield


@pytest.fixture
def db() -> Iterator[Session]:
    with get_sessionmaker()() as session:
        yield session


@pytest.fixture
def app():  # type: ignore[no-untyped-def]
    from app.main import create_app

    return create_app()


class Visitor:
    """A browser-like demo visitor: cookies, CSRF header and persona switching."""

    def __init__(self, app: Any, ip: str | None = None) -> None:
        self.client = TestClient(app)
        self.ip = ip or f"10.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}.1"
        self.me: dict[str, Any] = {}

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {"X-Forwarded-For": self.ip}
        csrf = self.client.cookies.get(CSRF_COOKIE)
        if csrf:
            headers[CSRF_HEADER] = csrf
        headers.update(extra or {})
        return headers

    def start(self) -> Visitor:
        r = self.client.post(
            "/api/v1/demo/sessions", headers=self._headers({"X-Requested-With": "SafeSite"})
        )
        assert r.status_code == 201, r.text
        self.me = r.json()
        return self

    def get(self, path: str, **kw: Any) -> Any:
        return self.client.get("/api/v1" + path, headers=self._headers(), **kw)

    def post(self, path: str, json: Any = None, **kw: Any) -> Any:
        return self.client.post("/api/v1" + path, json=json, headers=self._headers(), **kw)

    def patch(self, path: str, json: Any = None) -> Any:
        return self.client.patch("/api/v1" + path, json=json, headers=self._headers())

    def put(self, path: str, json: Any = None) -> Any:
        return self.client.put("/api/v1" + path, json=json, headers=self._headers())

    def ok(self, method: str, path: str, json: Any = None, status: int = 200) -> Any:
        r = getattr(self, method)(path, json) if json is not None else getattr(self, method)(path)
        assert r.status_code == status, f"{method.upper()} {path}: {r.status_code} {r.text}"
        return (
            r.json()
            if r.content and r.headers.get("content-type", "").startswith("application/json")
            else r
        )

    def persona_id(self, key: str) -> str:
        name = PERSONA_NAMES[key]
        return next(p["id"] for p in self.me["personas"] if p["display_name"] == name)

    def act_as(self, key: str) -> Visitor:
        self.me = self.ok("post", "/demo/persona", {"user_id": self.persona_id(key)})
        assert self.me["user"]["display_name"] == PERSONA_NAMES[key]
        return self

    def site_id(self, code: str) -> str:
        sites = self.get("/sites").json()
        return next(s["id"] for s in sites if s["code"] == code)

    def find(self, collection: str, **match: Any) -> dict[str, Any]:
        items = self.ok("get", f"/{collection}?page_size=100")["items"]
        for item in items:
            if all(item.get(k) == v for k, v in match.items()):
                return item
        raise AssertionError(f"no {collection} matching {match}")


@pytest.fixture
def visitor(app: Any) -> Visitor:
    return Visitor(app).start()


@pytest.fixture
def new_visitor(app: Any) -> Any:
    def make() -> Visitor:
        return Visitor(app).start()

    return make


@pytest.fixture
def settings_override(monkeypatch: pytest.MonkeyPatch) -> Any:
    settings = get_settings()

    def apply(**values: Any) -> None:
        for key, value in values.items():
            monkeypatch.setattr(settings, key, value)

    return apply

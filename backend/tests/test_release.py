"""The release step migrates and seeds idempotently."""

from __future__ import annotations

from sqlalchemy import func, select

from app import release
from app.models import Workspace
from app.seed.__main__ import BASELINE_NAME


def _baselines(db):
    return db.scalar(
        select(func.count()).where(Workspace.is_demo.is_(False), Workspace.name == BASELINE_NAME)
    )


def test_release_is_idempotent(db, monkeypatch):
    monkeypatch.setenv("SEED_BASELINE", "true")
    assert release.main() == 0
    assert _baselines(db) == 1
    first_id = db.scalar(select(Workspace.id).where(Workspace.name == BASELINE_NAME))
    assert release.main() == 0  # second start: nothing to migrate, baseline kept
    db.expire_all()
    assert _baselines(db) == 1
    assert db.scalar(select(Workspace.id).where(Workspace.name == BASELINE_NAME)) == first_id


def test_release_can_skip_seeding(db, monkeypatch):
    monkeypatch.setenv("SEED_BASELINE", "false")
    db.execute(Workspace.__table__.delete().where(Workspace.name == BASELINE_NAME))
    db.commit()
    assert release.main() == 0
    assert _baselines(db) == 0

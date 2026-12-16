"""Idempotently (re)create the baseline reference workspace: `python -m app.seed`.

Visitor workspaces are generated on demand from the same deterministic builder; the
baseline gives operators a known dataset to inspect and verifies the seed on release.
"""

from __future__ import annotations

import sys

from sqlalchemy import delete, func, select

from app.core.timeutil import utcnow
from app.db.session import get_sessionmaker
from app.models import CorrectiveAction, Hazard, Incident, Inspection, User, Workspace
from app.seed.builder import seed_workspace

BASELINE_NAME = "Baseline reference workspace (fictional)"


def baseline_exists() -> bool:
    with get_sessionmaker()() as db:
        found = db.scalar(
            select(Workspace.id).where(
                Workspace.is_demo.is_(False), Workspace.name == BASELINE_NAME
            )
        )
    return found is not None


def main() -> int:
    with get_sessionmaker()() as db:
        db.execute(
            delete(Workspace).where(Workspace.is_demo.is_(False), Workspace.name == BASELINE_NAME)
        )
        now = utcnow()
        ws = Workspace(
            name=BASELINE_NAME,
            timezone="America/Edmonton",
            is_demo=False,
            records_created=0,
            last_active_at=now,
            created_at=now,
            updated_at=now,
        )
        db.add(ws)
        db.flush()
        seed_workspace(db, ws, now)
        db.commit()
        counts = {
            model.__tablename__: db.scalar(
                select(func.count()).select_from(model).where(model.workspace_id == ws.id)
            )
            for model in (User, Hazard, Incident, Inspection, CorrectiveAction)
        }
    print("baseline workspace seeded:", ", ".join(f"{k}={v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())

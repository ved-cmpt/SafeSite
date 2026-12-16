"""Background jobs: due/overdue reminders and expired demo workspace cleanup.

Runs three ways, all safe to overlap because of an advisory lock and dedupe keys:
  * `python -m app.jobs all` (cron, release step or manual)
  * opportunistically after API requests, at most once per MAINTENANCE_INTERVAL_SECONDS
  * reminders for a single workspace right after it is seeded
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, or_, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.ratelimit import purge_stale
from app.core.timeutil import local_today, utcnow
from app.db.session import get_sessionmaker
from app.models import CorrectiveAction, DemoSession, JobRun, Workspace
from app.services.common import notify

logger = logging.getLogger("safesite.jobs")
MAINTENANCE_LOCK_KEY = 4207311  # arbitrary constant for pg advisory lock
DUE_SOON_DAYS = 3


def run_reminders_for_workspace(db: Session, ws: Workspace, now: datetime) -> int:
    today = local_today(ws.timezone, now)
    horizon = today + timedelta(days=DUE_SOON_DAYS)
    rows = db.scalars(
        select(CorrectiveAction).where(
            CorrectiveAction.workspace_id == ws.id,
            CorrectiveAction.status.in_(("open", "in_progress")),
            CorrectiveAction.due_date <= horizon,
        )
    )
    created = 0
    for a in rows:
        if a.due_date < today:
            created += notify(
                db,
                ws.id,
                [a.owner_id],
                type_="overdue",
                priority="high",
                resource_type="action",
                resource_id=a.id,
                title=f"{a.reference} is overdue (due {a.due_date.isoformat()}): {a.title}",
                dedupe_key=f"overdue:{a.id}:{a.due_date.isoformat()}",
                created_at=now,
            )
        else:
            created += notify(
                db,
                ws.id,
                [a.owner_id],
                type_="due_soon",
                resource_type="action",
                resource_id=a.id,
                title=f"{a.reference} is due {a.due_date.isoformat()}: {a.title}",
                dedupe_key=f"due_soon:{a.id}:{a.due_date.isoformat()}",
                created_at=now,
            )
    return created


def run_reminders(db: Session, now: datetime | None = None) -> int:
    now = now or utcnow()
    total = 0
    for ws in db.scalars(select(Workspace).order_by(Workspace.created_at)):
        total += run_reminders_for_workspace(db, ws, now)
    return total


def cleanup_expired(db: Session, now: datetime | None = None) -> int:
    """Delete expired demo sessions and demo workspaces that no live session uses."""
    now = now or utcnow()
    settings = get_settings()
    idle_cutoff = now - timedelta(seconds=settings.demo_session_ttl)
    db.execute(
        delete(DemoSession).where(
            or_(DemoSession.expires_at <= now, DemoSession.last_seen_at <= idle_cutoff)
        )
    )
    live = select(DemoSession.workspace_id)
    # A grace period keeps a workspace that is being created from being purged.
    young = now - timedelta(minutes=10)
    result = db.execute(
        delete(Workspace).where(
            Workspace.is_demo.is_(True),
            Workspace.id.not_in(live),
            Workspace.created_at < young,
        )
    )
    return int(getattr(result, "rowcount", 0) or 0)


def _record(db: Session, name: str, started: datetime, status: str, detail: str) -> None:
    row = db.get(JobRun, name)
    if row is None:
        row = JobRun(name=name)
        db.add(row)
    row.last_started_at = started
    row.last_finished_at = utcnow()
    row.last_status = status
    row.last_detail = detail[:400]


def run_all(force: bool = False) -> dict[str, Any]:
    """Run reminders + cleanup under a transaction-scoped advisory lock."""
    settings = get_settings()
    started = utcnow()
    with get_sessionmaker()() as db:
        got = db.execute(
            text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": MAINTENANCE_LOCK_KEY}
        ).scalar_one()
        if not got:
            return {"status": "skipped", "reason": "another runner holds the lock"}
        last = db.get(JobRun, "maintenance")
        if (
            not force
            and last is not None
            and last.last_finished_at is not None
            and (started - last.last_finished_at).total_seconds()
            < settings.maintenance_interval_seconds
        ):
            return {"status": "skipped", "reason": "ran recently"}
        try:
            reminders = run_reminders(db, started)
            purged = cleanup_expired(db, started)
            detail = f"reminders={reminders} purged_workspaces={purged}"
            _record(db, "maintenance", started, "ok", detail)
            db.commit()
        except Exception as exc:
            db.rollback()
            with get_sessionmaker()() as db2:
                _record(db2, "maintenance", started, "error", type(exc).__name__)
                db2.commit()
            logger.exception("maintenance_failed")
            raise
    stale = purge_stale()
    logger.info(
        "maintenance_ok",
        extra={"reminders": reminders, "purged": purged, "rate_limit_rows_purged": stale},
    )
    return {"status": "ok", "reminders": reminders, "purged_workspaces": purged}


class OpportunisticRunner:
    """Triggers maintenance from request traffic so a free host needs no worker or cron."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._next_check = 0.0
        self._running = False

    def maybe_run(self) -> None:
        settings = get_settings()
        if not settings.maintenance_enabled:
            return
        now = time.monotonic()
        with self._lock:
            if self._running or now < self._next_check:
                return
            self._running = True
            self._next_check = now + max(settings.maintenance_interval_seconds, 30)
        threading.Thread(target=self._run, name="safesite-maintenance", daemon=True).start()

    def _run(self) -> None:
        try:
            run_all()
        except Exception:
            logger.warning("opportunistic_maintenance_failed")
        finally:
            with self._lock:
                self._running = False


runner = OpportunisticRunner()

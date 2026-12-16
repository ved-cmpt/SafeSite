"""Fixed-window rate limits stored in PostgreSQL (no Redis needed).

Counters are committed in their own short transaction so a request that later fails
still consumes its slot, and limits hold across processes.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import text

from app.core.errors import ApiError
from app.core.timeutil import utcnow
from app.db.session import get_sessionmaker

_HIT_SQL = text(
    """
    INSERT INTO rate_limits (key, window_start, count)
    VALUES (:key, :now, 1)
    ON CONFLICT (key) DO UPDATE SET
        count = CASE WHEN rate_limits.window_start <= :cutoff THEN 1
                     ELSE rate_limits.count + 1 END,
        window_start = CASE WHEN rate_limits.window_start <= :cutoff THEN :now
                            ELSE rate_limits.window_start END
    RETURNING count, window_start
    """
)


def hit(key: str, limit: int, window_seconds: int, message: str) -> None:
    now = utcnow()
    cutoff = now - timedelta(seconds=window_seconds)
    with get_sessionmaker()() as db:
        count, window_start = db.execute(_HIT_SQL, {"key": key, "now": now, "cutoff": cutoff}).one()
        db.commit()
    if count > limit:
        retry_after = int((window_start + timedelta(seconds=window_seconds) - now).total_seconds())
        err = ApiError(429, "rate_limited", message)
        err.field_errors = {"retry_after_seconds": str(max(retry_after, 1))}
        raise err


def purge_stale(older_than_seconds: int = 86400) -> int:
    with get_sessionmaker()() as db:
        result = db.execute(
            text("DELETE FROM rate_limits WHERE window_start < :cutoff"),
            {"cutoff": utcnow() - timedelta(seconds=older_than_seconds)},
        )
        db.commit()
        return int(getattr(result, "rowcount", 0) or 0)

"""Release step, run before the web server starts: `python -m app.release`.

1. Apply database migrations (`alembic upgrade head`).
2. Create the baseline reference workspace if it does not exist yet.

A PostgreSQL session advisory lock serialises concurrent starts (for example two
instances booting together), so migrations never run twice at the same time.
Free hosting plans have no separate pre-deploy hook, so the container runs this on start.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from alembic.config import Config
from sqlalchemy import text

from alembic import command
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import get_engine

RELEASE_LOCK_KEY = 4207312
logger = logging.getLogger("safesite.release")


def alembic_config() -> Config:
    root = Path(__file__).resolve().parent.parent
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    cfg.attributes["configure_logger"] = False
    return cfg


def main() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = get_engine()
    with engine.connect() as conn:
        conn.execute(text("SELECT pg_advisory_lock(:k)"), {"k": RELEASE_LOCK_KEY})
        try:
            logger.info("release_migrate_start")
            command.upgrade(alembic_config(), "head")
            logger.info("release_migrate_done")
            if os.environ.get("SEED_BASELINE", "true").lower() in ("1", "true", "yes"):
                from app.seed.__main__ import baseline_exists
                from app.seed.__main__ import main as seed

                if baseline_exists():
                    logger.info("release_seed_skipped", extra={"reason": "baseline exists"})
                else:
                    seed()
        finally:
            conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": RELEASE_LOCK_KEY})
            conn.commit()
    return 0


if __name__ == "__main__":
    sys.exit(main())

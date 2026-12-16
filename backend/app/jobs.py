"""Run maintenance jobs from the command line.

python -m app.jobs all         # reminders + expired workspace cleanup
python -m app.jobs reminders   # due-soon / overdue notifications only
python -m app.jobs cleanup     # purge expired demo sessions and workspaces only
"""

from __future__ import annotations

import json
import sys

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.timeutil import utcnow
from app.db.session import get_sessionmaker
from app.services.jobs import cleanup_expired, run_all, run_reminders


def main(argv: list[str]) -> int:
    configure_logging(get_settings().log_level)
    command = argv[1] if len(argv) > 1 else "all"
    if command == "all":
        result = run_all(force=True)
    elif command in ("reminders", "cleanup"):
        with get_sessionmaker()() as db:
            fn = run_reminders if command == "reminders" else cleanup_expired
            count = fn(db, utcnow())
            db.commit()
        result = {"status": "ok", command: count}
    else:
        print(__doc__)
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

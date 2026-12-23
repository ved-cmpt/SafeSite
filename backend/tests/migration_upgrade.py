"""Check that upgrading an existing database keeps every row unchanged.

Used by CI (and runnable locally) around an `alembic upgrade head`:

    python tests/migration_upgrade.py snapshot before.json   # on the old schema, with data
    alembic upgrade head
    python tests/migration_upgrade.py verify before.json     # same rows, new tables empty

Each table is fingerprinted by its row count and an md5 of its rows in primary-key order,
so a migration that rewrites, drops or loses data fails the check.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

from sqlalchemy import create_engine, text


def _engine() -> Any:
    return create_engine(os.environ["DATABASE_URL"])


def fingerprint() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    with _engine().connect() as conn:
        tables = conn.execute(
            text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
                "AND table_name <> 'alembic_version' ORDER BY table_name"
            )
        ).scalars()
        for table in list(tables):
            row = conn.execute(
                text(
                    "SELECT count(*), "
                    "md5(coalesce(string_agg(t::text, '|' ORDER BY t::text), '')) "
                    f'FROM "{table}" t'
                )
            ).one()
            out[table] = {"rows": int(row[0]), "md5": row[1]}
    return out


def version() -> str:
    with _engine().connect() as conn:
        return str(conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one())


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] not in {"snapshot", "verify"}:
        print(__doc__)
        return 2
    path = argv[2]
    if argv[1] == "snapshot":
        snap = {"version": version(), "tables": fingerprint()}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(snap, f, indent=2, sort_keys=True)
        total = sum(t["rows"] for t in snap["tables"].values())
        print(f"snapshot at {snap['version']}: {len(snap['tables'])} tables, {total} rows")
        if total == 0:
            print("expected existing data before the upgrade")
            return 1
        return 0
    with open(path, encoding="utf-8") as f:
        before = json.load(f)
    after = fingerprint()
    problems = [
        f"{name}: {old} -> {after.get(name)}"
        for name, old in before["tables"].items()
        if after.get(name) != old
    ]
    added = sorted(set(after) - set(before["tables"]))
    problems += [f"new table {n} is not empty" for n in added if after[n]["rows"]]
    print(f"upgraded {before['version']} -> {version()}; new tables: {', '.join(added) or 'none'}")
    for p in problems:
        print("CHANGED", p)
    if problems:
        return 1
    print(f"all {len(before['tables'])} existing tables unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
